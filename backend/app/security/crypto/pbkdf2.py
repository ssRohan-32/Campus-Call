"""Custom RFC 8018 / PKCS#5 PBKDF2-HMAC-SHA256 key derivation implementation.

Does NOT call hashlib.pbkdf2_hmac at runtime. Uses our own explicit HMAC-SHA256
construction with precomputed ipad/opad SHA-256 states for practical speed at
600,000 iterations.
"""
from __future__ import annotations

import math
import struct

from .hmac_sha256 import SHA256_DIGEST_SIZE, prepare_hmac_sha256_contexts

DEFAULT_PBKDF2_ITERATIONS = 600_000


def pbkdf2_hmac_sha256(
    password: bytes | str,
    salt: bytes,
    iterations: int = DEFAULT_PBKDF2_ITERATIONS,
    dklen: int = 32,
) -> bytes:
    """Derive a key of length ``dklen`` bytes using PBKDF2-HMAC-SHA256.

    F(Password, Salt, c, i) = U_1 XOR U_2 XOR ... XOR U_c
      U_1 = PRF(Password, Salt || INT_32_BE(i))
      U_j = PRF(Password, U_{j-1})
    """
    if isinstance(password, str):
        password_bytes = password.encode("utf-8")
    else:
        password_bytes = bytes(password)

    if not isinstance(salt, (bytes, bytearray)):
        raise TypeError("Salt must be bytes.")
    if iterations < 1:
        raise ValueError("Iteration count must be at least 1.")
    if dklen < 1 or dklen > (2**32 - 1) * SHA256_DIGEST_SIZE:
        raise ValueError("Invalid derived key length.")

    inner_base, outer_base = prepare_hmac_sha256_contexts(password_bytes)
    num_blocks = math.ceil(dklen / SHA256_DIGEST_SIZE)
    derived = bytearray()

    for block_index in range(1, num_blocks + 1):
        # U_1 = HMAC(password, salt || INT_32_BE(block_index))
        h_in = inner_base.copy()
        h_in.update(salt)
        h_in.update(struct.pack(">I", block_index))
        h_out = outer_base.copy()
        h_out.update(h_in.digest())
        u = h_out.digest()

        # Accumulator T_i = U_1 XOR U_2 XOR ... XOR U_c using big-endian int XOR for speed
        t_int = int.from_bytes(u, "big")
        for _ in range(1, iterations):
            h_in = inner_base.copy()
            h_in.update(u)
            h_out = outer_base.copy()
            h_out.update(h_in.digest())
            u = h_out.digest()
            t_int ^= int.from_bytes(u, "big")

        derived.extend(t_int.to_bytes(SHA256_DIGEST_SIZE, "big"))

    return bytes(derived[:dklen])
