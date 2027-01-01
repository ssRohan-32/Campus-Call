"""Key rotation procedure that FULLY re-encrypts (fresh DEK, fresh nonce, new AAD,
new wrapped DEK, new HMAC-SHA256) and verifies existing records before retiring old keys.
"""
from __future__ import annotations

import base64
import hashlib
from pathlib import Path

from psycopg.types.json import Jsonb

from ...db import execute, execute_returning, fetch_all, fetch_one, get_conn
from ..crypto.aes_encryption import aes_gcm_decrypt, aes_gcm_encrypt, generate_dek
from ..crypto.ecies import ecies_decrypt, ecies_encrypt
from ..crypto.rsa_oaep import rsa_oaep_decrypt, rsa_oaep_encrypt
from ..services.audit_service import record_security_event
from ..services.integrity_service import compute_envelope_hmac, verify_envelope_hmac
from .key_generator import PURPOSE_SPECS, generate_keypair_for_purpose
from .key_manager import (
    clear_key_cache,
    get_active_key_meta,
    get_private_key,
    get_public_key,
    store_generated_key,
)


def _unwrap_dek(purpose: str, wrapped_b64: str, priv_obj) -> bytes:
    raw = base64.b64decode(wrapped_b64)
    if purpose == "rsa_encryption":
        return rsa_oaep_decrypt(priv_obj, raw)
    return ecies_decrypt(priv_obj, raw)


def _wrap_dek(purpose: str, dek: bytes, pub_obj) -> tuple[bytes, str]:
    if purpose == "rsa_encryption":
        return rsa_oaep_encrypt(pub_obj, dek), "RSA-OAEP-SHA256"
    return ecies_encrypt(pub_obj, dek), "ECIES-P256-HKDF-AES256GCM"


def _reencrypt_envelope_dict(
    purpose: str,
    env: dict,
    old_priv,
    new_key_id: str,
    new_version: int,
    new_pub,
    new_priv,
    override_entity_type: str | None = None,
    override_entity_id: str | None = None,
    override_field_name: str | None = None,
) -> dict:
    entity_type = override_entity_type or env["entity_type"]
    entity_id = str(override_entity_id if override_entity_id is not None else env["entity_id"])
    field_name = override_field_name or env["field_name"]
    old_version = int(env["key_version"])

    # 1. Decrypt existing DEK & AES-256-GCM payload with old key version + old AAD
    old_dek = _unwrap_dek(purpose, env["wrapped_dek_b64"], old_priv)
    old_aad = f"{entity_type}:{entity_id}:{field_name}:v{old_version}".encode("utf-8")
    plaintext = aes_gcm_decrypt(
        old_dek,
        base64.b64decode(env["ciphertext_b64"]),
        base64.b64decode(env["nonce_b64"]),
        base64.b64decode(env["auth_tag_b64"]),
        aad=old_aad,
    )

    # 2. Generate brand-new 256-bit DEK & nonce, re-encrypt with new key version AAD
    new_dek = generate_dek()
    new_aad = f"{entity_type}:{entity_id}:{field_name}:v{new_version}".encode("utf-8")
    new_ct, new_nonce, new_tag = aes_gcm_encrypt(new_dek, plaintext, aad=new_aad)
    new_wrapped, wrap_algo = _wrap_dek(purpose, new_dek, new_pub)

    # 3. Immediately verify full round-trip decryption with NEW private key before committing!
    check_dek = _unwrap_dek(purpose, base64.b64encode(new_wrapped).decode("ascii"), new_priv)
    check_pt = aes_gcm_decrypt(check_dek, new_ct, new_nonce, new_tag, aad=new_aad)
    if check_pt != plaintext:
        raise RuntimeError(f"Post-rotation verification failed for {entity_type}:{entity_id}.{field_name}.")

    ct_b64 = base64.b64encode(new_ct).decode("ascii")
    nonce_b64 = base64.b64encode(new_nonce).decode("ascii")
    tag_b64 = base64.b64encode(new_tag).decode("ascii")
    wdek_b64 = base64.b64encode(new_wrapped).decode("ascii")
    meta = env.get("metadata_json") or {}

    new_hmac = compute_envelope_hmac(
        entity_type=entity_type,
        entity_id=entity_id,
        field_name=field_name,
        ciphertext_b64=ct_b64,
        nonce_b64=nonce_b64,
        auth_tag_b64=tag_b64,
        algorithm="AES-256-GCM",
        wrap_algorithm=wrap_algo,
        key_id=new_key_id,
        key_version=new_version,
        metadata=meta,
    )

    updated = dict(env)
    updated.update(
        {
            "ciphertext_b64": ct_b64,
            "nonce_b64": nonce_b64,
            "auth_tag_b64": tag_b64,
            "wrapped_dek_b64": wdek_b64,
            "wrap_algorithm": wrap_algo,
            "key_id": new_key_id,
            "key_version": new_version,
            "hmac_sha256": new_hmac,
        }
    )
    return updated


