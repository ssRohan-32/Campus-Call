"""From-scratch ECDSA (Elliptic Curve Digital Signature Algorithm) on NIST P-256.

Uses SHA-256 message digest and RFC 6979-style deterministic nonce generation
(built on our custom HMAC-SHA256) so signing never suffers from nonce reuse!
"""
from __future__ import annotations

import hashlib

from .ecc import ECPoint, G, P256_N, is_valid_point, point_add, scalar_multiply
from .hmac_sha256 import hmac_sha256


def _hash_message(message: bytes) -> int:
    digest = hashlib.sha256(message).digest()
    return int.from_bytes(digest, "big") % P256_N


def _deterministic_k(private_scalar: int, msg_hash_bytes: bytes) -> int:
    """RFC 6979 deterministic nonce generation using custom HMAC-SHA256."""
    q_len = 32
    x = private_scalar.to_bytes(q_len, "big")
    h1_int = int.from_bytes(msg_hash_bytes, "big") % P256_N
    h1 = h1_int.to_bytes(q_len, "big")

    v = b"\x01" * 32
    k = b"\x00" * 32

    k = hmac_sha256(k, v + b"\x00" + x + h1)
    v = hmac_sha256(k, v)
    k = hmac_sha256(k, v + b"\x01" + x + h1)
    v = hmac_sha256(k, v)

    while True:
        v = hmac_sha256(k, v)
        candidate = int.from_bytes(v, "big")
        if 1 <= candidate < P256_N:
            return candidate
        k = hmac_sha256(k, v + b"\x00")
        v = hmac_sha256(k, v)


def ecdsa_sign(private_scalar: int, message: bytes) -> tuple[int, int]:
    """Sign ``message`` with NIST P-256 private scalar; returns ``(r, s)``."""
    if not (1 <= private_scalar < P256_N):
        raise ValueError("Invalid ECDSA private scalar.")
    digest = hashlib.sha256(message).digest()
    z = int.from_bytes(digest, "big") % P256_N
    k = _deterministic_k(private_scalar, digest)

    # Low-S canonicalization avoids signature malleability
    r_point = scalar_multiply(k, G)
    if r_point is None:
        raise ValueError("Signature point at infinity.")
    r = r_point.x % P256_N
    if r == 0:
        raise ValueError("ECDSA generated r == 0.")
    k_inv = pow(k, -1, P256_N)
    s = (k_inv * (z + r * private_scalar)) % P256_N
    if s == 0:
        raise ValueError("ECDSA generated s == 0.")
    if s > P256_N // 2:
        s = P256_N - s
    return r, s


def ecdsa_verify(public_key: ECPoint, message: bytes, signature: tuple[int, int]) -> bool:
    """Verify ECDSA signature ``(r, s)`` over ``message`` using NIST P-256 public key."""
    if not is_valid_point(public_key):
        return False
    r, s = signature
    if not (1 <= r < P256_N and 1 <= s < P256_N):
        return False

    z = _hash_message(message)
    w = pow(s, -1, P256_N)
    u1 = (z * w) % P256_N
    u2 = (r * w) % P256_N

    p1 = scalar_multiply(u1, G)
    p2 = scalar_multiply(u2, public_key)
    point = point_add(p1, p2)
    if point is None:
        return False
    return (point.x % P256_N) == r


def encode_signature(signature: tuple[int, int]) -> bytes:
    """Fixed 64-byte raw signature encoding: r (32B BE) || s (32B BE)."""
    r, s = signature
    return r.to_bytes(32, "big") + s.to_bytes(32, "big")


def decode_signature(data: bytes) -> tuple[int, int]:
    """Decode fixed 64-byte raw ECDSA signature."""
    if len(data) != 64:
        raise ValueError("Invalid ECDSA signature length.")
    r = int.from_bytes(data[:32], "big")
    s = int.from_bytes(data[32:], "big")
    return r, s
