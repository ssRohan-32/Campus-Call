"""Controlled cryptographic key storage, versioning, and KEK protection.

- Private keys are NEVER returned from public/API metadata helpers.
- Private keys are NEVER logged.
- Private keys are encrypted at rest using AES-256-GCM with an external
  256-bit Key Encryption Key (``CRYPTO_KEK_HEX``) stored outside PostgreSQL.
- Each encrypted private key row is also protected with HMAC-SHA256 using the
  dedicated integrity key (``CRYPTO_HMAC_KEY_HEX``).
"""
from __future__ import annotations

import base64
import json
from typing import Any

from psycopg.types.json import Jsonb

from ...config import Config
from ...db import execute, execute_returning, fetch_all, fetch_one, get_conn
from ..crypto.aes_encryption import aes_gcm_decrypt, aes_gcm_encrypt
from ..crypto.ecc import ECPoint
from ..crypto.hmac_sha256 import hmac_sha256_hex, verify_hmac_sha256
from ..crypto.rsa import RSAPrivateKey, RSAPublicKey
from .key_generator import PURPOSE_SPECS, generate_keypair_for_purpose

# Small in-process cache of decrypted private keys (never persisted outside memory)
_PRIVATE_KEY_CACHE: dict[str, Any] = {}
_PUBLIC_KEY_CACHE: dict[str, Any] = {}


def clear_key_cache():
    _PRIVATE_KEY_CACHE.clear()
    _PUBLIC_KEY_CACHE.clear()


def _get_kek_bytes() -> bytes:
    kek_hex = Config.CRYPTO_KEK_HEX
    if not kek_hex or len(kek_hex) != 64:
        raise RuntimeError(
            "CRYPTO_KEK_HEX must be a 64-character hex string (256-bit key) in environment."
        )
    return bytes.fromhex(kek_hex)


def _get_hmac_key_bytes() -> bytes:
    hk_hex = Config.CRYPTO_HMAC_KEY_HEX
    if not hk_hex or len(hk_hex) != 64:
        raise RuntimeError(
            "CRYPTO_HMAC_KEY_HEX must be a 64-character hex string (256-bit key) in environment."
        )
    return bytes.fromhex(hk_hex)


