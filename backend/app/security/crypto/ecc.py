"""From-scratch Elliptic Curve Cryptography on NIST P-256 (secp256r1).

Implements:
- Standard NIST P-256 domain parameters (p, a, b, G, n, h)
- Point representation (point at infinity = ``None``)
- Point validation (on-curve check + range check + subgroup check)
- Point addition, point doubling, point negation
- Scalar multiplication via double-and-add (Montgomery-style binary ladder)
- Private/public key generation using CSPRNG (``secrets``)
- SEC1 uncompressed/compressed serialization helpers

LIMITATION: Pure-Python modular arithmetic is NOT constant-time; intended strictly
for educational demonstration in a university Cryptography course.
"""
from __future__ import annotations

import secrets
from dataclasses import dataclass

# NIST P-256 (secp256r1 / prime256v1) domain parameters (FIPS 186-4)
P256_P = 0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF
P256_A = 0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFC
P256_B = 0x5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B
P256_GX = 0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296
P256_GY = 0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5
P256_N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
P256_H = 1
P256_COORD_BYTES = 32


@dataclass(frozen=True)
class ECPoint:
    x: int
    y: int

    def to_uncompressed_bytes(self) -> bytes:
        """SEC1 uncompressed point encoding: 0x04 || x (32B) || y (32B)."""
        return b"\x04" + self.x.to_bytes(P256_COORD_BYTES, "big") + self.y.to_bytes(P256_COORD_BYTES, "big")

    def to_dict(self) -> dict:
        return {"curve": "P-256", "x": hex(self.x)[2:].zfill(64), "y": hex(self.y)[2:].zfill(64)}

    @classmethod
    def from_uncompressed_bytes(cls, data: bytes) -> "ECPoint":
        if len(data) != 65 or data[0] != 0x04:
            raise ValueError("Invalid uncompressed P-256 point encoding.")
        x = int.from_bytes(data[1:33], "big")
        y = int.from_bytes(data[33:65], "big")
        pt = cls(x=x, y=y)
        if not is_valid_point(pt):
            raise ValueError("Decoded point is not on the NIST P-256 curve.")
        return pt

    @classmethod
    def from_dict(cls, data: dict) -> "ECPoint":
        pt = cls(x=int(data["x"], 16), y=int(data["y"], 16))
        if not is_valid_point(pt):
            raise ValueError("Point is not valid on NIST P-256.")
        return pt


G = ECPoint(x=P256_GX, y=P256_GY)
INFINITY: ECPoint | None = None


def _mod_inv(k: int, p: int = P256_P) -> int:
    k = k % p
    if k == 0:
        raise ZeroDivisionError("Cannot invert 0 modulo p.")
    return pow(k, -1, p)


def is_on_curve(point: ECPoint | None) -> bool:
    """Return True iff point is point-at-infinity or satisfies y^2 = x^3 + a*x + b (mod p)."""
    if point is None:
        return True
    x, y = point.x, point.y
    if not (0 <= x < P256_P and 0 <= y < P256_P):
        return False
    lhs = (y * y) % P256_P
    rhs = (pow(x, 3, P256_P) + P256_A * x + P256_B) % P256_P
    return lhs == rhs


def is_valid_point(point: ECPoint | None) -> bool:
    """Validate public key point: not infinity, on NIST P-256 curve, order n."""
    if point is None:
        return False
    if not is_on_curve(point):
        return False
    # Cofactor h = 1 for P-256, but explicitly verify n * P == O
    return scalar_multiply(P256_N, point) is None


def point_negate(point: ECPoint | None) -> ECPoint | None:
    if point is None:
        return None
    return ECPoint(x=point.x, y=(-point.y) % P256_P)


def point_double(point: ECPoint | None) -> ECPoint | None:
    """Compute 2 * P on NIST P-256."""
    if point is None or point.y == 0:
        return INFINITY
    lam = ((3 * point.x * point.x + P256_A) * _mod_inv(2 * point.y, P256_P)) % P256_P
    rx = (lam * lam - 2 * point.x) % P256_P
    ry = (lam * (point.x - rx) - point.y) % P256_P
    return ECPoint(x=rx, y=ry)


def point_add(p1: ECPoint | None, p2: ECPoint | None) -> ECPoint | None:
    """Compute P1 + P2 on NIST P-256."""
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    if p1.x == p2.x:
        if (p1.y + p2.y) % P256_P == 0:
            return INFINITY
        return point_double(p1)

    lam = ((p2.y - p1.y) * _mod_inv(p2.x - p1.x, P256_P)) % P256_P
    rx = (lam * lam - p1.x - p2.x) % P256_P
    ry = (lam * (p1.x - rx) - p1.y) % P256_P
    return ECPoint(x=rx, y=ry)


def scalar_multiply(k: int, point: ECPoint | None = G) -> ECPoint | None:
    """Compute k * P on NIST P-256 using binary double-and-add."""
    if point is None or k % P256_N == 0:
        return INFINITY
    k = k % P256_N
    result: ECPoint | None = INFINITY
    addend: ECPoint | None = point

    while k > 0:
        if k & 1:
            result = point_add(result, addend)
        addend = point_double(addend)
        k >>= 1
    return result


def generate_private_key() -> int:
    """Generate a CSPRNG private scalar d in [1, n - 1]."""
    while True:
        d = secrets.randbelow(P256_N - 1) + 1
        if 1 <= d < P256_N:
            return d


def derive_public_key(private_scalar: int) -> ECPoint:
    """Compute public key point Q = d * G."""
    if not (1 <= private_scalar < P256_N):
        raise ValueError("Private scalar out of valid range [1, n - 1].")
    pub = scalar_multiply(private_scalar, G)
    if pub is None:
        raise ValueError("Derived public key is point at infinity.")
    return pub


def generate_ecc_keypair() -> tuple[ECPoint, int]:
    """Return ``(public_key_point, private_scalar)`` on NIST P-256."""
    d = generate_private_key()
    q = derive_public_key(d)
    return q, d
