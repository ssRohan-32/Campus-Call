"""Hybrid encryption storage service, keyed HMAC blind indexes, and file encryption.

Architecture:
1. Generate random 256-bit DEK per field / file.
2. Encrypt payload with AES-256-GCM (random 96-bit nonce, 128-bit auth tag, AAD).
3. Wrap DEK using:
   - RSA-OAEP-2048 (``rsa_encryption``) for user identity, profiles, TOTP secrets, files
   - ECIES-P256    (``ecc_encryption``) for tasks, submissions, partners, notifications, logs, messages
4. Compute canonical HMAC-SHA256 using dedicated integrity key.
5. On read: verify HMAC-SHA256 FIRST (constant-time), unwrap DEK using the
   recorded ``key_id``/``key_version``, then decrypt AES-256-GCM.
"""
from __future__ import annotations

import base64
import hashlib
import os
import secrets
from pathlib import Path

from psycopg.types.json import Jsonb
from werkzeug.utils import secure_filename

from ...config import Config
from ...db import execute, execute_returning, fetch_all, fetch_one
from ...errors import AppError, ValidationError
from ..crypto.aes_encryption import aes_gcm_decrypt, aes_gcm_encrypt, generate_dek
from ..crypto.ecies import ecies_decrypt, ecies_encrypt
from ..crypto.hmac_sha256 import hmac_sha256_hex
from ..crypto.rsa_oaep import rsa_oaep_decrypt, rsa_oaep_encrypt
from ..key_management.key_manager import get_active_key_meta, get_private_key, get_public_key
from .audit_service import record_security_event
from .integrity_service import compute_envelope_hmac, verify_envelope_hmac

# Separate key purposes per entity domain
ENTITY_KEY_PURPOSE = {
    "users": "rsa_encryption",
    "student_profiles": "rsa_encryption",
    "user_security": "rsa_encryption",
    "encrypted_files": "rsa_encryption",
    "tasks": "ecc_encryption",
    "task_submissions": "ecc_encryption",
    "business_partners": "ecc_encryption",
    "notifications": "ecc_encryption",
    "activity_logs": "ecc_encryption",
    "contact_messages": "ecc_encryption",
}


class IntegrityViolationError(AppError):
    def __init__(self, message: str = "Data integrity verification failed. Record tampering detected."):
        super().__init__(message, 409, "INTEGRITY_VIOLATION")


def _get_blind_index_key() -> bytes:
    key_hex = Config.CRYPTO_BLIND_INDEX_KEY_HEX
    if not key_hex or len(key_hex) != 64:
        raise RuntimeError("CRYPTO_BLIND_INDEX_KEY_HEX must be a 64-character hex string in environment.")
    return bytes.fromhex(key_hex)


def compute_blind_index(namespace: str, value: str) -> str:
    """Deterministic keyed HMAC-SHA256 blind index for exact lookup without storing plaintext."""
    normalized = f"{namespace.strip().lower()}:{value.strip().lower()}".encode("utf-8")
    return hmac_sha256_hex(_get_blind_index_key(), normalized)


def encrypt_envelope(
    entity_type: str,
    entity_id: str | int,
    field_name: str,
    plaintext: str | bytes,
    metadata: dict | None = None,
    purpose_override: str | None = None,
    conn=None,
) -> dict:
    """Build a complete hybrid-encrypted envelope (AES-256-GCM + RSA-OAEP / ECIES + HMAC-SHA256)."""
    purpose = purpose_override or ENTITY_KEY_PURPOSE.get(entity_type, "ecc_encryption")
    key_meta = get_active_key_meta(purpose, conn=conn)
    key_id = key_meta["key_id"]
    key_version = int(key_meta["version"])
    _, pub_obj = get_public_key(key_id, conn=conn)

    raw_bytes = plaintext.encode("utf-8") if isinstance(plaintext, str) else bytes(plaintext)
    dek = generate_dek()
    aad = f"{entity_type}:{entity_id}:{field_name}:v{key_version}".encode("utf-8")
    ciphertext, nonce, tag = aes_gcm_encrypt(dek, raw_bytes, aad=aad)

    if purpose == "rsa_encryption":
        wrapped_dek = rsa_oaep_encrypt(pub_obj, dek)
        wrap_algorithm = "RSA-OAEP-SHA256"
    else:
        wrapped_dek = ecies_encrypt(pub_obj, dek)
        wrap_algorithm = "ECIES-P256-HKDF-AES256GCM"

    ct_b64 = base64.b64encode(ciphertext).decode("ascii")
    nonce_b64 = base64.b64encode(nonce).decode("ascii")
    tag_b64 = base64.b64encode(tag).decode("ascii")
    wdek_b64 = base64.b64encode(wrapped_dek).decode("ascii")
    meta = metadata or {}

    mac_hex = compute_envelope_hmac(
        entity_type=entity_type,
        entity_id=str(entity_id),
        field_name=field_name,
        ciphertext_b64=ct_b64,
        nonce_b64=nonce_b64,
        auth_tag_b64=tag_b64,
        algorithm="AES-256-GCM",
        wrap_algorithm=wrap_algorithm,
        key_id=key_id,
        key_version=key_version,
        metadata=meta,
    )

    return {
        "entity_type": entity_type,
        "entity_id": str(entity_id),
        "field_name": field_name,
        "ciphertext_b64": ct_b64,
        "nonce_b64": nonce_b64,
        "auth_tag_b64": tag_b64,
        "wrapped_dek_b64": wdek_b64,
        "algorithm": "AES-256-GCM",
        "wrap_algorithm": wrap_algorithm,
        "key_id": key_id,
        "key_version": key_version,
        "metadata_json": meta,
        "hmac_sha256": mac_hex,
        "hmac_version": 1,
    }


