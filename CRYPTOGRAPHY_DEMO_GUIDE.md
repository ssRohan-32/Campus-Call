# CampusCall — Cryptography Mentor Demonstration Guide

Use this step-by-step guide to demonstrate every cryptographic feature live inside **CampusCall** during your Cryptography course evaluation.

## Security Feature Mapping Table

| Security Requirement | Implementation File(s) | Key Functions | Application Feature | Demonstration |
| --- | --- | --- | --- | --- |
| **RSA & RSA-OAEP** | `backend/app/security/crypto/rsa.py`, `backend/app/security/crypto/rsa_oaep.py` | `generate_rsa_keypair`, `is_probable_prime`, `mod_inverse`, `rsa_oaep_encrypt`, `rsa_oaep_decrypt` | Wraps DEKs for user identity, profiles, TOTP secrets, and uploaded files | Admin Security Dashboard → **RSA-OAEP-2048 Demo** (`POST /api/security/demo/rsa-oaep`) |
| **ECC (NIST P-256)** | `backend/app/security/crypto/ecc.py`, `backend/app/security/crypto/ecdh.py`, `backend/app/security/crypto/ecdsa.py`, `backend/app/security/crypto/ecies.py`, `backend/app/security/crypto/hkdf.py` | `generate_ecc_keypair`, `point_add`, `point_double`, `scalar_multiply`, `compute_shared_secret`, `hkdf_sha256`, `ecies_encrypt`, `ecdsa_sign`, `ecdsa_verify` | Wraps DEKs for tasks/submissions/partners (`ECIES`) and signs session tokens (`ECDSA`) | Admin Security Dashboard → **ECC P-256 Suite Demo** (`POST /api/security/demo/ecc-suite`) |
| **AES-256-GCM (Hybrid)** | `backend/app/security/crypto/aes_encryption.py`, `backend/app/security/services/secure_storage.py` | `generate_dek`, `aes_gcm_encrypt`, `aes_gcm_decrypt`, `encrypt_envelope`, `decrypt_envelope`, `save_encrypted_upload` | Automatic encryption/decryption of DB fields and uploaded attachments | Admin Security Dashboard → **Raw PostgreSQL Ciphertext Inspection** |
| **PBKDF2-HMAC-SHA256** | `backend/app/security/crypto/pbkdf2.py`, `backend/app/security/authentication/password_service.py` | `pbkdf2_hmac_sha256`, `hash_password_pbkdf2`, `verify_password_pbkdf2` | Registration, login, password changes, reauthentication (600,000 iterations) | Admin Security Dashboard → **PBKDF2 Salt Demo** (`POST /api/security/demo/pbkdf2`) |
| **HMAC-SHA256 Integrity** | `backend/app/security/crypto/hmac_sha256.py`, `backend/app/security/services/integrity_service.py` | `hmac_sha256`, `verify_hmac_sha256`, `constant_time_compare`, `compute_envelope_hmac`, `verify_envelope_hmac`, `verify_role_hmac` | Protects every encrypted DB record, key row, file blob, and user role assignment | Admin Security Dashboard → **HMAC Tamper Test** (`POST /api/security/demo/hmac-tamper`) |
| **2FA (TOTP)** | `backend/app/security/authentication/two_factor.py`, `backend/app/services/auth_service.py` | `generate_totp_secret`, `compute_totp_code`, `verify_totp_code`, `generate_qr_svg_data_uri`, `consume_recovery_code` | Registration enrollment, 2-step login, replay prevention, recovery codes | Security & 2FA page (`/student/security`) + 2-step `/login` |
| **Key Management & Rotation** | `backend/app/security/key_management/key_generator.py`, `key_manager.py`, `key_rotation.py`, `cli.py` | `generate_keypair_for_purpose`, `ensure_initial_keys`, `rotate_key`, `list_key_metadata` | Separate KEK-protected key pairs, versioning, live rotation & re-encryption | Admin Security Dashboard → **Rotate** button or `python -m app.security.key_management.cli status` |
| **RBAC & Ownership** | `backend/app/security/services/access_control.py`, `backend/app/auth.py` | `assert_role_integrity`, `enforce_roles`, `enforce_ownership_or_staff`, `require_roles` | Blocks unauthorized role escalation & cross-student resource edits | `pytest tests/test_security_integration.py` + `tests/test_workflow.py` |
| **Session Security** | `backend/app/security/authentication/token_signing.py`, `session_manager.py` | `sign_access_token`, `verify_access_token`, `create_session`, `rotate_refresh_token`, `revoke_session` | Custom ECDSA-signed HttpOnly cookies, CSRF double-submit, refresh rotation, replay revoke | Admin Security Dashboard → **Session Signature Demo** + Active Sessions table |

---

## Step-by-Step Mentor Demonstrations

