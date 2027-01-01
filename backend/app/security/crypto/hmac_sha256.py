"""Custom RFC 2104 HMAC-SHA256 (and HMAC-SHA1 helper for RFC 6238 TOTP) implementation.

Uses ONLY hashlib SHA-256 / SHA-1 as the underlying hash compression primitive.
The HMAC ipad/opad construction and constant-time comparison are implemented
explicitly in Python rather than calling Python's stdlib ``hmac`` module.
"""
from __future__ import annotations

import hashlib

BLOCK_SIZE = 64  # 512-bit block size for both SHA-256 and SHA-1
SHA256_DIGEST_SIZE = 32
IPAD_BYTE = 0x36
OPAD_BYTE = 0x5C


def constant_time_compare(a: bytes | str, b: bytes | str) -> bool:
    """Compare two byte strings or UTF-8 strings in constant time relative to length.

    Avoids short-circuiting on the first differing byte to mitigate timing side channels.
    """
    if isinstance(a, str):
        a = a.encode("utf-8")
    if isinstance(b, str):
        b = b.encode("utf-8")
    if len(a) != len(b):
        return False
    diff = 0
    for x, y in zip(a, b):
        diff |= x ^ y
    return diff == 0


def _prepare_key_pads(key: bytes, hash_fn, block_size: int = BLOCK_SIZE):
    """Compute outer (K' XOR opad) and inner (K' XOR ipad) pad blocks per RFC 2104."""
    if len(key) > block_size:
        key = hash_fn(key).digest()
    if len(key) < block_size:
        key = key + b"\x00" * (block_size - len(key))

    inner_pad = bytes(b ^ IPAD_BYTE for b in key)
    outer_pad = bytes(b ^ OPAD_BYTE for b in key)
    return inner_pad, outer_pad


def prepare_hmac_sha256_contexts(key: bytes):
    """Return precomputed inner/outer SHA-256 hash states for fast repeated HMAC (e.g. PBKDF2)."""
    inner_pad, outer_pad = _prepare_key_pads(key, hashlib.sha256, BLOCK_SIZE)
    return hashlib.sha256(inner_pad), hashlib.sha256(outer_pad)


def hmac_sha256(key: bytes, message: bytes) -> bytes:
    """Compute RFC 2104 HMAC-SHA256(key, message) = H((K' XOR opad) || H((K' XOR ipad) || m))."""
    if not isinstance(key, (bytes, bytearray)):
        raise TypeError("HMAC key must be bytes.")
    if not isinstance(message, (bytes, bytearray)):
        raise TypeError("HMAC message must be bytes.")

    inner_pad, outer_pad = _prepare_key_pads(bytes(key), hashlib.sha256, BLOCK_SIZE)
    inner_digest = hashlib.sha256(inner_pad + bytes(message)).digest()
    return hashlib.sha256(outer_pad + inner_digest).digest()


def hmac_sha256_hex(key: bytes, message: bytes) -> str:
    """Return lowercase hexadecimal HMAC-SHA256 digest."""
    return hmac_sha256(key, message).hex()


def verify_hmac_sha256(key: bytes, message: bytes, expected_hex: str) -> bool:
    """Verify HMAC-SHA256 digest using constant-time comparison."""
    if not expected_hex or not isinstance(expected_hex, str):
        return False
    actual_hex = hmac_sha256_hex(key, message)
    return constant_time_compare(actual_hex, expected_hex.strip().lower())


def hmac_sha1(key: bytes, message: bytes) -> bytes:
    """Compute RFC 2104 HMAC-SHA1 strictly for RFC 6238 authenticator-app TOTP compatibility."""
    inner_pad, outer_pad = _prepare_key_pads(bytes(key), hashlib.sha1, BLOCK_SIZE)
    inner_digest = hashlib.sha1(inner_pad + bytes(message)).digest()
    return hashlib.sha1(outer_pad + inner_digest).digest()