def decrypt_envelope(
    envelope: dict,
    actor_user_id: int | None = None,
    ip_address: str | None = None,
    conn=None,
) -> bytes:
    """Verify HMAC-SHA256 FIRST, unwrap DEK with recorded key version, then decrypt AES-256-GCM."""
    if not verify_envelope_hmac(envelope, actor_user_id=actor_user_id, ip_address=ip_address):
        raise IntegrityViolationError(
            f"HMAC verification failed for {envelope.get('entity_type')}:{envelope.get('entity_id')}.{envelope.get('field_name')}."
        )

    try:
        key_meta, priv_obj = get_private_key(envelope["key_id"], conn=conn)
        raw_wrapped = base64.b64decode(envelope["wrapped_dek_b64"])
        if key_meta["purpose"] == "rsa_encryption":
            dek = rsa_oaep_decrypt(priv_obj, raw_wrapped)
        else:
            dek = ecies_decrypt(priv_obj, raw_wrapped)

        aad = f"{envelope['entity_type']}:{envelope['entity_id']}:{envelope['field_name']}:v{envelope['key_version']}".encode("utf-8")
        return aes_gcm_decrypt(
            dek,
            base64.b64decode(envelope["ciphertext_b64"]),
            base64.b64decode(envelope["nonce_b64"]),
            base64.b64decode(envelope["auth_tag_b64"]),
            aad=aad,
        )
    except IntegrityViolationError:
        raise
    except Exception as exc:
        record_security_event(
            event_type="decryption_failed",
            outcome="failure",
            user_id=actor_user_id,
            severity="critical",
            ip_address=ip_address,
            metadata={
                "entity_type": envelope.get("entity_type"),
                "entity_id": str(envelope.get("entity_id")),
                "field_name": envelope.get("field_name"),
                "error_class": type(exc).__name__,
            },
        )
        raise IntegrityViolationError("Failed to decrypt protected record.")


def store_encrypted_fields(
    entity_type: str,
    entity_id: str | int,
    fields: dict[str, str | None],
    metadata: dict | None = None,
    conn=None,
):
    """Encrypt and upsert multiple sensitive fields into ``encrypted_records``."""
    for field_name, value in fields.items():
        if value is None:
            execute(
                "DELETE FROM encrypted_records WHERE entity_type = %s AND entity_id = %s AND field_name = %s",
                (entity_type, str(entity_id), field_name),
                conn=conn,
            )
            continue
        env = encrypt_envelope(
            entity_type=entity_type,
            entity_id=entity_id,
            field_name=field_name,
            plaintext=str(value),
            metadata=metadata,
            conn=conn,
        )
        execute(
            """
            INSERT INTO encrypted_records (
                entity_type, entity_id, field_name,
                ciphertext_b64, nonce_b64, auth_tag_b64, wrapped_dek_b64,
                algorithm, wrap_algorithm, key_id, key_version,
                metadata_json, hmac_sha256, hmac_version
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (entity_type, entity_id, field_name) DO UPDATE SET
                ciphertext_b64 = EXCLUDED.ciphertext_b64,
                nonce_b64 = EXCLUDED.nonce_b64,
                auth_tag_b64 = EXCLUDED.auth_tag_b64,
                wrapped_dek_b64 = EXCLUDED.wrapped_dek_b64,
                algorithm = EXCLUDED.algorithm,
                wrap_algorithm = EXCLUDED.wrap_algorithm,
                key_id = EXCLUDED.key_id,
                key_version = EXCLUDED.key_version,
                metadata_json = EXCLUDED.metadata_json,
                hmac_sha256 = EXCLUDED.hmac_sha256,
                hmac_version = EXCLUDED.hmac_version,
                updated_at = NOW()
            """,
            (
                env["entity_type"], env["entity_id"], env["field_name"],
                env["ciphertext_b64"], env["nonce_b64"], env["auth_tag_b64"], env["wrapped_dek_b64"],
                env["algorithm"], env["wrap_algorithm"], env["key_id"], env["key_version"],
                Jsonb(env["metadata_json"]), env["hmac_sha256"], env["hmac_version"],
            ),
            conn=conn,
        )