Log in as **SuperAdmin** (`admin@campuscall.bracu.ac.bd` / `Admin@1234`) and open **Security & Crypto** (`/admin/security`).

### 1. RSA-2048 & RSA-OAEP DEK Wrapping
- **What & Why:** Encrypts random 256-bit Data Encryption Keys using our from-scratch 2048-bit RSA with Miller-Rabin primes and OAEP-SHA256 padding.
- **How to Demo:** Click **RSA-OAEP-2048 Demo** in `/admin/security`.
- **Expected Output:** `algorithm: "RSA-OAEP-2048"`, `padding: "RSAES-OAEP (SHA-256 + MGF1-SHA256)"`, `ciphertext_bytes: 256`, `dek_roundtrip_match: true`, `match: true`.

### 2 & 3 & 4. ECC Key Generation, ECDH Shared Secret, ECIES & ECDSA
- **What & Why:** NIST P-256 curve arithmetic implemented manually in `ecc.py`, used for ECDH + HKDF-SHA256 key agreement, ECIES hybrid encryption, and RFC 6979 ECDSA signatures.
- **How to Demo:** Click **ECC P-256 Suite Demo** in `/admin/security`.
- **Expected Output:** `ecdh_secrets_match: true`, `hkdf_keys_match: true`, `ecies_recovered_message` matches input, `ecdsa_valid: true`, `ecdsa_tampered_rejected: true`.

### 5. PBKDF2-HMAC-SHA256 Password Hashing
- **What & Why:** Derives password hashes via our explicit RFC 2104 HMAC-SHA256 loop (600,000 iterations in live auth, unique 256-bit random salt per user).
- **How to Demo:** Click **PBKDF2 Salt Demo** in `/admin/security`.
- **Expected Output:** Two distinct salts produce completely different hashes (`unique_salts_produce_different_hashes: true`).

### 6. Two-Factor Authentication (TOTP + Replay Guard + Recovery Codes)
- **How to Demo:** Open `/student/security` (or register a new student) → click **Enable 2FA** → scan the SVG QR code with Google Authenticator / Authy → enter the 6-digit OTP → save recovery codes → log out → log back in to show **Step 2 of 2 OTP screen** (no session cookie exists before OTP succeeds!).
- **Proof:** Re-submitting the same 6-digit OTP within the same 30s window is blocked as a replay.

### 7. HMAC-SHA256 Database Integrity & Tampering Detection
- **How to Demo:** Click **HMAC Tamper Test** in `/admin/security`.
- **Expected Output:** `original_verified: true`, `tampered_verified: false`, `tamper_detected: true`, and a new **critical `hmac_verification_failed`** entry immediately appears in the **Security Audit Logs** table below!

### 8. Direct PostgreSQL Ciphertext Inspection
- **How to Demo:** Scroll to **Raw PostgreSQL Ciphertext Inspection** in `/admin/security` (or run `psql` directly against `users` and `encrypted_records`).
- **Proof:** `users` displays `[ENCRYPTED]` and `enc_<id>@encrypted.local` (never real names, usernames, emails, or phones), while `encrypted_records` stores Base64 ciphertext, nonce, GCM auth tag, wrapped DEK, key version, and HMAC-SHA256.

### 9. Key Management & Live Key Rotation
- **How to Demo:** View **Cryptographic Keys (Metadata Only)** — note **no private keys are ever returned**. Click **Rotate** on `ecc_encryption` (or run `python -m app.security.key_management.cli rotate ecc_encryption` inside `backend/`).
- **Proof:** A new `v2` key becomes `ACTIVE`, all bound records are re-encrypted and verified before `v1` becomes `RETIRED`, and the entry appears in **Key Rotation History**.

### 10. Custom ECDSA Session Signature & Revocation
- **How to Demo:** Click **Session Signature Demo** in `/admin/security`. Also open `/admin/security-settings` (or `/student/security`) to view and **Revoke** active sessions stored in PostgreSQL.
- **Proof:** Shows `alg: "ES256-CUSTOM"` token verified with the `ecc_signing` public key, and `tampered_token_rejected: true`. DevTools → Application → `localStorage` confirms **zero auth tokens stored in localStorage**.

### 11. RBAC, Role Integrity & Ownership Protection
- **How to Demo:** Run the automated test suite from `backend/`:
  ```powershell
  .venv\Scripts\python.exe -m pytest tests/test_crypto.py tests/test_security_integration.py tests/test_workflow.py -v
  ```
- **Proof:** Verifies RFC 4231 / RFC 5869 test vectors, reference cross-checks for PBKDF2/RSA-OAEP/ECDSA, student/moderator 403 rejections, cross-student edit/file-download blocking, direct DB role escalation blocking via `role_hmac`, and encrypted-on-disk attachment verification.
