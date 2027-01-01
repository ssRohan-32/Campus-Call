"""Key generator producing separate asymmetric key pairs for distinct purposes.

Never reuses a private key between encryption and digital signing:
- ``rsa_encryption``  -> RSA-2048 (used with RSA-OAEP-SHA256)
- ``ecc_encryption``  -> NIST P-256 (used with pure ECC ElGamal + Koblitz embedding)
- ``ecc_signing``     -> NIST P-256 (used exclusively with ECDSA)
"""
from __future__ import annotations

import secrets
from datetime import datetime, timezone

from ..crypto.ecc import generate_ecc_keypair
from ..crypto.rsa import generate_rsa_keypair

PURPOSE_SPECS = {
    "rsa_encryption": {"algorithm": "RSA-OAEP-2048", "prefix": "rsa-enc"},
    "ecc_encryption": {"algorithm": "ECC-ELGAMAL-P256", "prefix": "ecc-enc"},
    "ecc_signing": {"algorithm": "ECDSA-P256", "prefix": "ecc-sig"},
}


def generate_keypair_for_purpose(purpose: str, version: int, rsa_bits: int = 2048) -> dict:
    if purpose not in PURPOSE_SPECS:
        raise ValueError(f"Unsupported key purpose: {purpose}")

    spec = PURPOSE_SPECS[purpose]
    key_id = f"{spec['prefix']}-v{version}-{secrets.token_hex(4)}"
    now = datetime.now(timezone.utc)

    if purpose == "rsa_encryption":
        pub, priv = generate_rsa_keypair(bits=rsa_bits)
        public_dict = pub.to_dict()
        private_dict = priv.to_dict()
    else:
        pub, priv_d = generate_ecc_keypair()
        public_dict = pub.to_dict()
        private_dict = {"curve": "P-256", "d": hex(priv_d)[2:].zfill(64)}

    return {
        "key_id": key_id,
        "algorithm": spec["algorithm"],
        "purpose": purpose,
        "version": version,
        "public_key": public_dict,
        "private_key": private_dict,
        "created_at": now,
    }
