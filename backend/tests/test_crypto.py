"""Unit tests & independent reference cross-checks for custom cryptographic primitives.

NOTE: ``hashlib.pbkdf2_hmac``, stdlib ``hmac``, and ``cryptography.hazmat.primitives.asymmetric``
are imported ONLY inside this test module to independently verify our custom implementations
against standard cryptographic test vectors. They are NEVER used by application runtime code.
"""
from __future__ import annotations

import hashlib
import hmac as stdlib_hmac
import secrets
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.security.crypto.aes_encryption import aes_gcm_decrypt, aes_gcm_encrypt, generate_dek  # noqa: E402
from app.security.crypto.ecc import (  # noqa: E402
    ECPoint,
    G,
    INFINITY,
    P256_N,
    generate_ecc_keypair,
    is_on_curve,
    is_valid_point,
    point_add,
    point_double,
    scalar_multiply,
)
from app.security.crypto.ecdh import compute_shared_secret, derive_shared_key  # noqa: E402
from app.security.crypto.ecdsa import decode_signature, ecdsa_sign, ecdsa_verify, encode_signature  # noqa: E402
from app.security.crypto.ecies import ecies_decrypt, ecies_encrypt  # noqa: E402
from app.security.crypto.hkdf import hkdf_sha256  # noqa: E402
from app.security.crypto.hmac_sha256 import constant_time_compare, hmac_sha256, verify_hmac_sha256  # noqa: E402
from app.security.crypto.pbkdf2 import pbkdf2_hmac_sha256  # noqa: E402
from app.security.crypto.rsa import (  # noqa: E402
    generate_rsa_keypair,
    is_probable_prime,
    mod_inverse,
)
from app.security.crypto.rsa_oaep import rsa_oaep_decrypt, rsa_oaep_encrypt  # noqa: E402


# ---------- HMAC-SHA256 (RFC 4231 Test Case 2 & cross-check) ----------
def test_hmac_sha256_rfc4231_vector():
    key = b"Jefe"
    data = b"what do ya want for nothing?"
    expected = "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843"
    assert hmac_sha256(key, data).hex() == expected
    assert verify_hmac_sha256(key, data, expected) is True
    assert verify_hmac_sha256(key, b"what do ya want for nothing!", expected) is False


def test_hmac_sha256_long_key_and_constant_time():
    key = secrets.token_bytes(131)  # > 64-byte block size
    msg = b"CampusCall integrity envelope payload"
    assert hmac_sha256(key, msg) == stdlib_hmac.new(key, msg, hashlib.sha256).digest()
    assert constant_time_compare(b"abc", b"abc") is True
    assert constant_time_compare(b"abc", b"abd") is False
    assert constant_time_compare(b"abc", b"ab") is False


# ---------- HKDF-SHA256 (RFC 5869 Test Case 1) ----------
def test_hkdf_sha256_rfc5869_vector():
    ikm = bytes.fromhex("0b" * 22)
    salt = bytes.fromhex("000102030405060708090a0b0c")
    info = bytes.fromhex("f0f1f2f3f4f5f6f7f8f9")
    expected_okm = (
        "3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf34007208d5b887185865"
    )
    assert hkdf_sha256(ikm, length=42, salt=salt, info=info).hex() == expected_okm


# ---------- PBKDF2-HMAC-SHA256 (cross-checked against hashlib.pbkdf2_hmac) ----------
def test_pbkdf2_matches_reference():
    pw = "CampusCall@2026!"
    salt = b"unique-salt-for-test-vector"
    custom = pbkdf2_hmac_sha256(pw, salt, iterations=4096, dklen=32)
    ref = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt, 4096, dklen=32)
    assert custom == ref

    # Unique salts produce distinct hashes
    h1 = pbkdf2_hmac_sha256(pw, secrets.token_bytes(16), iterations=1000)
    h2 = pbkdf2_hmac_sha256(pw, secrets.token_bytes(16), iterations=1000)
    assert h1 != h2


# ---------- AES-256-GCM ----------
def test_aes_gcm_roundtrip_and_tamper():
    key = generate_dek()
    pt = b"Sensitive BRACU student record"
    aad = b"users:1:email:v1"
    ct, nonce, tag = aes_gcm_encrypt(key, pt, aad=aad)
    assert aes_gcm_decrypt(key, ct, nonce, tag, aad=aad) == pt
    with pytest.raises(Exception):
        aes_gcm_decrypt(key, ct, nonce, tag, aad=b"wrong-aad")
    with pytest.raises(Exception):
        bad_ct = bytes([ct[0] ^ 1]) + ct[1:]
        aes_gcm_decrypt(key, bad_ct, nonce, tag, aad=aad)


