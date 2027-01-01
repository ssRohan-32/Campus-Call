"""Custom ECDSA-P256 signed session access tokens.

Does NOT use PyJWT or any external JWT signing library at runtime!
Format: ``<base64url(header_json)>.<base64url(payload_json)>.<base64url(raw_64b_ecdsa_sig)>``
Header contains: ``{"alg": "ES256-CUSTOM", "typ": "CCAT", "kid": key_id, "ver": version}``
"""
from __future__ import annotations

import base64
import json
import time

from ...errors import UnauthorizedError
from ..crypto.ecdsa import decode_signature, ecdsa_sign, ecdsa_verify, encode_signature
from ..key_management.key_manager import get_active_key_meta, get_private_key, get_public_key


def _b64u_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64u_decode(text: str) -> bytes:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + pad)


def sign_access_token(
    user_id: int,
    role: str,
    session_id: str,
    jti: str,
    ttl_seconds: int,
    conn=None,
) -> tuple[str, dict]:
    """Sign a short-lived access token using the active ``ecc_signing`` ECDSA-P256 key."""
    key_meta = get_active_key_meta("ecc_signing", conn=conn)
    _, priv_scalar = get_private_key(key_meta["key_id"], conn=conn)

    now = int(time.time())
    header = {
        "alg": "ES256-CUSTOM",
        "typ": "CCAT",
        "kid": key_meta["key_id"],
        "ver": int(key_meta["version"]),
    }
    payload = {
        "sub": int(user_id),
        "role": role,
        "sid": session_id,
        "jti": jti,
        "iat": now,
        "exp": now + int(ttl_seconds),
        "ver": int(key_meta["version"]),
    }

    h_part = _b64u_encode(json.dumps(header, sort_keys=True, separators=(",", ":")).encode("utf-8"))
    p_part = _b64u_encode(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_part}.{p_part}".encode("ascii")

    sig_pair = ecdsa_sign(priv_scalar, signing_input)
    s_part = _b64u_encode(encode_signature(sig_pair))
    token = f"{h_part}.{p_part}.{s_part}"
    return token, {"key_id": key_meta["key_id"], "key_version": int(key_meta["version"]), "exp": payload["exp"]}


def verify_access_token(token: str) -> tuple[dict, dict]:
    """Verify ECDSA-P256 signature and expiration of a custom access token.

    Returns ``(header, payload)`` or raises ``UnauthorizedError``.
    """
    if not token or not isinstance(token, str):
        raise UnauthorizedError("Authentication token is required.")
    parts = token.split(".")
    if len(parts) != 3:
        raise UnauthorizedError("Malformed authentication token.")

    h_part, p_part, s_part = parts
    try:
        header = json.loads(_b64u_decode(h_part).decode("utf-8"))
        payload = json.loads(_b64u_decode(p_part).decode("utf-8"))
        sig_bytes = _b64u_decode(s_part)
        sig_pair = decode_signature(sig_bytes)
    except Exception:
        raise UnauthorizedError("Invalid authentication token encoding.")

    if header.get("alg") != "ES256-CUSTOM" or header.get("typ") != "CCAT":
        raise UnauthorizedError("Unsupported token algorithm.")
    kid = header.get("kid")
    if not kid:
        raise UnauthorizedError("Token missing signing key identifier.")

    try:
        _, pub_point = get_public_key(kid)
    except Exception:
        raise UnauthorizedError("Unknown signing key version.")

    signing_input = f"{h_part}.{p_part}".encode("ascii")
    if not ecdsa_verify(pub_point, signing_input, sig_pair):
        raise UnauthorizedError("Invalid token signature.")

    now = int(time.time())
    if int(payload.get("exp", 0)) <= now:
        raise UnauthorizedError("Your session has expired. Please refresh or log in again.")

    return header, payload
