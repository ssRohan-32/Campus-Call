"""Canonical HMAC-SHA256 record integrity & user role protection service.

Uses our custom RFC 2104 HMAC-SHA256 implementation and a dedicated integrity
key (``CRYPTO_HMAC_KEY_HEX``) kept strictly separate from encryption keys.
"""
from __future__ import annotations

import json
from typing import Any

from ...config import Config
from ..crypto.hmac_sha256 import hmac_sha256_hex, verify_hmac_sha256
from .audit_service import record_security_event


def _get_hmac_key() -> bytes:
    key_hex = Config.CRYPTO_HMAC_KEY_HEX
    if not key_hex or len(key_hex) != 64:
        raise RuntimeError("CRYPTO_HMAC_KEY_HEX must be a 64-character hex string in environment.")
    return bytes.fromhex(key_hex)


def canonical_envelope_message(
    entity_type: str,
    entity_id: str,
    field_name: str,
    ciphertext_b64: str,
    nonce_b64: str,
    auth_tag_b64: str,
    algorithm: str,
    wrap_algorithm: str,
    key_id: str,
    key_version: int,
    metadata: dict[str, Any] | None = None,
) -> bytes:
    payload = {
        "entity_type": str(entity_type),
        "entity_id": str(entity_id),
        "field_name": str(field_name),
        "ciphertext_b64": str(ciphertext_b64),
        "nonce_b64": str(nonce_b64),
        "auth_tag_b64": str(auth_tag_b64),
        "algorithm": str(algorithm),
        "wrap_algorithm": str(wrap_algorithm),
        "key_id": str(key_id),
        "key_version": int(key_version),
        "metadata": metadata or {},
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def compute_envelope_hmac(
    entity_type: str,
    entity_id: str,
    field_name: str,
    ciphertext_b64: str,
    nonce_b64: str,
    auth_tag_b64: str,
    algorithm: str,
    wrap_algorithm: str,
    key_id: str,
    key_version: int,
    metadata: dict[str, Any] | None = None,
) -> str:
    msg = canonical_envelope_message(
        entity_type=entity_type,
        entity_id=entity_id,
        field_name=field_name,
        ciphertext_b64=ciphertext_b64,
        nonce_b64=nonce_b64,
        auth_tag_b64=auth_tag_b64,
        algorithm=algorithm,
        wrap_algorithm=wrap_algorithm,
        key_id=key_id,
        key_version=key_version,
        metadata=metadata,
    )
    return hmac_sha256_hex(_get_hmac_key(), msg)


def verify_envelope_hmac(row: dict, actor_user_id: int | None = None, ip_address: str | None = None) -> bool:
    """Verify HMAC-SHA256 of an ``encrypted_records`` row using constant-time compare."""
    msg = canonical_envelope_message(
        entity_type=row["entity_type"],
        entity_id=str(row["entity_id"]),
        field_name=row["field_name"],
        ciphertext_b64=row["ciphertext_b64"],
        nonce_b64=row["nonce_b64"],
        auth_tag_b64=row["auth_tag_b64"],
        algorithm=row["algorithm"],
        wrap_algorithm=row["wrap_algorithm"],
        key_id=row["key_id"],
        key_version=int(row["key_version"]),
        metadata=row.get("metadata_json") or {},
    )
    ok = verify_hmac_sha256(_get_hmac_key(), msg, row.get("hmac_sha256", ""))
    if not ok:
        # Use separate connection so audit log survives even if caller transaction rolls back!
        record_security_event(
            event_type="hmac_verification_failed",
            outcome="blocked",
            user_id=actor_user_id,
            severity="critical",
            ip_address=ip_address,
            metadata={
                "entity_type": row["entity_type"],
                "entity_id": str(row["entity_id"]),
                "field_name": row["field_name"],
                "key_id": row["key_id"],
            },
        )
    return ok


def compute_role_hmac(user_id: int, role_name: str, key_version: int = 1) -> str:
    """Protect security-critical user role assignment against direct DB tampering."""
    msg = json.dumps(
        {
            "table": "users",
            "user_id": int(user_id),
            "role": str(role_name),
            "hmac_version": int(key_version),
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hmac_sha256_hex(_get_hmac_key(), msg)


def verify_role_hmac(
    user_id: int,
    role_name: str,
    stored_hmac: str,
    key_version: int = 1,
    ip_address: str | None = None,
) -> bool:
    msg = json.dumps(
        {
            "table": "users",
            "user_id": int(user_id),
            "role": str(role_name),
            "hmac_version": int(key_version),
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    ok = verify_hmac_sha256(_get_hmac_key(), msg, stored_hmac or "")
    if not ok:
        record_security_event(
            event_type="role_integrity_failed",
            outcome="blocked",
            user_id=user_id,
            severity="critical",
            ip_address=ip_address,
            metadata={"user_id": user_id, "observed_role": role_name},
        )
    return ok
