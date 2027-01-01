# CampusCall — Cryptography Mentor Demonstration Guide

Use this step-by-step guide to demonstrate every **pure from-scratch asymmetric** cryptographic feature live inside **CampusCall** during your CSE447 evaluation. For a quick folder index, open [`backend/app/security/README.md`](backend/app/security/README.md).

## Security Feature Mapping Table

| Security Requirement | Implementation File(s) | Key Functions | Application Feature | Demonstration |
| --- | --- | --- | --- | --- |
| **RSA-OAEP-2048 (Asymmetric #1)** | `backend/app/security/crypto/rsa.py`, `backend/app/security/crypto/rsa_oaep.py` | `generate_rsa_keypair`, `is_probable_prime`, `mod_inverse`, `rsa_oaep_encrypt_chunked`, `rsa_oaep_decrypt_chunked` | Directly encrypts `users`, `student_profiles`, `user_security` TOTP secrets, uploaded `.enc` files, and private keys at rest via external RSA-2048 KEK | Admin Security Dashboard → **RSA-OAEP-2048 Demo** (`POST /api/security/demo/rsa-oaep`) |
| **ECC ElGamal NIST P-256 (Asymmetric #2)** | `backend/app/security/crypto/ecc.py`, `backend/app/security/crypto/ecc_elgamal.py` | `generate_ecc_keypair`, `scalar_multiply`, `encode_bytes_to_point`, `decode_point_to_bytes`, `ecc_elgamal_encrypt`, `ecc_elgamal_decrypt` | Directly encrypts `tasks`, `task_submissions`, `business_partners`, `notifications`, `activity_logs`, `contact_messages` (zero AES/XOR) | Admin Security Dashboard → **ECC ElGamal + ECDH + ECDSA Demo** (`POST /api/security/demo/ecc-suite`) |
| **ECDH & ECDSA (NIST P-256)** | `backend/app/security/crypto/ecdh.py`, `backend/app/security/crypto/ecdsa.py`, `backend/app/security/crypto/hkdf.py` | `compute_shared_secret`, `derive_shared_key`, `ecdsa_sign`, `ecdsa_verify` | Custom ECDSA-P256 signs session tokens; ECDH demonstrates key agreement | Admin Security Dashboard → **ECC ElGamal + ECDH + ECDSA Demo** & **Session Signature Demo** |
| **PBKDF2-HMAC-SHA256** | `backend/app/security/crypto/pbkdf2.py`, `backend/app/security/authentication/password_service.py` | `pbkdf2_hmac_sha256`, `hash_password_pbkdf2`, `verify_password_pbkdf2` | Registration, login, password changes, reauthentication (600,000 iterations, unique 32B salt) | Admin Security Dashboard → **PBKDF2 Salt Demo** (`POST /api/security/demo/pbkdf2`) |
| **HMAC-SHA256 Integrity** | `backend/app/security/crypto/hmac_sha256.py`, `backend/app/security/services/integrity_service.py` | `hmac_sha256`, `verify_hmac_sha256`, `constant_time_compare`, `compute_envelope_hmac`, `verify_envelope_hmac`, `verify_role_hmac` | Protects every encrypted DB record, key row, file blob, blind index, and user role assignment | Admin Security Dashboard → **HMAC Tamper Test** (`POST /api/security/demo/hmac-tamper`) |
| **2FA (TOTP)** | `backend/app/security/authentication/two_factor.py`, `backend/app/services/auth_service.py` | `generate_totp_secret`, `compute_totp_code`, `verify_totp_code`, `generate_qr_svg_data_uri`, `consume_recovery_code` | Registration enrollment, 2-step login, replay prevention, hashed recovery codes | Security & 2FA page (`/student/security`) + 2-step `/login` |
| **Key Management, Distribution & Rotation** | `backend/app/security/key_management/key_generator.py`, `key_manager.py`, `key_rotation.py`, `cli.py` | `generate_keypair_for_purpose`, `list_public_keys`, `_wrap_private_key`, `rotate_key` | Separate RSA-KEK-protected key pairs, public-key API, versioning, live rotation & round-trip verify | Admin Security Dashboard → **View Public Key Distribution API** & **Rotate** button |
| **RBAC & Ownership** | `backend/app/security/services/access_control.py`, `backend/app/auth.py` | `assert_role_integrity`, `enforce_roles`, `enforce_ownership_or_staff`, `require_roles` | Blocks unauthorized role escalation & cross-student edits/downloads | `pytest tests/test_security_integration.py` + `tests/test_workflow.py` |
| **Session Security** | `backend/app/security/authentication/token_signing.py`, `session_manager.py` | `sign_access_token`, `verify_access_token`, `create_session`, `rotate_refresh_token`, `revoke_session` | Custom ECDSA-signed HttpOnly cookies, CSRF double-submit, refresh rotation, replay revoke | Admin Security Dashboard → **Session Signature Demo** + Active Sessions table |

---

## Step-by-Step Mentor Demonstrations

Log in as **SuperAdmin** (`admin@campuscall.bracu.ac.bd` / `Admin@1234`) and open **Security & Crypto** (`/admin/security`).

### 1. Pure Chunked RSA-OAEP-2048 Encryption & Decryption
- **How to Demo:** Click **RSA-OAEP-2048 Demo** in `/admin/security`.
- **Expected Output:** `algorithm: "Pure Chunked RSA-OAEP-2048 (ZERO symmetric encryption)"`, `padding: "RFC 8017 RSAES-OAEP (SHA-256 + MGF1-SHA256)"`, `match: true`.

### 2. Pure ECC ElGamal (NIST P-256) + ECDH + ECDSA
- **How to Demo:** Click **ECC ElGamal + ECDH + ECDSA Demo** in `/admin/security`.
- **Expected Output:** `ecc_elgamal_match: true`, `ecdh_secrets_match: true`, `hkdf_keys_match: true`, `ecdsa_valid: true`, `ecdsa_tampered_rejected: true`.

### 3. Public Key Distribution & Zero Exposed Private Keys
- **How to Demo:** Click **View Public Key Distribution API** (`GET /api/security/keys/public`) from `/admin/security`.
- **Proof:** Returns active public keys ONLY (`rsa_encryption`, `ecc_encryption`, `ecc_signing`) — zero `d`, `p`, `q`, `encrypted_private_key`, or `priv_hmac`. Private keys in `crypto_keys` show `KEK Protection: RSA-OAEP-2048-KEK`.

### 4. PBKDF2-HMAC-SHA256 Password Hashing
- **How to Demo:** Click **PBKDF2 Salt Demo** in `/admin/security`.
- **Expected Output:** `unique_salts_produce_different_hashes: true`.

### 5. Two-Factor Authentication (TOTP + Replay Guard + Recovery Codes)
- **How to Demo:** Open `/student/security` (or register a new student) → click **Enable 2FA** → scan the SVG QR code with Google Authenticator / Authy → enter the 6-digit OTP → save recovery codes → log out → log back in to show **Step 2 of 2 OTP screen** (no session cookie is issued before OTP passes!).
- **Proof:** Re-submitting the same 6-digit OTP in the same 30s window is blocked as a replay.

### 6. HMAC-SHA256 Database Integrity & Tampering Detection
- **How to Demo:** Click **HMAC Tamper Test** in `/admin/security`.
- **Expected Output:** `original_verified: true`, `tampered_verified: false`, `tamper_detected: true`, and a new **critical `hmac_verification_failed`** entry immediately appears in **Security Audit Logs**.

### 7. Direct PostgreSQL Ciphertext Inspection
- **How to Demo:** Scroll to **Raw PostgreSQL Ciphertext Inspection** in `/admin/security`.
- **Proof:** `users` displays `[ENCRYPTED]` and `enc_<id>@encrypted.local`, while `encrypted_records` shows ONLY `RSA-OAEP-2048` and `ECC-ELGAMAL-P256` ciphertexts with `DIRECT-ASYMMETRIC` markers and HMAC-SHA256 digests — **zero plaintext and zero AES rows**.

### 8. Key Rotation (With Re-Encryption & Round-Trip Verification)
- **How to Demo:** Click **Rotate** on `ecc_encryption` in `/admin/security` (or run `python -m app.security.key_management.cli rotate ecc_encryption` inside `backend/`).
- **Proof:** A new key version becomes `ACTIVE`, all bound records are re-encrypted with fresh randomness and verified before the old key becomes `RETIRED`, and the entry appears in **Key Rotation History**.

### 9. Custom ECDSA Session Signature & Revocation
- **How to Demo:** Click **Session Signature Demo** in `/admin/security`, then inspect Active Sessions in `/student/security` or `/admin/security-settings`.
- **Proof:** `tampered_token_rejected: true`, zero auth tokens in browser `localStorage`, and revoking a session immediately rejects future API requests.

### 10. Verify Zero Symmetric Encryption & Run Full Tests
```powershell
cd backend
.venv\Scripts\python.exe -m pytest tests/test_crypto.py tests/test_security_integration.py tests/test_workflow.py -v
```
All 16 tests verify: RFC 4231 / RFC 5869 test vectors, PBKDF2 / RSA-OAEP / ECDSA reference cross-checks, Jacobian vs affine equivalence, Koblitz embedding, chunked RSA-OAEP & ECC ElGamal, zero `AES-256-GCM` rows in PostgreSQL, public key distribution safety, 2FA replay protection, session refresh rotation & replay revocation, HMAC & `role_hmac` tamper rejection, encrypted `.enc` file uploads (`RSAO` header), ownership RBAC, key rotation, and the full CampusCall task workflow.
