# CampusCall — Cryptographic Security Implementation

This document explains the cryptographic architecture integrated into **CampusCall** (BRAC University task-sharing platform) for university Cryptography course evaluation.

> **Educational Scope & Limitations:** The asymmetric algorithms (`rsa.py`, `rsa_oaep.py`, `ecc.py`, `ecdh.py`, `ecdsa.py`, `ecies.py`), `hmac_sha256.py`, `hkdf.py`, and `pbkdf2.py` are **manual pure-Python educational implementations**. Pure-Python big-integer arithmetic does **not** guarantee constant-time execution against timing/cache side-channel attacks and should not replace audited native libraries in production systems without an independent security review.  
> Per project rules, a vetted symmetric primitive (`cryptography.hazmat.primitives.ciphers.aead.AESGCM`) is used **exclusively** for AES-256-GCM authenticated encryption in `backend/app/security/crypto/aes_encryption.py`. All asymmetric math, padding, key agreement, signing, HMAC, HKDF, and PBKDF2 constructions are implemented in our own code.

---

## 1. Overall Security Architecture

```mermaid
flowchart LR
    React["React Frontend (HttpOnly Cookies + CSRF Header)"] -->|HTTPS / /api| Flask["Flask API"]
    Flask --> Auth["auth.py (Custom ECDSA-P256 Verify + Session Revocation + Role HMAC)"]
    Auth --> RBAC["access_control.py (Role & Ownership Checks)"]
    RBAC --> Storage["secure_storage.py (Hybrid Envelope Encrypt/Decrypt)"]
    Storage --> Integrity["integrity_service.py (Custom HMAC-SHA256)"]
    Storage --> AES["aes_encryption.py (AES-256-GCM)"]
    Storage --> RSA["rsa.py + rsa_oaep.py (RSA-2048 DEK Wrapping)"]
    Storage --> ECC["ecc.py + ecdh.py + ecdsa.py + ecies.py (NIST P-256)"]
    Storage --> KMS["key_manager.py (KEK-Encrypted Private Keys)"]
    KMS --> Env[".env (CRYPTO_KEK_HEX, CRYPTO_HMAC_KEY_HEX, CRYPTO_BLIND_INDEX_KEY_HEX)"]
    Storage --> PG[("PostgreSQL 17")]
```

### Dedicated Keys & Separation of Duties
| Key / Purpose | Storage | Algorithm | Used For |
| --- | --- | --- | --- |
| `CRYPTO_KEK_HEX` | `.env` (outside DB) | 256-bit AES-GCM Key Encryption Key | Encrypting RSA & ECC private keys at rest in `crypto_keys` |
| `CRYPTO_HMAC_KEY_HEX` | `.env` (outside DB) | 256-bit HMAC-SHA256 Key | Canonical integrity MACs on `encrypted_records`, `crypto_keys`, `encrypted_files`, and `user_security.role_hmac` |
| `CRYPTO_BLIND_INDEX_KEY_HEX` | `.env` (outside DB) | 256-bit HMAC-SHA256 Key | Deterministic blind indexes (`email`, `username`, `student_id`) & hashed recovery codes |
| `rsa_encryption` keypair | `crypto_keys` (priv encrypted by KEK) | RSA-OAEP-2048 (SHA-256 + MGF1) | Wrapping 256-bit DEKs for `users`, `student_profiles`, `user_security` TOTP secrets, and uploaded files |
| `ecc_encryption` keypair | `crypto_keys` (priv encrypted by KEK) | ECIES on NIST P-256 (ECDH + HKDF + AES-GCM) | Wrapping 256-bit DEKs for `tasks`, `task_submissions`, `business_partners`, `notifications`, `activity_logs`, `contact_messages` |
| `ecc_signing` keypair | `crypto_keys` (priv encrypted by KEK) | ECDSA on NIST P-256 (RFC 6979 nonce) | Signing & verifying custom access tokens (never reused for encryption!) |

