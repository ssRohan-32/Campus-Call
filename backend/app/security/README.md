# CampusCall Cryptographic Security Module (`backend/app/security/`)

Organized strictly for the **CSE447 Lab Project** requirements:
- **Exclusively asymmetric encryption** — ZERO symmetric encryption (`AES`, `DES`, `Fernet`, `ChaCha20`, or `cryptography` runtime imports).
- **Two distinct from-scratch asymmetric encryption algorithms**:
  1. **Chunked RSA-OAEP-2048** (Miller-Rabin primes, modular inverse, SHA-256 OAEP/MGF1) — encrypts `users` (incl. `avatar_url`), `student_profiles` (`student_id_number`, `department`, `program`, `semester`, `bio`, `skills`), `user_security` (TOTP secrets), `encrypted_files`, and private keys at rest via a separate external RSA-2048 KEK in `.env`.
  2. **Chunked ECC ElGamal on NIST P-256** (Koblitz embedding + Jacobian scalar multiplication, $C_1 = rG,\ C_2 = M + rQ,\ M = C_2 - dC_1$) — encrypts `tasks` (incl. `attachment_name`), `task_submissions` (incl. `evidence_name`), `moderation_actions` (`reason`), `task_reports` (`description`, `resolution_notes`), `business_partners`, `notifications`, `activity_logs`, and `contact_messages`.
- **All cryptographic primitives written from scratch** without framework encryption helpers.

## Folder Map for Faculty Walkthrough

```text
backend/app/security/
├── crypto/                      # Pure mathematical & RFC primitives (no Flask / DB coupling)
│   ├── rsa.py                   # RSA-2048 keygen (Miller-Rabin, extended GCD, modular inverse)
│   ├── rsa_oaep.py              # RFC 8017 RSAES-OAEP-SHA256 + MGF1 + chunked encrypt/decrypt
│   ├── ecc.py                   # NIST P-256 curve, affine + Jacobian point ops, Koblitz embedding
│   ├── ecc_elgamal.py           # Pure asymmetric ECC ElGamal chunked encryption (C1=rG, C2=M+rQ)
│   ├── ecdh.py                  # Elliptic Curve Diffie-Hellman shared-secret agreement (demo)
│   ├── ecdsa.py                 # ECDSA-P256 signing & verification (session tokens + demo)
│   ├── hkdf.py                  # RFC 5869 HKDF-SHA256 (used only by ECDH demo)
│   ├── hmac_sha256.py           # Explicit RFC 2104 HMAC-SHA256, HMAC-SHA1 (TOTP), constant-time cmp
│   └── pbkdf2.py                # Explicit RFC 2898 PBKDF2-HMAC-SHA256 (600,000 iterations)
├── key_management/              # Key generation, external RSA-KEK storage, distribution & rotation
│   ├── key_generator.py         # Separate keypairs: rsa_encryption, ecc_encryption, ecc_signing
│   ├── key_manager.py           # RSA-OAEP-2048 KEK wrap/unwrap, HMAC check, list_public_keys()
│   ├── key_rotation.py          # Atomic re-encryption & round-trip verification before retiring old keys
│   └── cli.py                   # CLI commands: init, status, rotate
├── authentication/              # Password hashing, 2FA, ECDSA token signing & session lifecycle
│   ├── password_service.py      # Unique 32-byte random salt + PBKDF2-HMAC-SHA256 (600k iterations)
│   ├── two_factor.py            # RFC 6238 TOTP, QR SVG, replay guard, lockout, hashed recovery codes
│   ├── token_signing.py         # Custom ECDSA-P256 signed access tokens (no PyJWT)
│   └── session_manager.py       # HttpOnly cookies, CSRF, refresh rotation, replay detection, revoke
├── services/                    # Database encryption, HMAC integrity, RBAC & security audit logging
│   ├── secure_storage.py        # Automatic encrypt/decrypt per domain + blind indexes + encrypted files
│   ├── integrity_service.py     # Canonical HMAC-SHA256 over envelopes + user role_hmac protection
│   ├── access_control.py        # Ownership & staff authorization helpers
│   └── audit_service.py         # Sanitized security event logging & dashboard statistics
└── routes/                      # Flask HTTP endpoints
    ├── authentication_routes.py # /api/auth/* (register, login, 2FA, sessions, logout)
    └── security_routes.py       # /api/security/* (public keys, files, admin overview, live demos)
```

## Rubric Requirement → Exact File Mapping

| CSE447 Rubric Requirement | Primary Files | Key Functions |
|---|---|---|
| Login & Registration | `routes/authentication_routes.py`, `app/services/auth_service.py` | `register_student`, `login_step_one`, `verify_login_2fa` |
| Encrypt user info on registration & decrypt on read | `services/secure_storage.py`, `crypto/rsa_oaep.py` | `store_encrypted_fields`, `load_encrypted_fields`, `rsa_oaep_encrypt_chunked` |
| Hashed & salted passwords | `crypto/pbkdf2.py`, `authentication/password_service.py` | `pbkdf2_hmac_sha256`, `hash_password_pbkdf2`, `verify_password_pbkdf2` |
| Two-step authentication (2FA) | `authentication/two_factor.py`, `routes/authentication_routes.py` | `generate_totp_secret`, `verify_totp_code`, `encrypt_totp_secret` |
| Key Management (gen, distribution, storage, rotation) | `key_management/key_generator.py`, `key_manager.py`, `key_rotation.py`, `routes/security_routes.py` | `generate_keypair_for_purpose`, `list_public_keys`, `_wrap_private_key`, `rotate_key` |
| Posts/tasks & profiles auto-encrypted & decrypted | `services/secure_storage.py`, `app/services/task_service.py`, `app/services/auth_service.py` | `ENTITY_KEY_PURPOSE`, `encrypt_envelope`, `decrypt_envelope` |
| Critical data encrypted in PostgreSQL | `crypto/rsa_oaep.py`, `crypto/ecc_elgamal.py`, `key_management/key_manager.py` | All PII, tasks, submissions, partners, notifications, logs, TOTP, files & private keys |
| MAC (HMAC-SHA256) integrity & tamper detection | `crypto/hmac_sha256.py`, `services/integrity_service.py` | `hmac_sha256`, `verify_envelope_hmac`, `verify_role_hmac` |
| Exclusively asymmetric encryption (no symmetric) | `crypto/rsa.py`, `rsa_oaep.py`, `ecc.py`, `ecc_elgamal.py` | Zero `AES` / `cryptography` runtime imports |
| At least 2 distinct asymmetric algorithms | `rsa_oaep.py` (`RSA-OAEP-2048`) + `ecc_elgamal.py` (`ECC-ELGAMAL-P256`) | Separated by entity domain in `ENTITY_KEY_PURPOSE` |
| Role-Based Access Control (RBAC) | `app/auth.py`, `services/access_control.py`, `services/integrity_service.py` | `require_roles`, `enforce_ownership_or_staff`, `verify_role_hmac` |
| Secure session management | `authentication/token_signing.py`, `authentication/session_manager.py`, `crypto/ecdsa.py` | `sign_access_token`, `verify_access_token`, `rotate_session_tokens`, `revoke_session` |

> **Note on educational primitives:** Pure-Python RSA/ECC arithmetic is not constant-time and is intended strictly for academic demonstration in CSE447. SHA-256 (`hashlib.sha256`) and SHA-1 (`hashlib.sha1`, strictly for RFC 6238 authenticator-app compatibility) are standard cryptographic hash functions — **not** encryption algorithms.
