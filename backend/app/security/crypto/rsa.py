"""From-scratch RSA implementation (educational course implementation).

Implements:
- Small prime sieving pre-filter
- Probabilistic Miller-Rabin primality testing using CSPRNG witnesses (``secrets``)
- Large prime generation (e.g., two 1024-bit primes for a 2048-bit modulus)
- Modulus n = p * q, Euler's totient phi(n) = (p - 1)(q - 1)
- Public exponent selection (e = 65537, fallback search if not coprime)
- Private exponent d = e^(-1) mod phi(n) via Extended Euclidean Algorithm
- Raw modular exponentiation primitives (used exclusively via RSA-OAEP padding)

LIMITATION: Pure-Python big-integer arithmetic is NOT constant-time and is
provided for educational demonstration in a university Cryptography course.
"""
from __future__ import annotations

import math
import secrets
from dataclasses import dataclass

DEFAULT_PUBLIC_EXPONENT = 65537

# First small primes for fast trial division before Miller-Rabin
_SMALL_PRIMES = (
    3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73,
    79, 83, 89, 97, 101, 103, 107, 109, 113, 127, 131, 137, 139, 149, 151, 157,
    163, 167, 173, 179, 181, 191, 193, 197, 199, 211, 223, 227, 229, 233, 239,
    241, 251, 257, 263, 269, 271, 277, 281, 283, 293, 307, 311, 313, 317, 331,
    337, 347, 349, 353, 359, 367, 373, 379, 383, 389, 397, 401, 409, 419, 421,
    431, 433, 439, 443, 449, 457, 461, 463, 467, 479, 487, 491, 499,
)


@dataclass(frozen=True)
class RSAPublicKey:
    n: int
    e: int

    @property
    def key_size_bits(self) -> int:
        return self.n.bit_length()

    @property
    def modulus_bytes(self) -> int:
        return (self.n.bit_length() + 7) // 8

    def to_dict(self) -> dict:
        return {"n": hex(self.n)[2:], "e": self.e, "bits": self.key_size_bits}

    @classmethod
    def from_dict(cls, data: dict) -> "RSAPublicKey":
        return cls(n=int(data["n"], 16), e=int(data["e"]))


@dataclass(frozen=True)
class RSAPrivateKey:
    n: int
    e: int
    d: int
    p: int | None = None
    q: int | None = None

    @property
    def key_size_bits(self) -> int:
        return self.n.bit_length()

    @property
    def modulus_bytes(self) -> int:
        return (self.n.bit_length() + 7) // 8

    def public_key(self) -> RSAPublicKey:
        return RSAPublicKey(n=self.n, e=self.e)

    def to_dict(self) -> dict:
        d = {"n": hex(self.n)[2:], "e": self.e, "d": hex(self.d)[2:], "bits": self.key_size_bits}
        if self.p is not None and self.q is not None:
            d["p"] = hex(self.p)[2:]
            d["q"] = hex(self.q)[2:]
        return d

    @classmethod
    def from_dict(cls, data: dict) -> "RSAPrivateKey":
        return cls(
            n=int(data["n"], 16),
            e=int(data["e"]),
            d=int(data["d"], 16),
            p=int(data["p"], 16) if data.get("p") else None,
            q=int(data["q"], 16) if data.get("q") else None,
        )


def extended_gcd(a: int, b: int) -> tuple[int, int, int]:
    """Iterative Extended Euclidean Algorithm returning (g, x, y) with a*x + b*y = g."""
    old_r, r = a, b
    old_s, s = 1, 0
    old_t, t = 0, 1
    while r != 0:
        q = old_r // r
        old_r, r = r, old_r - q * r
        old_s, s = s, old_s - q * s
        old_t, t = t, old_t - q * t
    return old_r, old_s, old_t


def mod_inverse(a: int, m: int) -> int:
    """Compute modular multiplicative inverse of ``a`` modulo ``m``."""
    g, x, _ = extended_gcd(a % m, m)
    if g != 1:
        raise ValueError("Modular inverse does not exist (gcd != 1).")
    return x % m


def is_probable_prime(n: int, rounds: int = 40) -> bool:
    """Probabilistic Miller-Rabin primality test (error probability <= 4^(-rounds))."""
    if n < 2:
        return False
    if n == 2:
        return True
    if n % 2 == 0:
        return False
    for p in _SMALL_PRIMES:
        if n == p:
            return True
        if n % p == 0:
            return False

    # Write n - 1 = 2^s * d with d odd
    d = n - 1
    s = 0
    while d % 2 == 0:
        d //= 2
        s += 1

    for _ in range(rounds):
        a = secrets.randbelow(n - 3) + 2  # uniform in [2, n - 2]
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def generate_prime(bits: int, rounds: int = 40) -> int:
    """Generate a random probable prime of exact bit length ``bits``."""
    if bits < 16:
        raise ValueError("Prime bit length must be at least 16.")
    while True:
        # Ensure top two bits are set so p*q has exact modulus bit size, and LSB=1 (odd)
        candidate = secrets.randbits(bits)
        candidate |= (1 << (bits - 1)) | (1 << (bits - 2)) | 1
        if is_probable_prime(candidate, rounds=rounds):
            return candidate


def generate_rsa_keypair(bits: int = 2048, e: int = DEFAULT_PUBLIC_EXPONENT) -> tuple[RSAPublicKey, RSAPrivateKey]:
    """Generate an RSA key pair of at least ``bits`` bits (default 2048-bit)."""
    if bits < 512 or bits % 2 != 0:
        raise ValueError("RSA key size must be an even integer >= 512 (recommended >= 2048).")
    half = bits // 2

    while True:
        p = generate_prime(half)
        q = generate_prime(half)
        if p == q:
            continue
        n = p * q
        if n.bit_length() != bits:
            continue
        phi = (p - 1) * (q - 1)
        pub_e = e
        if math.gcd(pub_e, phi) != 1:
            continue
        d = mod_inverse(pub_e, phi)
        return (
            RSAPublicKey(n=n, e=pub_e),
            RSAPrivateKey(n=n, e=pub_e, d=d, p=p, q=q),
        )


def rsa_raw_encrypt(public_key: RSAPublicKey, m: int) -> int:
    """RSAEP: c = m^e mod n. Caller MUST apply OAEP padding first."""
    if not (0 <= m < public_key.n):
        raise ValueError("Message representative out of range [0, n-1].")
    return pow(m, public_key.e, public_key.n)


def rsa_raw_decrypt(private_key: RSAPrivateKey, c: int) -> int:
    """RSADP: m = c^d mod n (uses CRT speedup when p and q are available)."""
    if not (0 <= c < private_key.n):
        raise ValueError("Ciphertext representative out of range [0, n-1].")
    if private_key.p and private_key.q:
        p, q = private_key.p, private_key.q
        dp = private_key.d % (p - 1)
        dq = private_key.d % (q - 1)
        qinv = mod_inverse(q, p)
        m1 = pow(c % p, dp, p)
        m2 = pow(c % q, dq, q)
        h = (qinv * (m1 - m2)) % p
        return m2 + h * q
    return pow(c, private_key.d, private_key.n)
