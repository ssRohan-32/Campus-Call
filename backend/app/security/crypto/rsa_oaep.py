"""From-scratch RFC 8017 Section 7.1 RSAES-OAEP with SHA-256 and MGF1.

Wraps our custom RSA modular exponentiation primitives so NO textbook RSA is
ever used to encrypt Data Encryption Keys (DEKs) or messages.
"""
from __future__ import annotations

import hashlib
import math
import secrets
import struct

from .hmac_sha256 import constant_time_compare
from .rsa import RSAPrivateKey, RSAPublicKey, rsa_raw_decrypt, rsa_raw_encrypt

HASH_LEN = 32  # SHA-256 output length in bytes


def mgf1_sha256(seed: bytes, mask_len: int) -> bytes:
    """RFC 8017 Appendix B.2.1 Mask Generation Function MGF1 using SHA-256."""
    if mask_len > (2**32) * HASH_LEN:
        raise ValueError("Mask too long.")
    t = bytearray()
    counter_limit = math.ceil(mask_len / HASH_LEN)
    for counter in range(counter_limit):
        c = struct.pack(">I", counter)
        t.extend(hashlib.sha256(seed + c).digest())
    return bytes(t[:mask_len])


def _xor_bytes(a: bytes, b: bytes) -> bytes:
    return bytes(x ^ y for x, y in zip(a, b))


def rsa_oaep_encrypt(public_key: RSAPublicKey, message: bytes, label: bytes = b"") -> bytes:
    """Encrypt ``message`` using RSAES-OAEP-SHA256 (MGF1-SHA256)."""
    k = public_key.modulus_bytes
    max_msg_len = k - 2 * HASH_LEN - 2
    if len(message) > max_msg_len:
        raise ValueError(
            f"Message too long for RSA-OAEP ({len(message)} bytes; max {max_msg_len} bytes)."
        )

    l_hash = hashlib.sha256(label).digest()
    ps = b"\x00" * (k - len(message) - 2 * HASH_LEN - 2)
    db = l_hash + ps + b"\x01" + message

    seed = secrets.token_bytes(HASH_LEN)
    db_mask = mgf1_sha256(seed, k - HASH_LEN - 1)
    masked_db = _xor_bytes(db, db_mask)
    seed_mask = mgf1_sha256(masked_db, HASH_LEN)
    masked_seed = _xor_bytes(seed, seed_mask)

    em = b"\x00" + masked_seed + masked_db
    m_int = int.from_bytes(em, "big")
    c_int = rsa_raw_encrypt(public_key, m_int)
    return c_int.to_bytes(k, "big")


def rsa_oaep_decrypt(private_key: RSAPrivateKey, ciphertext: bytes, label: bytes = b"") -> bytes:
    """Decrypt ``ciphertext`` using RSAES-OAEP-SHA256 (MGF1-SHA256).

    Raises ``ValueError("Decryption error.")`` on any padding, length, or label mismatch
    to avoid leaking structural oracle details.
    """
    k = private_key.modulus_bytes
    if len(ciphertext) != k or k < 2 * HASH_LEN + 2:
        raise ValueError("Decryption error.")

    c_int = int.from_bytes(ciphertext, "big")
    if c_int >= private_key.n:
        raise ValueError("Decryption error.")

    m_int = rsa_raw_decrypt(private_key, c_int)
    em = m_int.to_bytes(k, "big")

    l_hash = hashlib.sha256(label).digest()
    y = em[0]
    masked_seed = em[1 : 1 + HASH_LEN]
    masked_db = em[1 + HASH_LEN :]

    seed_mask = mgf1_sha256(masked_db, HASH_LEN)
    seed = _xor_bytes(masked_seed, seed_mask)
    db_mask = mgf1_sha256(seed, k - HASH_LEN - 1)
    db = _xor_bytes(masked_db, db_mask)

    l_hash_prime = db[:HASH_LEN]
    rest = db[HASH_LEN:]

    # Find the 0x01 delimiter after zero padding bytes
    bad = y != 0 or not constant_time_compare(l_hash_prime, l_hash)
    sep_index = -1
    for idx, byte in enumerate(rest):
        if sep_index == -1:
            if byte == 0x01:
                sep_index = idx
            elif byte != 0x00:
                bad = True
                break
    if sep_index == -1 or bad:
        raise ValueError("Decryption error.")

    return rest[sep_index + 1 :]


CHUNKED_MAGIC = b"RSAO"


def rsa_oaep_encrypt_chunked(public_key: RSAPublicKey, plaintext: bytes, label: bytes = b"") -> bytes:
    """Encrypt arbitrary-length bytes using pure chunked RSAES-OAEP-SHA256 (NO symmetric cipher).

    For a 2048-bit modulus (k=256), each chunk carries up to 190 plaintext bytes and
    produces a 256-byte randomized OAEP block.
    Wire format: b"RSAO" (4B) || num_chunks (4B BE) || [256B block] * num_chunks
    """
    k = public_key.modulus_bytes
    max_chunk = k - 2 * HASH_LEN - 2
    if max_chunk <= 0:
        raise ValueError("RSA key too small for OAEP chunking.")

    raw = bytes(plaintext)
    if len(raw) == 0:
        return CHUNKED_MAGIC + struct.pack(">I", 0)

    chunks = [raw[i : i + max_chunk] for i in range(0, len(raw), max_chunk)]
    out = bytearray(CHUNKED_MAGIC + struct.pack(">I", len(chunks)))
    for ch in chunks:
        out.extend(rsa_oaep_encrypt(public_key, ch, label=label))
    return bytes(out)


def rsa_oaep_decrypt_chunked(private_key: RSAPrivateKey, ciphertext: bytes, label: bytes = b"") -> bytes:
    """Decrypt arbitrary-length payload produced by ``rsa_oaep_encrypt_chunked``."""
    k = private_key.modulus_bytes
    if len(ciphertext) < 8 or ciphertext[:4] != CHUNKED_MAGIC:
        raise ValueError("Decryption error.")
    num_chunks = struct.unpack(">I", ciphertext[4:8])[0]
    if len(ciphertext) != 8 + num_chunks * k:
        raise ValueError("Decryption error.")

    out = bytearray()
    offset = 8
    for _ in range(num_chunks):
        out.extend(rsa_oaep_decrypt(private_key, ciphertext[offset : offset + k], label=label))
        offset += k
    return bytes(out)