---

## 2. File-by-File Module Layout

```text
backend/app/security/
├── crypto/
│   ├── hmac_sha256.py         # Explicit RFC 2104 HMAC-SHA256, HMAC-SHA1 (TOTP only), constant_time_compare
│   ├── pbkdf2.py              # Explicit RFC 8018 PBKDF2-HMAC-SHA256 (default 600,000 iterations)
│   ├── hkdf.py                # Explicit RFC 5869 HKDF-SHA256 (Extract & Expand)
│   ├── aes_encryption.py      # Vetted AES-256-GCM ONLY (cryptography.hazmat...AESGCM)
│   ├── rsa.py                 # Miller-Rabin, Extended GCD modinv, >=2048-bit keygen, CRT decrypt
│   ├── rsa_oaep.py            # RFC 8017 RSAES-OAEP-SHA256 with MGF1-SHA256
│   ├── ecc.py                 # NIST P-256 params, point validation, add, double, scalar multiply
│   ├── ecdh.py                # ECDH shared secret agreement + custom HKDF-SHA256
│   ├── ecdsa.py               # ECDSA sign/verify + RFC 6979 deterministic k + low-S
│   └── ecies.py               # ECIES-style hybrid envelope (ephemeral ECDH + HKDF + AES-256-GCM)
├── key_management/
│   ├── key_generator.py       # Distinct key generators per purpose
│   ├── key_manager.py         # KEK-wrapped storage, versioning, metadata-only API views
│   ├── key_rotation.py        # Re-encrypts & verifies records before retiring old keys
│   └── cli.py                 # CLI: init | status | rotate <purpose>
├── authentication/
│   ├── password_service.py    # PBKDF2 policy, 256-bit random salt, constant-time verify
│   ├── two_factor.py          # RFC 6238 TOTP, QR SVG (segno), replay guard, lockout, recovery codes
│   ├── token_signing.py       # Custom ECDSA-P256 signed access tokens (no PyJWT!)
│   └── session_manager.py     # HttpOnly cookies, CSRF double-submit, refresh rotation + replay revoke
├── services/
│   ├── audit_service.py       # Sanitized security_audit_logs writer & stats
│   ├── integrity_service.py   # Canonical envelope HMAC-SHA256 & user role_hmac verification
│   ├── secure_storage.py      # Hybrid envelope encrypt/decrypt, blind indexes, encrypted files
│   └── access_control.py      # Role HMAC check, RBAC, resource ownership enforcement
└── routes/
    ├── authentication_routes.py  # /api/auth/*
    └── security_routes.py        # /api/security/*
```

---

## 3. Mathematical Foundations & Workflows

### 3.1 RSA-2048 & RSA-OAEP (`rsa.py`, `rsa_oaep.py`)
1. Generate two distinct 1024-bit odd primes `p, q` using `secrets.randbits`, trial division over small primes, and 40 rounds of **Miller-Rabin** primality testing (error probability $\le 4^{-40}$).
2. Compute modulus $n = p \cdot q$ (2048 bits) and Euler's totient $\phi(n) = (p-1)(q-1)$.
3. Select public exponent $e = 65537$ verifying $\gcd(e, \phi(n)) = 1$.
4. Compute private exponent $d = e^{-1} \bmod \phi(n)$ using the iterative **Extended Euclidean Algorithm**.
5. **Padding (RSAES-OAEP-SHA256):** Encodes $DB = lHash \parallel PS \parallel 0x01 \parallel M$, masks $DB$ with `MGF1(seed)`, masks `seed` with `MGF1(maskedDB)`, producing $EM = 0x00 \parallel maskedSeed \parallel maskedDB$. Decryption reverses masks and checks `y == 0`, `lHash' == lHash` in constant time, and `0x01` separator.
6. Decryption uses Chinese Remainder Theorem (CRT) acceleration when `p, q` are present.

