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

from app.security.crypto.ecc import (  # noqa: E402
    ECPoint,
    G,
    INFINITY,
    MAX_EMBED_BYTES,
    P256_N,
    decode_point_to_bytes,
    encode_bytes_to_point,
    generate_ecc_keypair,
    is_on_curve,
    is_valid_point,
    point_add,
    point_double,
    scalar_multiply,
)
from app.security.crypto.ecc_elgamal import ecc_elgamal_decrypt, ecc_elgamal_encrypt  # noqa: E402
from app.security.crypto.ecdh import compute_shared_secret, derive_shared_key  # noqa: E402
from app.security.crypto.ecdsa import decode_signature, ecdsa_sign, ecdsa_verify, encode_signature  # noqa: E402
from app.security.crypto.hkdf import hkdf_sha256  # noqa: E402
from app.security.crypto.hmac_sha256 import constant_time_compare, hmac_sha256, verify_hmac_sha256  # noqa: E402
from app.security.crypto.pbkdf2 import pbkdf2_hmac_sha256  # noqa: E402
from app.security.crypto.rsa import (  # noqa: E402
    generate_rsa_keypair,
    is_probable_prime,
    mod_inverse,
)
from app.security.crypto.rsa_oaep import (  # noqa: E402
    rsa_oaep_decrypt,
    rsa_oaep_decrypt_chunked,
    rsa_oaep_encrypt,
    rsa_oaep_encrypt_chunked,
)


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


# ---------- RSA + Chunked RSA-OAEP-2048 (including cross-check against cryptography reference) ----------
def test_rsa_oaep_roundtrip_chunked_and_reference():
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding, rsa as ref_rsa

    pub, priv = generate_rsa_keypair(bits=2048)
    assert pub.key_size_bits == 2048
    assert is_probable_prime(priv.p) and is_probable_prime(priv.q)
    assert (pub.e * priv.d) % ((priv.p - 1) * (priv.q - 1)) == 1
    assert mod_inverse(pub.e, (priv.p - 1) * (priv.q - 1)) == priv.d

    sample = secrets.token_bytes(32)
    ct = rsa_oaep_encrypt(pub, sample)
    assert len(ct) == 256
    assert rsa_oaep_decrypt(priv, ct) == sample

    # Randomized OAEP: encrypting the same bytes twice yields different ciphertexts
    assert rsa_oaep_encrypt(pub, sample) != ct

    # Invalid ciphertext must raise ValueError
    tampered = bytes([ct[0] ^ 0xFF]) + ct[1:]
    with pytest.raises(ValueError):
        rsa_oaep_decrypt(priv, tampered)

    # Chunked RSA-OAEP-2048: empty, single-chunk, multi-chunk (>500B), wrong label, tampered byte
    for payload in [b"", b"rafiq.ahmed@g.bracu.ac.bd", b"CampusCall-PII-" * 40]:
        c_ct = rsa_oaep_encrypt_chunked(pub, payload, label=b"users:1:email:v1")
        assert c_ct.startswith(b"RSAO")
        assert rsa_oaep_decrypt_chunked(priv, c_ct, label=b"users:1:email:v1") == payload

    long_ct = rsa_oaep_encrypt_chunked(pub, b"A" * 250, label=b"lbl-a")
    with pytest.raises(ValueError):
        rsa_oaep_decrypt_chunked(priv, long_ct, label=b"lbl-b")
    with pytest.raises(ValueError):
        rsa_oaep_decrypt_chunked(priv, long_ct[:-1] + bytes([long_ct[-1] ^ 1]), label=b"lbl-a")

    # Cross-check interoperability with reference cryptography library OAEP-SHA256
    ref_pub = ref_rsa.RSAPublicNumbers(pub.e, pub.n).public_key()
    ref_ct = ref_pub.encrypt(
        sample,
        padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None),
    )
    assert rsa_oaep_decrypt(priv, ref_ct) == sample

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
    assert ref_pt == sample


# ---------- ECC NIST P-256 + Koblitz + Pure ECC ElGamal + ECDH + ECDSA ----------
def test_ecc_arithmetic_jacobian_and_koblitz():
    assert is_on_curve(G) is True
    assert is_valid_point(G) is True
    assert is_valid_point(INFINITY) is False
    assert is_valid_point(ECPoint(1, 2)) is False
    assert scalar_multiply(P256_N, G) is INFINITY
    assert point_add(G, G) == point_double(G)
    assert point_add(point_double(G), G) == scalar_multiply(3, G)
    assert scalar_multiply(7, G) == point_add(scalar_multiply(3, G), scalar_multiply(4, G))

    # Confirm fast Jacobian scalar_multiply matches textbook affine repeated addition
    acc = INFINITY
    for k in range(1, 21):
        acc = point_add(acc, G)
        assert scalar_multiply(k, G) == acc

    # Koblitz message-to-point embedding round-trips
    for chunk in [b"", b"X", b"BRACU CampusCall 29B payload!"]:
        assert len(chunk) <= MAX_EMBED_BYTES
        pt = encode_bytes_to_point(chunk)
        assert is_valid_point(pt) is True
        assert decode_point_to_bytes(pt) == chunk

    with pytest.raises(ValueError):
        encode_bytes_to_point(b"A" * (MAX_EMBED_BYTES + 1))


def test_ecc_elgamal_ecdh_ecdsa_and_reference():
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec as ref_ec
    from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

    alice_pub, alice_priv = generate_ecc_keypair()
    bob_pub, bob_priv = generate_ecc_keypair()

    # Pure asymmetric ECC ElGamal encryption / decryption (zero AES/XOR)
    for payload in [b"", b"Exact 29-byte chunk test!!!!!", b"CampusCall Task Description - " * 6]:
        ct1 = ecc_elgamal_encrypt(bob_pub, payload)
        ct2 = ecc_elgamal_encrypt(bob_pub, payload)
        assert ct1.startswith(b"ECEL")
        assert ecc_elgamal_decrypt(bob_priv, ct1) == payload
        assert ecc_elgamal_decrypt(bob_priv, ct2) == payload
        if payload:
            assert ct1 != ct2  # Fresh random scalar r per block

    # Tampered / truncated / wrong header / wrong key rejections
    sample_ct = ecc_elgamal_encrypt(bob_pub, b"Pure asymmetric ECC ElGamal")
    with pytest.raises(ValueError):
        ecc_elgamal_decrypt(bob_priv, b"BAD!" + sample_ct[4:])
    with pytest.raises(ValueError):
        ecc_elgamal_decrypt(bob_priv, sample_ct[:-5])
    with pytest.raises(ValueError):
        ecc_elgamal_decrypt(bob_priv, sample_ct[:-1] + bytes([sample_ct[-1] ^ 0x01]))
    with pytest.raises(ValueError):
        ecc_elgamal_decrypt(alice_priv, sample_ct)

    # ECDH shared-secret agreement (key-exchange demonstration)
    assert compute_shared_secret(alice_priv, bob_pub) == compute_shared_secret(bob_priv, alice_pub)
    assert derive_shared_key(alice_priv, bob_pub) == derive_shared_key(bob_priv, alice_pub)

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