# ---------- RSA + RSA-OAEP (including cross-check against cryptography reference) ----------
def test_rsa_oaep_roundtrip_and_reference():
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding, rsa as ref_rsa

    pub, priv = generate_rsa_keypair(bits=2048)
    assert pub.key_size_bits == 2048
    assert is_probable_prime(priv.p) and is_probable_prime(priv.q)
    assert (pub.e * priv.d) % ((priv.p - 1) * (priv.q - 1)) == 1
    assert mod_inverse(pub.e, (priv.p - 1) * (priv.q - 1)) == priv.d

    dek = generate_dek()
    ct = rsa_oaep_encrypt(pub, dek)
    assert len(ct) == 256
    assert rsa_oaep_decrypt(priv, ct) == dek

    # Invalid ciphertext must raise ValueError
    tampered = bytes([ct[0] ^ 0xFF]) + ct[1:]
    with pytest.raises(ValueError):
        rsa_oaep_decrypt(priv, tampered)

    # Cross-check interoperability with reference cryptography library OAEP-SHA256
    ref_pub = ref_rsa.RSAPublicNumbers(pub.e, pub.n).public_key()
    ref_ct = ref_pub.encrypt(
        dek,
        padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None),
    )
    assert rsa_oaep_decrypt(priv, ref_ct) == dek

    # And reverse direction: our ciphertext decrypted by reference private key
    ref_priv_nums = ref_rsa.RSAPrivateNumbers(
        p=priv.p,
        q=priv.q,
        d=priv.d,
        dmp1=priv.d % (priv.p - 1),
        dmq1=priv.d % (priv.q - 1),
        iqmp=mod_inverse(priv.q, priv.p),
        public_numbers=ref_rsa.RSAPublicNumbers(pub.e, pub.n),
    )
    ref_priv = ref_priv_nums.private_key()
    ref_pt = ref_priv.decrypt(
        ct,
        padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None),
    )
    assert ref_pt == dek


# ---------- ECC NIST P-256 + ECDH + ECDSA + ECIES (including reference cross-check) ----------
def test_ecc_arithmetic_and_validation():
    assert is_on_curve(G) is True
    assert is_valid_point(G) is True
    assert is_valid_point(INFINITY) is False
    assert is_valid_point(ECPoint(1, 2)) is False
    assert scalar_multiply(P256_N, G) is INFINITY
    assert point_add(G, G) == point_double(G)
    assert point_add(point_double(G), G) == scalar_multiply(3, G)
    assert scalar_multiply(7, G) == point_add(scalar_multiply(3, G), scalar_multiply(4, G))


def test_ecdh_ecdsa_ecies_and_reference():
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec as ref_ec
    from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

    alice_pub, alice_priv = generate_ecc_keypair()
    bob_pub, bob_priv = generate_ecc_keypair()

    # ECDH agreement
    assert compute_shared_secret(alice_priv, bob_pub) == compute_shared_secret(bob_priv, alice_pub)
    assert derive_shared_key(alice_priv, bob_pub) == derive_shared_key(bob_priv, alice_pub)

    # ECIES encryption / decryption + tamper rejection
    secret_dek = generate_dek()
    env = ecies_encrypt(bob_pub, secret_dek)
    assert ecies_decrypt(bob_priv, env) == secret_dek
    with pytest.raises(Exception):
        bad_env = env[:-1] + bytes([env[-1] ^ 0x01])
        ecies_decrypt(bob_priv, bad_env)

    # ECDSA signing + verification + tamper rejection + encode/decode
    msg = b"CampusCall ECDSA signed payload"
    r, s = ecdsa_sign(alice_priv, msg)
    assert ecdsa_verify(alice_pub, msg, (r, s)) is True
    assert ecdsa_verify(alice_pub, msg + b"tampered", (r, s)) is False
    assert decode_signature(encode_signature((r, s))) == (r, s)

    # Cross-check our ECDSA signature against reference OpenSSL verifier!
    ref_pub = ref_ec.EllipticCurvePublicNumbers(
        alice_pub.x, alice_pub.y, ref_ec.SECP256R1()
    ).public_key()
    der_sig = encode_dss_signature(r, s)
    ref_pub.verify(der_sig, msg, ref_ec.ECDSA(hashes.SHA256()))