def load_encrypted_fields(
    entity_type: str,
    entity_id: str | int,
    actor_user_id: int | None = None,
    ip_address: str | None = None,
    conn=None,
) -> dict[str, str]:
    """Retrieve, HMAC-verify, and decrypt all protected fields for one entity."""
    rows = fetch_all(
        "SELECT * FROM encrypted_records WHERE entity_type = %s AND entity_id = %s",
        (entity_type, str(entity_id)),
        conn=conn,
    )
    result = {}
    for row in rows:
        pt = decrypt_envelope(row, actor_user_id=actor_user_id, ip_address=ip_address, conn=conn)
        result[row["field_name"]] = pt.decode("utf-8")
    return result


def load_encrypted_fields_batch(
    entity_type: str,
    entity_ids: list[str | int],
    actor_user_id: int | None = None,
    ip_address: str | None = None,
    conn=None,
) -> dict[str, dict[str, str]]:
    """Batch-load, HMAC-verify, and decrypt fields for multiple entity IDs."""
    if not entity_ids:
        return {}
    str_ids = [str(eid) for eid in set(entity_ids)]
    rows = fetch_all(
        "SELECT * FROM encrypted_records WHERE entity_type = %s AND entity_id = ANY(%s)",
        (entity_type, str_ids),
        conn=conn,
    )
    grouped: dict[str, dict[str, str]] = {}
    for row in rows:
        pt = decrypt_envelope(row, actor_user_id=actor_user_id, ip_address=ip_address, conn=conn)
        grouped.setdefault(str(row["entity_id"]), {})[row["field_name"]] = pt.decode("utf-8")
    return grouped


