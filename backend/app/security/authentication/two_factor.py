"""RFC 6238 TOTP Two-Factor Authentication + encrypted secret + recovery codes.

- Uses our explicit RFC 2104 ``hmac_sha1`` (standard authenticator-app compatibility
  for Google Authenticator / Authy / Microsoft Authenticator).
- Stores TOTP secrets encrypted with our from-scratch chunked RSA-OAEP-2048 encryption.
- Prevents OTP replay via ``totp_last_timestep`` tracking.
- Enforces failed-attempt rate limiting / temporary lockout.
- Generates hashed single-use recovery codes via custom HMAC/SHA-256.
"""
from __future__ import annotations

import base64
import io
import secrets
import struct
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import segno

from ...config import Config
from ..crypto.hmac_sha256 import constant_time_compare, hmac_sha1, hmac_sha256_hex
from ..services.secure_storage import decrypt_envelope, encrypt_envelope

TOTP_PERIOD = 30
TOTP_DIGITS = 6
TOTP_DRIFT_STEPS = 1
MAX_TOTP_FAILURES = 5
LOCKOUT_MINUTES = 5
RECOVERY_CODE_COUNT = 8


def generate_totp_secret() -> str:
    """Return a 160-bit Base32 secret (32 uppercase Base32 chars without padding)."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def compute_totp_code(secret_b32: str, timestep: int, digits: int = TOTP_DIGITS) -> str:
    pad_len = (-len(secret_b32)) % 8
    key = base64.b32decode(secret_b32.upper() + "=" * pad_len, casefold=True)
    counter = struct.pack(">Q", timestep)
    digest = hmac_sha1(key, counter)
    offset = digest[-1] & 0x0F
    binary = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(binary % (10**digits)).zfill(digits)


def verify_totp_code(
    secret_b32: str,
    code: str,
    last_timestep: int | None = None,
    now_ts: float | None = None,
) -> tuple[bool, int | None, str]:
    """Verify a 6-digit TOTP code with drift tolerance and replay protection.

    Returns ``(is_valid, matched_timestep, reason)``.
    """
    cleaned = "".join(ch for ch in str(code or "") if ch.isdigit())
    if len(cleaned) != TOTP_DIGITS:
        return False, None, "invalid_format"

    current_step = int((now_ts if now_ts is not None else time.time()) // TOTP_PERIOD)
    for delta in range(-TOTP_DRIFT_STEPS, TOTP_DRIFT_STEPS + 1):
        step = current_step + delta
        if step < 0:
            continue
        expected = compute_totp_code(secret_b32, step)
        if constant_time_compare(cleaned, expected):
            if last_timestep is not None and step <= int(last_timestep):
                return False, None, "replay_detected"
            return True, step, "ok"
    return False, None, "invalid_code"


def build_otpauth_uri(secret_b32: str, account_label: str) -> str:
    issuer = Config.TOTP_ISSUER
    label = quote(f"{issuer}:{account_label}")
    return f"otpauth://totp/{label}?secret={secret_b32}&issuer={quote(issuer)}&algorithm=SHA1&digits={TOTP_DIGITS}&period={TOTP_PERIOD}"


def generate_qr_svg_data_uri(otpauth_uri: str) -> str:
    """Render a crisp inline SVG data-URI QR code offline via segno."""
    qr = segno.make(otpauth_uri, error="m")
    buf = io.BytesIO()
    qr.save(buf, kind="svg", scale=5, border=2, dark="#0b1e3b", light="#ffffff")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


def encrypt_totp_secret(user_id: int, field_name: str, secret_b32: str, conn=None) -> dict:
    return encrypt_envelope(
        entity_type="user_security",
        entity_id=user_id,
        field_name=field_name,
        plaintext=secret_b32,
        metadata={},
        purpose_override="rsa_encryption",
        conn=conn,
    )


def decrypt_totp_secret(user_id: int, envelope: dict, ip_address: str | None = None, conn=None) -> str:
    return decrypt_envelope(envelope, actor_user_id=user_id, ip_address=ip_address, conn=conn).decode("utf-8")


def generate_recovery_codes(count: int = RECOVERY_CODE_COUNT) -> tuple[list[str], list[str]]:
    """Generate human-readable one-time recovery codes + their HMAC-SHA256 hashes."""
    plain_codes = []
    hashed_codes = []
    key = bytes.fromhex(Config.CRYPTO_BLIND_INDEX_KEY_HEX)
    for _ in range(count):
        raw = f"{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}"
        plain_codes.append(raw)
        hashed_codes.append(hmac_sha256_hex(key, f"recovery:{raw}".encode("utf-8")))
    return plain_codes, hashed_codes


def consume_recovery_code(code: str, stored_hashes: list[str]) -> tuple[bool, list[str]]:
    """Verify and consume one recovery code in constant time; returns ``(matched, remaining_hashes)``."""
    normalized = str(code or "").strip().upper()
    if not normalized or not stored_hashes:
        return False, stored_hashes or []
    key = bytes.fromhex(Config.CRYPTO_BLIND_INDEX_KEY_HEX)
    candidate_hash = hmac_sha256_hex(key, f"recovery:{normalized}".encode("utf-8"))

    matched_idx = -1
    for idx, h in enumerate(stored_hashes):
        if constant_time_compare(candidate_hash, str(h)):
            matched_idx = idx
    if matched_idx == -1:
        return False, stored_hashes
    remaining = [h for i, h in enumerate(stored_hashes) if i != matched_idx]
    return True, remaining


def is_totp_locked(locked_until) -> bool:
    if not locked_until:
        return False
    return locked_until > datetime.now(timezone.utc)


def compute_lockout_time():
    return datetime.now(timezone.utc) + timedelta(minutes=LOCKOUT_MINUTES)
