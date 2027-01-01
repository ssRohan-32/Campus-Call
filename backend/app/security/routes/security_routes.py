"""Security administration, public key distribution, encrypted file download,
audit logs & live pure-asymmetric cryptography demonstration routes.
"""
from __future__ import annotations

import base64
import io
import secrets

from flask import Blueprint, g, jsonify, request, send_file

from ...auth import require_auth, require_roles
from ...db import fetch_all, fetch_one
from ...errors import AppError, ForbiddenError
from ...validators import parse_pagination, require_str
from ..authentication.token_signing import sign_access_token, verify_access_token
from ..crypto.ecc import generate_ecc_keypair
from ..crypto.ecc_elgamal import ecc_elgamal_decrypt, ecc_elgamal_encrypt
from ..crypto.ecdh import compute_shared_secret, derive_shared_key
from ..crypto.ecdsa import ecdsa_sign, ecdsa_verify, encode_signature
from ..crypto.pbkdf2 import pbkdf2_hmac_sha256
from ..crypto.rsa_oaep import rsa_oaep_decrypt_chunked, rsa_oaep_encrypt_chunked
from ..key_management.key_manager import (
    get_active_key_meta,
    get_private_key,
    get_public_key,
    list_key_metadata,
    list_public_keys,
)
from ..key_management.key_rotation import list_rotation_history, rotate_key
from ..services.audit_service import get_security_overview_stats, list_security_events, record_security_event
from ..services.integrity_service import verify_envelope_hmac
from ..services.secure_storage import read_encrypted_upload

security_bp = Blueprint("security", __name__, url_prefix="/api/security")


# ---------- Public Key Distribution Endpoint ----------
@security_bp.get("/keys/public")
def public_key_distribution():
    """Distribute active public keys (NEVER private keys) for verification & key exchange."""
    return jsonify({"items": list_public_keys()})


# ---------- Authenticated & Authorized Encrypted File Download ----------
@security_bp.get("/files/<file_id>")
@require_auth
def download_encrypted_file(file_id: str):
    meta = fetch_one("SELECT * FROM encrypted_files WHERE file_id = %s", (file_id,))
    if not meta:
        raise AppError("File not found.", 404, "NOT_FOUND")

    user = g.current_user
    is_staff = user["role"] in {"moderator", "superadmin"}
    is_owner = meta.get("owner_id") == user["id"]

    if not (is_staff or is_owner):
        if meta["entity_type"] == "tasks" and meta.get("entity_id"):
            task = fetch_one(
                """
                SELECT t.status, t.creator_id, ta.student_id AS assignee_id
                FROM tasks t
                LEFT JOIN task_assignments ta ON ta.task_id = t.id AND ta.status IN ('active','submitted','completed')
                WHERE t.id = %s
                """,
                (meta["entity_id"],),
            )
            allowed = task and (
                task["status"] == "open"
                or task["creator_id"] == user["id"]
                or task["assignee_id"] == user["id"]
            )
            if not allowed:
                record_security_event("unauthorized_access", "blocked", user["id"], "warning", request.remote_addr, metadata={"file_id": file_id})
                raise ForbiddenError("You are not authorized to access this encrypted file.")
        else:
            record_security_event("unauthorized_access", "blocked", user["id"], "warning", request.remote_addr, metadata={"file_id": file_id})
            raise ForbiddenError("You are not authorized to access this encrypted file.")

    plaintext, filename, mime_type = read_encrypted_upload(file_id, actor_user_id=user["id"], ip_address=request.remote_addr)
    return send_file(io.BytesIO(plaintext), mimetype=mime_type, as_attachment=False, download_name=filename)


# ---------- SuperAdmin Security Overview ----------
@security_bp.get("/overview")
@require_roles("superadmin")
def security_overview():
    return jsonify(
        {
            "stats": get_security_overview_stats(),
            "keys": list_key_metadata(),
            "rotation_history": list_rotation_history(15),
            "recent_events": list_security_events(page=1, page_size=12)["items"],
        }
    )


@security_bp.get("/keys")
@require_roles("superadmin")
def keys_list():
    return jsonify({"items": list_key_metadata()})


@security_bp.get("/keys/rotations")
@require_roles("superadmin")
def key_rotations():
    return jsonify({"items": list_rotation_history(50)})