def save_encrypted_upload(
    file_storage,
    upload_root: str,
    subdir: str,
    allowed_exts: set[str],
    max_mb: int,
    owner_id: int | None,
    entity_type: str,
    entity_id: int | None = None,
    conn=None,
) -> dict | None:
    """Encrypt an uploaded file with AES-256-GCM + RSA-OAEP-2048 BEFORE writing to disk."""
    if not file_storage or not file_storage.filename:
        return None
    original_name = secure_filename(file_storage.filename)
    if not original_name or "." not in original_name:
        raise ValidationError("Uploaded file must have a valid extension.")
    ext = original_name.rsplit(".", 1)[1].lower()
    if ext not in allowed_exts:
        raise ValidationError(f"File type '.{ext}' is not allowed.")

    raw_bytes = file_storage.read()
    if not raw_bytes:
        raise ValidationError("Uploaded file is empty.")
    if len(raw_bytes) > max_mb * 1024 * 1024:
        raise ValidationError(f"File exceeds the maximum allowed size of {max_mb} MB.")

    file_id = f"f_{secrets.token_hex(12)}"
    mime_type = (file_storage.mimetype or "application/octet-stream")[:120]

    # Encrypt file content with unique DEK wrapped by RSA-OAEP-2048
    key_meta = get_active_key_meta("rsa_encryption", conn=conn)
    key_id = key_meta["key_id"]
    key_version = int(key_meta["version"])
    _, pub_obj = get_public_key(key_id, conn=conn)

    dek = generate_dek()
    aad = f"encrypted_files:{file_id}:{subdir}:v{key_version}".encode("utf-8")
    ciphertext, nonce, tag = aes_gcm_encrypt(dek, raw_bytes, aad=aad)
    wrapped_dek = rsa_oaep_encrypt(pub_obj, dek)
    wrap_algo = "RSA-OAEP-SHA256"

    ct_sha = hashlib.sha256(ciphertext).hexdigest()
    nonce_b64 = base64.b64encode(nonce).decode("ascii")
    tag_b64 = base64.b64encode(tag).decode("ascii")
    wdek_b64 = base64.b64encode(wrapped_dek).decode("ascii")

    # Encrypt original filename separately in envelope
    name_env = encrypt_envelope(
        "encrypted_files", file_id, "original_name", original_name, purpose_override="rsa_encryption", conn=conn
    )
    store_encrypted_fields(
        "encrypted_files", file_id, {"original_name": original_name}, metadata={"subdir": subdir}, conn=conn
    )

    file_hmac = compute_envelope_hmac(
        entity_type="encrypted_files",
        entity_id=file_id,
        field_name="file_blob",
        ciphertext_b64=ct_sha,
        nonce_b64=nonce_b64,
        auth_tag_b64=tag_b64,
        algorithm="AES-256-GCM",
        wrap_algorithm=wrap_algo,
        key_id=key_id,
        key_version=key_version,
        metadata={"subdir": subdir, "mime_type": mime_type},
    )

    target_dir = Path(upload_root) / subdir
    target_dir.mkdir(parents=True, exist_ok=True)
    enc_filename = f"{file_id}.enc"
    target_path = target_dir / enc_filename
    target_path.write_bytes(ciphertext)

    execute(
        """
        INSERT INTO encrypted_files (
            file_id, subdir, owner_id, entity_type, entity_id,
            original_name_enc, mime_type, storage_path, ciphertext_sha256,
            nonce_b64, auth_tag_b64, wrapped_dek_b64, wrap_algorithm,
            key_id, key_version, hmac_sha256, size_bytes
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            file_id, subdir, owner_id, entity_type, entity_id,
            name_env["ciphertext_b64"], mime_type, str(target_path), ct_sha,
            nonce_b64, tag_b64, wdek_b64, wrap_algo,
            key_id, key_version, file_hmac, len(raw_bytes),
        ),
        conn=conn,
    )

    return {
        "file_id": file_id,
        "url": f"/api/security/files/{file_id}",
        "name": original_name[:255],
        "mime": mime_type,
    }


def read_encrypted_upload(file_id: str, actor_user_id: int | None = None, ip_address: str | None = None) -> tuple[bytes, str, str]:
    """Verify HMAC + decrypt an encrypted file blob from disk."""
    row = fetch_one("SELECT * FROM encrypted_files WHERE file_id = %s", (file_id,))
    if not row:
        raise AppError("File not found.", 404, "NOT_FOUND")

    p = Path(row["storage_path"])
    if not p.exists():
        raise AppError("Encrypted file blob missing on storage.", 404, "NOT_FOUND")
    ciphertext = p.read_bytes()
    actual_sha = hashlib.sha256(ciphertext).hexdigest()

    # Check both ciphertext digest and record HMAC
    expected_mac = compute_envelope_hmac(
        entity_type="encrypted_files",
        entity_id=file_id,
        field_name="file_blob",
        ciphertext_b64=actual_sha,
        nonce_b64=row["nonce_b64"],
        auth_tag_b64=row["auth_tag_b64"],
        algorithm="AES-256-GCM",
        wrap_algorithm=row["wrap_algorithm"],
        key_id=row["key_id"],
        key_version=int(row["key_version"]),
        metadata={"subdir": row["subdir"], "mime_type": row["mime_type"]},
    )
    from ..crypto.hmac_sha256 import constant_time_compare
    if actual_sha != row["ciphertext_sha256"] or not constant_time_compare(expected_mac, row["hmac_sha256"]):
        record_security_event(
            event_type="hmac_verification_failed",
            outcome="blocked",
            user_id=actor_user_id,
            severity="critical",
            ip_address=ip_address,
            metadata={"entity_type": "encrypted_files", "file_id": file_id},
        )
        raise IntegrityViolationError("Encrypted file failed integrity verification.")

    _, priv_obj = get_private_key(row["key_id"])
    dek = rsa_oaep_decrypt(priv_obj, base64.b64decode(row["wrapped_dek_b64"]))
    aad = f"encrypted_files:{file_id}:{row['subdir']}:v{row['key_version']}".encode("utf-8")
    plaintext = aes_gcm_decrypt(
        dek,
        ciphertext,
        base64.b64decode(row["nonce_b64"]),
        base64.b64decode(row["auth_tag_b64"]),
        aad=aad,
    )
    name_fields = load_encrypted_fields("encrypted_files", file_id, actor_user_id=actor_user_id, ip_address=ip_address)
    filename = name_fields.get("original_name", f"{file_id}.bin")
    return plaintext, filename, row["mime_type"]