### 3.2 ECC on NIST P-256, ECDH, ECDSA & ECIES (`ecc.py`, `ecdh.py`, `ecdsa.py`, `ecies.py`)
Curve equation over prime field $\mathbb{F}_p$: $y^2 \equiv x^3 + ax + b \pmod{p}$ with standard FIPS 186-4 parameters `(p, a, b, G, n, h=1)`.
- **Point validation (`is_valid_point`):** Rejects infinity, checks coordinates in $[0, p-1]$, verifies curve equation, and confirms $n \cdot P = \mathcal{O}$.
- **Point addition & doubling:** Affine modular slope $\lambda$ formulas with modular inverse `pow(k, -1, p)`.
- **Scalar multiplication (`scalar_multiply`):** Binary double-and-add computing $Q = d \cdot G$.
- **ECDH (`ecdh.py`):** Party A computes $Z = (d_A \cdot Q_B)_x$, Party B computes $Z = (d_B \cdot Q_A)_x$; both pass $Z$ through our custom **HKDF-SHA256** to derive a 256-bit key.
- **ECIES (`ecies.py`):** Generates ephemeral key pair $(r, R = rG)$, derives AES-256 key via ECDH + HKDF-SHA256, encrypts payload with AES-256-GCM (binding `R` as AAD), stores `R (65B) || nonce (12B) || tag (16B) || ciphertext`.
- **ECDSA (`ecdsa.py`):** Uses SHA-256 message digest and **RFC 6979 deterministic nonce generation** built on our custom HMAC-SHA256 (eliminating weak/reused nonce bugs), plus low-S canonicalization.

### 3.3 PBKDF2-HMAC-SHA256 (`pbkdf2.py`, `password_service.py`)
Implements RFC 8018 explicitly using precomputed `ipad`/`opad` SHA-256 contexts (default **600,000 iterations**, unique 256-bit random salt per password, constant-time verification). Never calls `hashlib.pbkdf2_hmac` at runtime.

### 3.4 HMAC-SHA256 & Data Integrity (`hmac_sha256.py`, `integrity_service.py`)
Explicitly computes:
$$\mathrm{HMAC}(K, m) = H\big((K' \oplus \mathrm{opad}) \parallel H((K' \oplus \mathrm{ipad}) \parallel m)\big)$$
Every row in `encrypted_records` stores a canonical HMAC over `entity_type`, `entity_id`, `field_name`, `ciphertext_b64`, `nonce_b64`, `auth_tag_b64`, `algorithm`, `wrap_algorithm`, `key_id`, `key_version`, and `metadata`. Every user's role is also protected by `user_security.role_hmac` to block direct database privilege escalation.

---

## 4. Workflows

### Registration & Encrypted Storage Flow
```mermaid
sequenceDiagram
    participant U as Student (React)
    participant API as Flask /api/auth/register
    participant Crypto as Custom Crypto Core
    participant DB as PostgreSQL
    U->>API: Name, username, email, ID, phone, password
    API->>Crypto: PBKDF2-HMAC-SHA256(password, 32B salt, 600k)
    API->>Crypto: HMAC blind indexes (email, username, student_id)
    API->>DB: Insert placeholder user ('[ENCRYPTED]', 'enc_X@encrypted.local')
    API->>Crypto: Hybrid Encrypt PII (AES-256-GCM + RSA-OAEP-2048 + HMAC-SHA256)
    API->>Crypto: Compute role_hmac(user_id, 'student')
    API->>DB: Store user_security + encrypted_records
    API->>Crypto: Sign ECDSA-P256 access token + hashed refresh token
    API-->>U: Set HttpOnly cookies (cc_access_token, cc_refresh_token) + cc_csrf_token
```