@security_bp.post("/keys/rotate")
@require_roles("superadmin")
def trigger_key_rotation():
    data = request.get_json(silent=True) or {}
    purpose = require_str(data, "purpose", "Key purpose", min_len=5, max_len=40)
    notes = str(data.get("notes", "")).strip()[:500]
    try:
        result = rotate_key(
            purpose=purpose,
            initiated_by=g.current_user["id"],
            notes=notes or "Rotated via SuperAdmin Security Dashboard.",
            ip_address=request.remote_addr,
        )
    except ValueError as exc:
        raise AppError(str(exc), 400, "INVALID_PURPOSE")
    return jsonify({**result, "message": f"Key '{purpose}' rotated and records re-encrypted & verified."})


@security_bp.get("/audit-logs")
@require_roles("superadmin")
def audit_logs():
    page, page_size, _ = parse_pagination(request.args, default_size=25)
    return jsonify(
        list_security_events(
            event_type=request.args.get("event_type") or None,
            outcome=request.args.get("outcome") or None,
            severity=request.args.get("severity") or None,
            search=request.args.get("search", ""),
            page=page,
            page_size=page_size,
        )
    )


@security_bp.get("/ciphertext-sample")
@require_roles("superadmin")
def ciphertext_sample():
    rows = fetch_all(
        """
        SELECT entity_type, entity_id, field_name, algorithm, wrap_algorithm,
               key_id, key_version,
               LEFT(ciphertext_b64, 48) AS ciphertext_preview,
               nonce_b64, auth_tag_b64,
               hmac_sha256, updated_at
        FROM encrypted_records
        ORDER BY updated_at DESC
        LIMIT 20
        """
    )
    user_placeholders = fetch_all(
        "SELECT id, full_name, username, email, phone, is_encrypted FROM users ORDER BY id ASC LIMIT 8"
    )
    return jsonify(
        {
            "encrypted_envelopes": [
                {**r, "updated_at": r["updated_at"].isoformat() if r.get("updated_at") else None}
                for r in rows
            ],
            "users_table_raw": user_placeholders,
        }
    )


# ---------- Interactive Pure-Asymmetric Mentor Demonstrations ----------
@security_bp.post("/demo/rsa-oaep")
@require_roles("superadmin")
def demo_rsa_oaep():
    data = request.get_json(silent=True) or {}
    msg = str(data.get("message") or "rafiq.ahmed@g.bracu.ac.bd — Pure RSA-OAEP-2048 Demo").encode("utf-8")[:500]
    meta = get_active_key_meta("rsa_encryption")
    _, pub = get_public_key(meta["key_id"])
    _, priv = get_private_key(meta["key_id"])
    ct = rsa_oaep_encrypt_chunked(pub, msg, label=b"mentor-demo")
    recovered = rsa_oaep_decrypt_chunked(priv, ct, label=b"mentor-demo")
    return jsonify(
        {
            "algorithm": "Pure Chunked RSA-OAEP-2048 (ZERO symmetric encryption)",
            "key_id": meta["key_id"],
            "key_version": int(meta["version"]),
            "padding": "RFC 8017 RSAES-OAEP (SHA-256 + MGF1-SHA256)",
            "original_message": msg.decode("utf-8"),
            "ciphertext_b64_preview": base64.b64encode(ct).decode("ascii")[:96] + "...",
            "ciphertext_bytes": len(ct),
            "recovered_message": recovered.decode("utf-8"),
            "match": recovered == msg,
        }
    )