def _key_row_mac_message(
    key_id: str,
    algorithm: str,
    purpose: str,
    version: int,
    enc_priv_b64: str,
    nonce_b64: str,
    tag_b64: str,
) -> bytes:
    canonical = json.dumps(
        {
            "table": "crypto_keys",
            "key_id": key_id,
            "algorithm": algorithm,
            "purpose": purpose,
            "version": int(version),
            "encrypted_private_key": enc_priv_b64,
            "priv_nonce": nonce_b64,
            "priv_tag": tag_b64,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return canonical.encode("utf-8")


def _wrap_private_key(key_bundle: dict) -> tuple[str, str, str, str]:
    kek = _get_kek_bytes()
    hmac_key = _get_hmac_key_bytes()
    raw_priv = json.dumps(key_bundle["private_key"], sort_keys=True, separators=(",", ":")).encode("utf-8")
    aad = f"{key_bundle['key_id']}|{key_bundle['purpose']}|v{key_bundle['version']}".encode("utf-8")

    ct, nonce, tag = aes_gcm_encrypt(kek, raw_priv, aad=aad)
    enc_b64 = base64.b64encode(ct).decode("ascii")
    nonce_b64 = base64.b64encode(nonce).decode("ascii")
    tag_b64 = base64.b64encode(tag).decode("ascii")
    mac_hex = hmac_sha256_hex(
        hmac_key,
        _key_row_mac_message(
            key_bundle["key_id"],
            key_bundle["algorithm"],
            key_bundle["purpose"],
            key_bundle["version"],
            enc_b64,
            nonce_b64,
            tag_b64,
        ),
    )
    return enc_b64, nonce_b64, tag_b64, mac_hex


def _unwrap_private_key(row: dict) -> dict:
    hmac_key = _get_hmac_key_bytes()
    msg = _key_row_mac_message(
        row["key_id"],
        row["algorithm"],
        row["purpose"],
        row["version"],
        row["encrypted_private_key"],
        row["priv_nonce"],
        row["priv_tag"],
    )
    if not verify_hmac_sha256(hmac_key, msg, row["priv_hmac"]):
        raise RuntimeError(f"HMAC integrity check failed for stored private key '{row['key_id']}'.")

    kek = _get_kek_bytes()
    aad = f"{row['key_id']}|{row['purpose']}|v{row['version']}".encode("utf-8")
    plaintext = aes_gcm_decrypt(
        kek,
        base64.b64decode(row["encrypted_private_key"]),
        base64.b64decode(row["priv_nonce"]),
        base64.b64decode(row["priv_tag"]),
        aad=aad,
    )
    return json.loads(plaintext.decode("utf-8"))


def _deserialize_public(purpose: str, pub_dict: dict):
    if purpose == "rsa_encryption":
        return RSAPublicKey.from_dict(pub_dict)
    return ECPoint.from_dict(pub_dict)


def _deserialize_private(purpose: str, priv_dict: dict):
    if purpose == "rsa_encryption":
        return RSAPrivateKey.from_dict(priv_dict)
    return int(priv_dict["d"], 16)


def store_generated_key(key_bundle: dict, status: str = "active", conn=None) -> dict:
    enc_b64, nonce_b64, tag_b64, mac_hex = _wrap_private_key(key_bundle)
    activated_sql = "NOW()" if status == "active" else "NULL"
    row = execute_returning(
        f"""
        INSERT INTO crypto_keys (
            key_id, algorithm, purpose, version, public_key_json,
            encrypted_private_key, priv_nonce, priv_tag, priv_hmac,
            status, activated_at
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, {activated_sql})
        RETURNING key_id, algorithm, purpose, version, status, created_at, activated_at, retired_at
        """,
        (
            key_bundle["key_id"],
            key_bundle["algorithm"],
            key_bundle["purpose"],
            key_bundle["version"],
            Jsonb(key_bundle["public_key"]),
            enc_b64,
            nonce_b64,
            tag_b64,
            mac_hex,
            status,
        ),
        conn=conn,
    )
    clear_key_cache()
    return row


def ensure_initial_keys(rsa_bits: int = 2048) -> list[dict]:
    """Idempotently initialize active v1 key pairs for all three purposes."""
    created = []
    for purpose in PURPOSE_SPECS:
        existing = fetch_one(
            "SELECT key_id FROM crypto_keys WHERE purpose = %s AND status = 'active' LIMIT 1",
            (purpose,),
        )
        if existing:
            continue
        max_row = fetch_one(
            "SELECT COALESCE(MAX(version), 0) AS max_v FROM crypto_keys WHERE purpose = %s",
            (purpose,),
        )
        next_v = int(max_row["max_v"]) + 1
        bundle = generate_keypair_for_purpose(purpose, next_v, rsa_bits=rsa_bits)
        meta = store_generated_key(bundle, status="active")
        created.append(meta)
    return created


def get_active_key_meta(purpose: str, conn=None) -> dict:
    row = fetch_one(
        """
        SELECT key_id, algorithm, purpose, version, public_key_json, status, created_at, activated_at
        FROM crypto_keys
        WHERE purpose = %s AND status = 'active'
        ORDER BY version DESC
        LIMIT 1
        """,
        (purpose,),
        conn=conn,
    )
    if not row:
        raise RuntimeError(f"No active cryptographic key found for purpose '{purpose}'. Run key init first.")
    return row


def get_public_key(key_id: str, conn=None):
    cached = _PUBLIC_KEY_CACHE.get(key_id)
    if cached is not None:
        return cached
    row = fetch_one(
        "SELECT key_id, algorithm, purpose, version, public_key_json, status FROM crypto_keys WHERE key_id = %s",
        (key_id,),
        conn=conn,
    )
    if not row:
        raise RuntimeError(f"Public key '{key_id}' not found.")
    pub_obj = _deserialize_public(row["purpose"], row["public_key_json"])
    result = (row, pub_obj)
    _PUBLIC_KEY_CACHE[key_id] = result
    return result


def get_private_key(key_id: str, conn=None):
    cached = _PRIVATE_KEY_CACHE.get(key_id)
    if cached is not None:
        return cached
    row = fetch_one("SELECT * FROM crypto_keys WHERE key_id = %s", (key_id,), conn=conn)
    if not row:
        raise RuntimeError(f"Private key '{key_id}' not found.")
    priv_dict = _unwrap_private_key(row)
    priv_obj = _deserialize_private(row["purpose"], priv_dict)
    meta = {
        "key_id": row["key_id"],
        "algorithm": row["algorithm"],
        "purpose": row["purpose"],
        "version": row["version"],
        "status": row["status"],
    }
    result = (meta, priv_obj)
    _PRIVATE_KEY_CACHE[key_id] = result
    return result


def list_key_metadata() -> list[dict]:
    """Return ONLY safe metadata (NEVER encrypted_private_key, nonce, tag, or HMAC)."""
    rows = fetch_all(
        """
        SELECT
            key_id, algorithm, purpose, version, status,
            public_key_json, created_at, activated_at, retired_at,
            (SELECT COUNT(*)::int FROM encrypted_records er WHERE er.key_id = crypto_keys.key_id) AS record_count
        FROM crypto_keys
        ORDER BY purpose ASC, version DESC
        """
    )
    items = []
    for r in rows:
        pub = r["public_key_json"] or {}
        if r["purpose"] == "rsa_encryption":
            fingerprint_hint = f"modulus {pub.get('bits', 2048)}-bit, e={pub.get('e', 65537)}"
        else:
            x_hex = pub.get("x", "")
            fingerprint_hint = f"NIST P-256 Qx={x_hex[:12]}...{x_hex[-6:]}" if x_hex else "NIST P-256"
        items.append(
            {
                "key_id": r["key_id"],
                "algorithm": r["algorithm"],
                "purpose": r["purpose"],
                "version": int(r["version"]),
                "status": r["status"],
                "public_fingerprint": fingerprint_hint,
                "record_count": int(r["record_count"] or 0),
                "created_at": r["created_at"].isoformat() if r["created_at"] else None,
                "activated_at": r["activated_at"].isoformat() if r["activated_at"] else None,
                "retired_at": r["retired_at"].isoformat() if r["retired_at"] else None,
            }
        )
    return items