### Two-Factor Login & Session Validation Flow
```mermaid
sequenceDiagram
    participant U as User
    participant API as Flask Auth
    participant DB as PostgreSQL
    U->>API: POST /api/auth/login (email/username + password)
    API->>DB: Lookup via email_blind_index / username_blind_index
    API->>API: Constant-time PBKDF2 verify + role_hmac check
    alt 2FA Enabled
        API->>DB: Create auth_challenges (NO session cookie issued yet!)
        API-->>U: { requires_2fa: true, challenge_id }
        U->>API: POST /api/auth/login/verify-2fa (OTP or recovery code)
        API->>API: Decrypt TOTP secret (RSA-OAEP+AES-GCM), verify OTP & block replay
    end
    API->>DB: Insert user_sessions (hashed refresh token + signing_key_id)
    API-->>U: Set HttpOnly ECDSA-signed access cookie + refresh cookie + CSRF cookie
```

### Data Retrieval (Verify-Before-Decrypt)
1. Authenticate custom ECDSA-P256 token & verify active non-revoked session in `user_sessions`.
2. Enforce CSRF double-submit header on state-changing cookie requests.
3. Verify `user_security.role_hmac` matches `users.role_id`.
4. Verify role permissions and resource ownership (`access_control.py`).
5. Fetch encrypted envelope from `encrypted_records`.
6. **Verify HMAC-SHA256 in constant time FIRST.** On mismatch, abort immediately and log critical `hmac_verification_failed` event.
7. Unwrap DEK using recorded `key_id`/`key_version` (supporting retired historical keys).
8. Decrypt AES-256-GCM with AAD and return authorized plaintext fields only.

---

## 5. Database Tables Added by Migration (`backend/db/security_migration.sql`)
- `crypto_keys` — key ID, algorithm, purpose, version, public key JSON, KEK-encrypted private key + nonce + tag + HMAC, status.
- `key_rotation_history` — tracks every key rotation and count of re-encrypted & verified records.
- `user_security` — blind indexes, PBKDF2 salt/hash/iterations, encrypted TOTP secrets, replay timestep, lockout counters, hashed recovery codes, `role_hmac`.
- `encrypted_records` — field-level AES-256-GCM envelopes (`ciphertext_b64`, `nonce_b64`, `auth_tag_b64`, `wrapped_dek_b64`, `wrap_algorithm`, `key_id`, `key_version`, `hmac_sha256`).
- `user_sessions` — active session tracking, refresh token SHA-256 hash & previous hash (replay detection), CSRF token, signing key version, revocation metadata.
- `auth_challenges` — short-lived pre-2FA challenges preventing session issuance before both factors pass.
- `encrypted_files` — registry of AES-256-GCM + RSA-OAEP encrypted uploaded files on disk.
- `security_audit_logs` — sanitized event audit trail (never logs secrets, passwords, OTPs, tokens, or PII).

---

## 6. Key API Endpoints
- **Auth & 2FA:** `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/login/verify-2fa`, `POST /api/auth/refresh`, `POST /api/auth/logout`, `POST /api/auth/logout-all`, `GET /api/auth/sessions`, `DELETE /api/auth/sessions/<sid>`, `POST /api/auth/2fa/enroll`, `POST /api/auth/2fa/verify-enrollment`, `POST /api/auth/2fa/disable`, `POST /api/auth/2fa/recovery-codes/regenerate`
- **Encrypted Files:** `GET /api/security/files/<file_id>` (public `/api/uploads/tasks/*` and `/api/uploads/submissions/*` return `403`)
- **SuperAdmin Security:** `GET /api/security/overview`, `GET /api/security/keys`, `GET /api/security/keys/rotations`, `POST /api/security/keys/rotate`, `GET /api/security/audit-logs`, `GET /api/security/ciphertext-sample`
- **Live Crypto Demos (SuperAdmin):** `POST /api/security/demo/rsa-oaep`, `POST /api/security/demo/ecc-suite`, `POST /api/security/demo/hmac-tamper`, `POST /api/security/demo/pbkdf2`, `POST /api/security/demo/session-signature`