@security_bp.post("/demo/ecc-suite")
@require_roles("superadmin")
def demo_ecc_suite():
    data = request.get_json(silent=True) or {}
    msg = str(data.get("message") or "BRACU CampusCall Pure ECC ElGamal + ECDH + ECDSA").encode("utf-8")[:240]
    alice_pub, alice_priv = generate_ecc_keypair()
    bob_pub, bob_priv = generate_ecc_keypair()

    # Pure ECC ElGamal encryption (Koblitz embedding -> C1=rG, C2=M+rQ -> M=C2-dC1)
    ct = ecc_elgamal_encrypt(bob_pub, msg)
    recovered = ecc_elgamal_decrypt(bob_priv, ct)

    # ECDH shared secret agreement
    z_alice = compute_shared_secret(alice_priv, bob_pub)
    z_bob = compute_shared_secret(bob_priv, alice_pub)
    k_alice = derive_shared_key(alice_priv, bob_pub)
    k_bob = derive_shared_key(bob_priv, alice_pub)

    # ECDSA signing & tamper detection
    sig = ecdsa_sign(alice_priv, msg)
    sig_valid = ecdsa_verify(alice_pub, msg, sig)
    tampered_valid = ecdsa_verify(alice_pub, msg + b"!", sig)

    return jsonify(
        {
            "curve": "NIST P-256 (secp256r1) — Pure Asymmetric Group Arithmetic (ZERO AES)",
            "alice_public_qx_preview": hex(alice_pub.x)[2:].zfill(64)[:24] + "...",
            "bob_public_qx_preview": hex(bob_pub.x)[2:].zfill(64)[:24] + "...",
            "ecc_elgamal_ciphertext_bytes": len(ct),
            "ecc_elgamal_ciphertext_preview": base64.b64encode(ct).decode("ascii")[:80] + "...",
            "ecc_elgamal_recovered": recovered.decode("utf-8"),
            "ecc_elgamal_match": recovered == msg,
            "ecdh_secrets_match": z_alice == z_bob,
            "hkdf_keys_match": k_alice == k_bob,
            "ecdsa_signature_preview": encode_signature(sig).hex()[:32] + "...",
            "ecdsa_valid": sig_valid,
            "ecdsa_tampered_rejected": not tampered_valid,
        }
    )


@security_bp.post("/demo/hmac-tamper")
@require_roles("superadmin")
def demo_hmac_tamper():
    row = fetch_one("SELECT * FROM encrypted_records ORDER BY id ASC LIMIT 1")
    if not row:
        return jsonify({"error": "No encrypted records available."}), 404
    original_ok = verify_envelope_hmac(row, actor_user_id=g.current_user["id"], ip_address=request.remote_addr)

    tampered = dict(row)
    ct = tampered["ciphertext_b64"]
    tampered["ciphertext_b64"] = ("A" if ct[0] != "A" else "B") + ct[1:]
    tampered_ok = verify_envelope_hmac(tampered, actor_user_id=g.current_user["id"], ip_address=request.remote_addr)

    return jsonify(
        {
            "inspected_record": f"{row['entity_type']}:{row['entity_id']}.{row['field_name']}",
            "algorithm": row["algorithm"],
            "stored_hmac_preview": row["hmac_sha256"][:24] + "...",
            "original_verified": original_ok,
            "tampered_verified": tampered_ok,
            "tamper_detected": not tampered_ok,
            "note": "Tamper check logged a critical hmac_verification_failed event in security_audit_logs.",
        }
    )


@security_bp.post("/demo/pbkdf2")
@require_roles("superadmin")
def demo_pbkdf2():
    data = request.get_json(silent=True) or {}
    iterations = min(int(data.get("iterations") or 10000), 100000)
    pw = str(data.get("password") or "Student@123")
    salt1 = secrets.token_bytes(16)
    salt2 = secrets.token_bytes(16)
    h1 = pbkdf2_hmac_sha256(pw, salt1, iterations=iterations).hex()
    h2 = pbkdf2_hmac_sha256(pw, salt2, iterations=iterations).hex()
    return jsonify(
        {
            "algorithm": "Custom PBKDF2-HMAC-SHA256",
            "iterations_tested": iterations,
            "salt_1_preview": salt1.hex(),
            "hash_1_preview": h1[:32] + "...",
            "salt_2_preview": salt2.hex(),
            "hash_2_preview": h2[:32] + "...",
            "unique_salts_produce_different_hashes": h1 != h2,
        }
    )


@security_bp.post("/demo/session-signature")
@require_roles("superadmin")
def demo_session_signature():
    tok, meta = sign_access_token(
        user_id=g.current_user["id"],
        role=g.current_user["role"],
        session_id="demo-sid",
        jti="demo-jti",
        ttl_seconds=60,
    )
    _, payload = verify_access_token(tok)
    parts = tok.split(".")
    bad_tok = f"{parts[0]}.{parts[1]}A.{parts[2]}"
    tampered_rejected = False
    try:
        verify_access_token(bad_tok)
    except Exception:
        tampered_rejected = True
    return jsonify(
        {
            "algorithm": "Custom ECDSA-P256 (ES256-CUSTOM)",
            "signing_key_id": meta["key_id"],
            "signing_key_version": meta["key_version"],
            "token_preview": tok[:42] + "...",
            "verified_payload": payload,
            "tampered_token_rejected": tampered_rejected,
        }
    )
