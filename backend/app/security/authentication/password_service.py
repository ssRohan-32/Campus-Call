"""Password security service powered by our custom PBKDF2-HMAC-SHA256 module."""
from __future__ import annotations

import re
import secrets

from ...config import Config
from ...errors import ValidationError
from ..crypto.hmac_sha256 import constant_time_compare
from ..crypto.pbkdf2 import pbkdf2_hmac_sha256

PASSWORD_ALGO = "PBKDF2-HMAC-SHA256"
SALT_BYTES = 32  # 256-bit random salt per password


def validate_password_policy(password: str, min_len: int = 8) -> str:
    if not isinstance(password, str) or len(password) < min_len:
        raise ValidationError(f"Password must be at least {min_len} characters long.")
    if len(password) > 128:
        raise ValidationError("Password must be at most 128 characters.")
    if not re.search(r"[A-Z]", password):
        raise ValidationError("Password must include at least one uppercase letter.")
    if not re.search(r"[a-z]", password):
        raise ValidationError("Password must include at least one lowercase letter.")
    if not re.search(r"\d", password):
        raise ValidationError("Password must include at least one digit.")
    if not re.search(r"[^A-Za-z0-9]", password):
        raise ValidationError("Password must include at least one special character.")
    return password


def hash_password_pbkdf2(plain_password: str, iterations: int | None = None) -> dict:
    iters = int(iterations or Config.PBKDF2_ITERATIONS)
    salt = secrets.token_bytes(SALT_BYTES)
    dk = pbkdf2_hmac_sha256(plain_password, salt, iterations=iters, dklen=32)
    return {
        "password_algo": PASSWORD_ALGO,
        "password_salt": salt.hex(),
        "password_hash": dk.hex(),
        "password_iterations": iters,
    }


def verify_password_pbkdf2(
    plain_password: str,
    salt_hex: str,
    expected_hash_hex: str,
    iterations: int,
) -> bool:
    if not plain_password or not salt_hex or not expected_hash_hex:
        return False
    try:
        salt = bytes.fromhex(salt_hex)
        derived_hex = pbkdf2_hmac_sha256(
            plain_password, salt, iterations=int(iterations), dklen=32
        ).hex()
        return constant_time_compare(derived_hex, expected_hash_hex.lower())
    except (ValueError, TypeError):
        return False
