"""From-scratch ECIES-style hybrid encryption on NIST P-256.

Construction:
1. Sender generates ephemeral NIST P-256 key pair (r, R = r*G).
2. Computes ECDH shared secret Z = (r * Q_recipient).x.
3. Derives 32-byte AES key via custom HKDF-SHA256(Z, salt=R_bytes, info=label).
4. Encrypts plaintext using AES-256-GCM.
5. Serializes envelope: R (65B uncompressed) || nonce (12B) || tag (16B) || ciphertext.
"""
from __future__ import annotations

from .aes_encryption import GCM_NONCE_SIZE, GCM_TAG_SIZE, aes_gcm_decrypt, aes_gcm_encrypt
from .ecc import ECPoint, generate_ecc_keypair
from .ecdh import derive_shared_key


def ecies_encrypt(
    recipient_public_key: ECPoint,
    plaintext: bytes,
    info: bytes = b"CampusCall-ECIES-P256-v1",
) -> bytes:
    """Encrypt ``plaintext`` for ``recipient_public_key`` using ECIES (ECDH + HKDF-SHA256 + AES-256-GCM)."""
    eph_pub, eph_priv = generate_ecc_keypair()
    eph_bytes = eph_pub.to_uncompressed_bytes()
    sym_key = derive_shared_key(
        private_scalar=eph_priv,
        peer_public_key=recipient_public_key,
        length=32,
        salt=eph_bytes,
        info=info,
    )
    ciphertext, nonce, tag = aes_gcm_encrypt(sym_key, plaintext, aad=eph_bytes)
    return eph_bytes + nonce + tag + ciphertext


def ecies_decrypt(
    recipient_private_scalar: int,
    envelope: bytes,
    info: bytes = b"CampusCall-ECIES-P256-v1",
) -> bytes:
    """Decrypt ECIES envelope produced by ``ecies_encrypt``."""
    header_len = 65 + GCM_NONCE_SIZE + GCM_TAG_SIZE
    if len(envelope) < header_len:
        raise ValueError("Invalid ECIES envelope length.")

    eph_bytes = envelope[:65]
    nonce = envelope[65 : 65 + GCM_NONCE_SIZE]
    tag = envelope[65 + GCM_NONCE_SIZE : header_len]
    ciphertext = envelope[header_len:]

    eph_pub = ECPoint.from_uncompressed_bytes(eph_bytes)
    sym_key = derive_shared_key(
        private_scalar=recipient_private_scalar,
        peer_public_key=eph_pub,
        length=32,
        salt=eph_bytes,
        info=info,
    )
    return aes_gcm_decrypt(sym_key, ciphertext, nonce, tag, aad=eph_bytes)
