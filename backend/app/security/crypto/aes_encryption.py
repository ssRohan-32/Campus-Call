"""Symmetric AES-256-GCM authenticated encryption wrapper.

NOTE: Per project cryptography guidelines, this module is the ONLY runtime
component permitted to import from the vetted ``cryptography`` library, and it
uses ONLY ``AESGCM`` for symmetric authenticated encryption. All RSA, ECC,
ECDH, ECDSA, OAEP, ECIES, HKDF, PBKDF2, and HMAC logic is custom-built.
"""
from __future__ import annotations

import secrets
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

AES_KEY_SIZE = 32   # 256 bits
GCM_NONCE_SIZE = 12 # 96 bits (recommended by NIST SP 800-38D)
GCM_TAG_SIZE = 16   # 128 bits authentication tag


def generate_dek() -> bytes:
    """Generate a cryptographically secure random 256-bit Data Encryption Key."""
    return secrets.token_bytes(AES_KEY_SIZE)


def aes_gcm_encrypt(
    key: bytes,
    plaintext: bytes,
    aad: bytes | None = None,
) -> tuple[bytes, bytes, bytes]:
    """Encrypt ``plaintext`` with AES-256-GCM.

    Returns ``(ciphertext, nonce, auth_tag)`` where ``ciphertext`` excludes the
    trailing 16-byte authentication tag so each component can be stored separately
    in PostgreSQL.
    """
    if len(key) != AES_KEY_SIZE:
        raise ValueError("AES-256-GCM requires a 32-byte (256-bit) key.")
    nonce = secrets.token_bytes(GCM_NONCE_SIZE)
    aesgcm = AESGCM(key)
    ct_and_tag = aesgcm.encrypt(nonce, plaintext, aad)
    return ct_and_tag[:-GCM_TAG_SIZE], nonce, ct_and_tag[-GCM_TAG_SIZE:]


def aes_gcm_decrypt(
    key: bytes,
    ciphertext: bytes,
    nonce: bytes,
    auth_tag: bytes,
    aad: bytes | None = None,
) -> bytes:
    """Decrypt and authenticate ``ciphertext`` with AES-256-GCM.

    Raises ``cryptography.exceptions.InvalidTag`` if key, nonce, tag, ciphertext,
    or AAD does not match.
    """
    if len(key) != AES_KEY_SIZE:
        raise ValueError("AES-256-GCM requires a 32-byte (256-bit) key.")
    if len(nonce) != GCM_NONCE_SIZE:
        raise ValueError("AES-GCM nonce must be 12 bytes.")
    if len(auth_tag) != GCM_TAG_SIZE:
        raise ValueError("AES-GCM authentication tag must be 16 bytes.")
    aesgcm = AESGCM(key)
    return aesgcm.decrypt(nonce, ciphertext + auth_tag, aad)