def rotate_key(
    purpose: str,
    initiated_by: int | None = None,
    notes: str = "",
    ip_address: str | None = None,
    rsa_bits: int = 2048,
) -> dict:
    if purpose not in PURPOSE_SPECS:
        raise ValueError(f"Unsupported key purpose: {purpose}")

    old_meta = get_active_key_meta(purpose)
    old_key_id = old_meta["key_id"]
    old_version = int(old_meta["version"])

    max_row = fetch_one(
        "SELECT COALESCE(MAX(version), 0) AS max_v FROM crypto_keys WHERE purpose = %s",
        (purpose,),
    )
    new_version = int(max_row["max_v"]) + 1
    new_bundle = generate_keypair_for_purpose(purpose, new_version, rsa_bits=rsa_bits)

    reencrypted = 0
    verified = 0

    with get_conn() as conn:
        new_meta = store_generated_key(new_bundle, status="active", conn=conn)
        new_key_id = new_meta["key_id"]

        if purpose in {"rsa_encryption", "ecc_encryption"}:
            _, old_priv = get_private_key(old_key_id, conn=conn)
            _, new_pub = get_public_key(new_key_id, conn=conn)
            _, new_priv = get_private_key(new_key_id, conn=conn)

            # 1. Re-encrypt & verify all encrypted_records bound to old_key_id
            rows = fetch_all(
                "SELECT * FROM encrypted_records WHERE key_id = %s FOR UPDATE",
                (old_key_id,),
                conn=conn,
            )
            for row in rows:
                if not verify_envelope_hmac(row):
                    raise RuntimeError(
                        f"Aborting rotation: HMAC check failed on {row['entity_type']}:{row['entity_id']}.{row['field_name']}."
                    )
                upd = _reencrypt_envelope_dict(
                    purpose, row, old_priv, new_key_id, new_version, new_pub, new_priv
                )
                execute(
                    """
                    UPDATE encrypted_records
                    SET ciphertext_b64 = %s,
                        nonce_b64 = %s,
                        auth_tag_b64 = %s,
                        wrapped_dek_b64 = %s,
                        wrap_algorithm = %s,
                        key_id = %s,
                        key_version = %s,
                        hmac_sha256 = %s
                    WHERE id = %s
                    """,
                    (
                        upd["ciphertext_b64"], upd["nonce_b64"], upd["auth_tag_b64"],
                        upd["wrapped_dek_b64"], upd["wrap_algorithm"],
                        new_key_id, new_version, upd["hmac_sha256"], row["id"],
                    ),
                    conn=conn,
                )
                reencrypted += 1
                verified += 1

            # 2. Re-encrypt & verify encrypted_files bound to old_key_id
            file_rows = fetch_all(
                "SELECT * FROM encrypted_files WHERE key_id = %s FOR UPDATE",
                (old_key_id,),
                conn=conn,
            )
            for frow in file_rows:
                p = Path(frow["storage_path"])
                if not p.exists():
                    continue
                old_ct = p.read_bytes()
                old_dek = _unwrap_dek(purpose, frow["wrapped_dek_b64"], old_priv)
                old_aad = f"encrypted_files:{frow['file_id']}:{frow['subdir']}:v{frow['key_version']}".encode("utf-8")
                pt_bytes = aes_gcm_decrypt(
                    old_dek,
                    old_ct,
                    base64.b64decode(frow["nonce_b64"]),
                    base64.b64decode(frow["auth_tag_b64"]),
                    aad=old_aad,
                )
                new_dek = generate_dek()
                new_aad = f"encrypted_files:{frow['file_id']}:{frow['subdir']}:v{new_version}".encode("utf-8")
                new_ct, new_nonce, new_tag = aes_gcm_encrypt(new_dek, pt_bytes, aad=new_aad)
                new_wrapped, wrap_algo = _wrap_dek(purpose, new_dek, new_pub)
                # Verify round-trip before overwriting blob
                chk_dek = _unwrap_dek(purpose, base64.b64encode(new_wrapped).decode("ascii"), new_priv)
                if aes_gcm_decrypt(chk_dek, new_ct, new_nonce, new_tag, aad=new_aad) != pt_bytes:
                    raise RuntimeError(f"Post-rotation file verification failed for {frow['file_id']}.")
                p.write_bytes(new_ct)

                new_sha = hashlib.sha256(new_ct).hexdigest()
                nonce_b64 = base64.b64encode(new_nonce).decode("ascii")
                tag_b64 = base64.b64encode(new_tag).decode("ascii")
                file_mac = compute_envelope_hmac(
                    entity_type="encrypted_files",
                    entity_id=frow["file_id"],
                    field_name="file_blob",
                    ciphertext_b64=new_sha,
                    nonce_b64=nonce_b64,
                    auth_tag_b64=tag_b64,
                    algorithm="AES-256-GCM",
                    wrap_algorithm=wrap_algo,
                    key_id=new_key_id,
                    key_version=new_version,
                    metadata={"subdir": frow["subdir"], "mime_type": frow["mime_type"]},
                )
                execute(
                    """
                    UPDATE encrypted_files
                    SET ciphertext_sha256 = %s,
                        nonce_b64 = %s,
                        auth_tag_b64 = %s,
                        wrapped_dek_b64 = %s,
                        wrap_algorithm = %s,
                        key_id = %s,
                        key_version = %s,
                        hmac_sha256 = %s
                    WHERE id = %s
                    """,
                    (new_sha, nonce_b64, tag_b64, base64.b64encode(new_wrapped).decode("ascii"), wrap_algo, new_key_id, new_version, file_mac, frow["id"]),
                    conn=conn,
                )
                reencrypted += 1
                verified += 1

            # 3. Re-encrypt & verify TOTP secrets in user_security bound to old_key_id
            sec_rows = fetch_all(
                "SELECT user_id, totp_secret_enc, totp_pending_secret_enc FROM user_security FOR UPDATE",
                conn=conn,
            )
            for srow in sec_rows:
                for col in ("totp_secret_enc", "totp_pending_secret_enc"):
                    env = srow.get(col)
                    if isinstance(env, dict) and env.get("key_id") == old_key_id:
                        upd = _reencrypt_envelope_dict(
                            purpose, env, old_priv, new_key_id, new_version, new_pub, new_priv,
                            override_entity_type="user_security",
                            override_entity_id=str(srow["user_id"]),
                            override_field_name=col,
                        )
                        execute(
                            f"UPDATE user_security SET {col} = %s WHERE user_id = %s",
                            (Jsonb(upd), srow["user_id"]),
                            conn=conn,
                        )
                        reencrypted += 1
                        verified += 1

        execute(
            "UPDATE crypto_keys SET status = 'retired', retired_at = NOW() WHERE key_id = %s",
            (old_key_id,),
            conn=conn,
        )

        hist = execute_returning(
            """
            INSERT INTO key_rotation_history (
                purpose, old_key_id, new_key_id, records_reencrypted,
                records_verified, status, initiated_by, notes, completed_at
            )
            VALUES (%s, %s, %s, %s, %s, 'completed', %s, %s, NOW())
            RETURNING id, purpose, old_key_id, new_key_id, records_reencrypted,
                      records_verified, status, completed_at
            """,
            (purpose, old_key_id, new_key_id, reencrypted, verified, initiated_by, notes or f"Rotated {purpose} v{old_version} -> v{new_version}."),
            conn=conn,
        )

        record_security_event(
            event_type="key_rotated",
            outcome="success",
            user_id=initiated_by,
            severity="info",
            ip_address=ip_address,
            metadata={
                "purpose": purpose, "old_key_id": old_key_id, "new_key_id": new_key_id,
                "old_version": old_version, "new_version": new_version,
                "records_reencrypted": reencrypted, "records_verified": verified,
            },
            conn=conn,
        )

    clear_key_cache()
    return {
        "rotation_id": hist["id"],
        "purpose": purpose,
        "old_key_id": old_key_id,
        "new_key_id": new_key_id,
        "new_version": new_version,
        "records_reencrypted": reencrypted,
        "records_verified": verified,
        "status": hist["status"],
        "completed_at": hist["completed_at"].isoformat(),
    }


def list_rotation_history(limit: int = 25) -> list[dict]:
    rows = fetch_all(
        """
        SELECT id, purpose, old_key_id, new_key_id, records_reencrypted,
               records_verified, status, initiated_by, notes, started_at, completed_at
        FROM key_rotation_history
        ORDER BY started_at DESC
        LIMIT %s
        """,
        (limit,),
    )
    return [
        {
            "id": r["id"],
            "purpose": r["purpose"],
            "old_key_id": r["old_key_id"],
            "new_key_id": r["new_key_id"],
            "records_reencrypted": int(r["records_reencrypted"] or 0),
            "records_verified": int(r["records_verified"] or 0),
            "status": r["status"],
            "initiated_by": r["initiated_by"],
            "notes": r["notes"],
            "started_at": r["started_at"].isoformat() if r["started_at"] else None,
            "completed_at": r["completed_at"].isoformat() if r["completed_at"] else None,
        }
        for r in rows
    ]
