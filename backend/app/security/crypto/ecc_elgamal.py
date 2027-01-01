"""Pure Asymmetric ECC ElGamal Encryption on NIST P-256 (ZERO symmetric encryption!).

Mathematical Construction (per <=29-byte chunk):
1. Embed plaintext chunk onto a valid curve point M using Koblitz embedding.
2. Sender picks a fresh random scalar r in [1, n - 1].
3. Computes C1 = r * G  and  C2 = M + r * Q_recipient  (pure elliptic-curve group ops).
4. Recipient decrypts using private scalar d:
     M = C2 - d * C1  =  (M + r*d*G) - d*(r*G)  =  M.
5. Decodes point M back to the exact original chunk bytes.

Wire format:
  b"ECEL" (4B) || num_chunks (4B BE) || [C1 (65B uncompressed) || C2 (65B uncompressed)] * num_chunks

NOTE: Uses ZERO AES, ZERO XOR masking, ZERO symmetric ciphers. Pure asymmetric ECC!
"""
from __future__ import annotations

import struct

from .ecc import (
    ECPoint,
    G,
    MAX_EMBED_BYTES,
    decode_point_to_bytes,
    encode_bytes_to_point,
    generate_private_key,
    point_add,
    point_negate,
    scalar_multiply,
)

MAGIC = b"ECEL"
POINT_BYTES = 65  # SEC1 uncompressed P-256 point (0x04 || x || y)
PAIR_BYTES = POINT_BYTES * 2


def ecc_elgamal_encrypt_block(public_key: ECPoint, chunk: bytes) -> bytes:
    """Encrypt a single <=29-byte chunk as curve point pair (C1, C2)."""
    m_point = encode_bytes_to_point(chunk)
    r = generate_private_key()
    c1 = scalar_multiply(r, G)
    r_q = scalar_multiply(r, public_key)
    c2 = point_add(m_point, r_q)
    if c1 is None or c2 is None:
        raise ValueError("ECC ElGamal produced point at infinity.")
    return c1.to_uncompressed_bytes() + c2.to_uncompressed_bytes()


def ecc_elgamal_decrypt_block(private_scalar: int, block: bytes) -> bytes:
    """Decrypt a single 130-byte (C1 || C2) curve point pair."""
    if len(block) != PAIR_BYTES:
        raise ValueError("Invalid ECC ElGamal block length.")
    c1 = ECPoint.from_uncompressed_bytes(block[:POINT_BYTES])
    c2 = ECPoint.from_uncompressed_bytes(block[POINT_BYTES:])
    shared = scalar_multiply(private_scalar, c1)
    m_point = point_add(c2, point_negate(shared))
    if m_point is None:
        raise ValueError("ECC ElGamal decryption yielded point at infinity.")
    return decode_point_to_bytes(m_point)


def ecc_elgamal_encrypt(public_key: ECPoint, plaintext: bytes) -> bytes:
    """Encrypt arbitrary-length bytes using pure chunked NIST P-256 ECC ElGamal."""
    if not isinstance(plaintext, (bytes, bytearray)):
        raise TypeError("Plaintext must be bytes.")
    raw = bytes(plaintext)
    if len(raw) == 0:
        return MAGIC + struct.pack(">I", 0)

    chunks = [raw[i : i + MAX_EMBED_BYTES] for i in range(0, len(raw), MAX_EMBED_BYTES)]
    out = bytearray(MAGIC + struct.pack(">I", len(chunks)))
    for chunk in chunks:
        out.extend(ecc_elgamal_encrypt_block(public_key, chunk))
    return bytes(out)


def ecc_elgamal_decrypt(private_scalar: int, ciphertext: bytes) -> bytes:
    """Decrypt arbitrary-length payload produced by ``ecc_elgamal_encrypt``."""
    if len(ciphertext) < 8 or ciphertext[:4] != MAGIC:
        raise ValueError("Invalid ECC ElGamal ciphertext header.")
    num_chunks = struct.unpack(">I", ciphertext[4:8])[0]
    expected_len = 8 + num_chunks * PAIR_BYTES
    if len(ciphertext) != expected_len:
        raise ValueError("Truncated or corrupted ECC ElGamal ciphertext.")

    out = bytearray()
    offset = 8
    for _ in range(num_chunks):
        block = ciphertext[offset : offset + PAIR_BYTES]
        out.extend(ecc_elgamal_decrypt_block(private_scalar, block))
        offset += PAIR_BYTES
    return bytes(out)
