"""From-scratch Elliptic Curve Diffie-Hellman (ECDH) on NIST P-256.

Derives shared symmetric keys using our custom HKDF-SHA256 construction.
"""
from __future__ import annotations

from .ecc import ECPoint, P256_COORD_BYTES, P256_N, is_valid_point, scalar_multiply
from .hkdf import hkdf_sha256


def compute_shared_secret(private_scalar: int, peer_public_key: ECPoint) -> bytes:
    """Compute raw ECDH shared secret Z = (d * Q_peer).x encoded as 32 big-endian bytes."""
    if not (1 <= private_scalar < P256_N):
        raise ValueError("Private scalar out of range [1, n - 1].")
    if not is_valid_point(peer_public_key):
        raise ValueError("Peer public key is not a valid NIST P-256 point.")
    shared_point = scalar_multiply(private_scalar, peer_public_key)
    if shared_point is None:
        raise ValueError("ECDH produced point at infinity.")
    return shared_point.x.to_bytes(P256_COORD_BYTES, "big")


def derive_shared_key(
    private_scalar: int,
    peer_public_key: ECPoint,
    length: int = 32,
    salt: bytes | None = None,
    info: bytes = b"CampusCall-ECDH-P256",
) -> bytes:
    """Compute ECDH shared secret and derive a ``length``-byte key via custom HKDF-SHA256."""
    z = compute_shared_secret(private_scalar, peer_public_key)
    return hkdf_sha256(ikm=z, length=length, salt=salt, info=info)
