"""Custom RFC 5869 HKDF-SHA256 (Extract-and-Expand) implementation.

Built directly on our explicit HMAC-SHA256 implementation. Used exclusively by the
ECDH shared-secret key-agreement demonstration (NOT for symmetric payload encryption).
"""
from __future__ import annotations

import math

from .hmac_sha256 import SHA256_DIGEST_SIZE, hmac_sha256


def hkdf_extract(salt: bytes | None, ikm: bytes) -> bytes:
    """PRK = HMAC-SHA256(salt, IKM). Uses HashLen zero bytes if salt is omitted."""
    if not salt:
        salt = b"\x00" * SHA256_DIGEST_SIZE
    return hmac_sha256(salt, ikm)


def hkdf_expand(prk: bytes, info: bytes = b"", length: int = 32) -> bytes:
    """Expand pseudorandom key PRK into ``length`` output keying bytes."""
    if length < 1 or length > 255 * SHA256_DIGEST_SIZE:
        raise ValueError("Requested HKDF length out of RFC 5869 bounds.")

    n = math.ceil(length / SHA256_DIGEST_SIZE)
    okm = bytearray()
    prev = b""
    for i in range(1, n + 1):
        prev = hmac_sha256(prk, prev + info + bytes([i]))
        okm.extend(prev)
    return bytes(okm[:length])


def hkdf_sha256(ikm: bytes, length: int = 32, salt: bytes | None = None, info: bytes = b"") -> bytes:
    """Full HKDF-SHA256: Extract followed by Expand."""
    prk = hkdf_extract(salt, ikm)
    return hkdf_expand(prk, info, length)
