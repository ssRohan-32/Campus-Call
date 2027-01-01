# CampusCall — Cryptographic Security Implementation

This document explains the **pure from-scratch asymmetric** cryptographic architecture integrated into **CampusCall** (BRAC University task-sharing platform) for the **CSE447 Lab Project** evaluation.

> **Strict Compliance With CSE447 Rubric:**
> - **ZERO symmetric encryption** is used anywhere in the runtime application (`AES`, `DES`, `Fernet`, `ChaCha20`, and the `cryptography` package are completely absent from `backend/app/` and `backend/requirements.txt`).
> - **Two distinct asymmetric encryption algorithms** are implemented **from scratch** and assigned to separate domains:
>   1. **Chunked RSA-OAEP-2048** (`backend/app/security/crypto/rsa.py`, `rsa_oaep.py`)
>   2. **Chunked ECC ElGamal on NIST P-256** (`backend/app/security/crypto/ecc.py`, `ecc_elgamal.py`)
> - **Educational Scope:** Pure-Python big-integer and elliptic-curve arithmetic is **not** constant-time and is intended strictly for academic demonstration in CSE447. SHA-256 (`hashlib.sha256`) and SHA-1 (`hashlib.sha1`, strictly for RFC 6238 authenticator-app compatibility) are standard cryptographic hash functions — **not** encryption algorithms.

---

## 1. Overall Security Architecture

```mermaid
flowchart LR
    React["React Frontend (HttpOnly Cookies + CSRF Header)"] -->|HTTP / /api| Flask["Flask API"]
    Flask --> Auth["auth.py (Custom ECDSA-P256 Verify + Session Revocation + Role HMAC)"]
    Auth --> RBAC["access_control.py (Role & Ownership Checks)"]
    RBAC --> Storage["secure_storage.py (Pure Asymmetric Encrypt/Decrypt)"]
    Storage --> Integrity["integrity_service.py (Custom HMAC-SHA256)"]
    Storage --> RSA["rsa.py + rsa_oaep.py (Chunked RSA-OAEP-2048: Users, Profiles, TOTP, Files)"]
    Storage --> ECCE["ecc.py + ecc_elgamal.py (Chunked ECC ElGamal P-256: Tasks, Submissions, Logs)"]
    Storage --> KMS["key_manager.py (RSA-OAEP-2048 KEK Protection + Public Key Distribution)"]
    KMS --> Env[".env (CRYPTO_KEK_RSA_PUB_B64, CRYPTO_KEK_RSA_PRIV_B64, HMAC Keys)"]
    Storage --> PG[("PostgreSQL 17")]
```

### Dedicated Keys & Separation of Duties
| Key / Purpose | Storage | Algorithm | Used For |
| --- | --- | --- | --- |
| `CRYPTO_KEK_RSA_PUB_B64` / `PRIV_B64` | `.env` (outside DB) | Separate external RSA-2048 KEK | Encrypting RSA & ECC private keys at rest in `crypto_keys` (`RSA-OAEP-2048-KEK`) |
| `CRYPTO_HMAC_KEY_HEX` | `.env` (outside DB) | 256-bit HMAC-SHA256 Key | Canonical integrity MACs on `encrypted_records`, `crypto_keys`, `encrypted_files`, and `user_security.role_hmac` |
| `CRYPTO_BLIND_INDEX_KEY_HEX` | `.env` (outside DB) | 256-bit HMAC-SHA256 Key | Deterministic blind indexes (`email`, `username`, `student_id`) & hashed recovery codes |
| `rsa_encryption` keypair | `crypto_keys` (priv RSA-KEK encrypted) | Chunked **RSA-OAEP-2048** | Directly encrypting `users` (incl. `avatar_url`), `student_profiles` (`student_id_number`, `department`, `program`, `semester`, `bio`, `skills`), `user_security` TOTP secrets, and uploaded `.enc` files |
| `ecc_encryption` keypair | `crypto_keys` (priv RSA-KEK encrypted) | Chunked **ECC ElGamal (NIST P-256)** | Directly encrypting `tasks` (incl. `attachment_name`), `task_submissions` (incl. `evidence_name`), `moderation_actions` (`reason`), `task_reports` (`description`, `resolution_notes`), `business_partners`, `notifications`, `activity_logs`, `contact_messages` |
| `ecc_signing` keypair | `crypto_keys` (priv RSA-KEK encrypted) | **ECDSA on NIST P-256** (RFC 6979) | Signing & verifying custom access tokens (never reused for encryption!) |

---

## 2. File-by-File Module Layout

```text
backend/app/security/
├── README.md                    # Concise faculty walkthrough index
├── crypto/                      # Pure mathematical & RFC primitives (no Flask / DB coupling)
│   ├── rsa.py                   # Miller-Rabin primes, Extended GCD modinv, >=2048-bit keygen, CRT decrypt
│   ├── rsa_oaep.py              # RFC 8017 RSAES-OAEP-SHA256 + MGF1 + chunked encrypt/decrypt (b"RSAO")
│   ├── ecc.py                   # NIST P-256 params, affine + Jacobian scalar mult, Koblitz embedding
│   ├── ecc_elgamal.py           # Pure asymmetric ECC ElGamal chunked encrypt/decrypt (b"ECEL")
│   ├── ecdh.py                  # ECDH shared-secret key-agreement demonstration
│   ├── ecdsa.py                 # ECDSA sign/verify + RFC 6979 deterministic k + low-S
│   ├── hkdf.py                  # RFC 5869 HKDF-SHA256 (used only by ECDH demo)
│   ├── hmac_sha256.py           # Explicit RFC 2104 HMAC-SHA256, HMAC-SHA1 (TOTP only), constant-time cmp
│   └── pbkdf2.py                # Explicit RFC 8018 PBKDF2-HMAC-SHA256 (default 600,000 iterations)
├── key_management/
│   ├── key_generator.py         # Separate key generators per purpose
│   ├── key_manager.py           # External RSA-2048 KEK wrap/unwrap, versioning, list_public_keys()
│   ├── key_rotation.py          # Re-encrypts & round-trip verifies records before retiring old keys
│   └── cli.py                   # CLI: init | status | rotate <purpose>
├── authentication/
│   ├── password_service.py      # PBKDF2 policy, 256-bit random salt, constant-time verify
│   ├── two_factor.py            # RFC 6238 TOTP, QR SVG (segno), replay guard, lockout, recovery codes
│   ├── token_signing.py         # Custom ECDSA-P256 signed access tokens (no PyJWT!)
│   └── session_manager.py       # HttpOnly cookies, CSRF double-submit, refresh rotation + replay revoke
├── services/
│   ├── audit_service.py         # Sanitized security_audit_logs writer & stats
│   ├── integrity_service.py     # Canonical envelope HMAC-SHA256 & user role_hmac verification
│   ├── secure_storage.py        # Pure asymmetric encrypt/decrypt, blind indexes, encrypted files
│   └── access_control.py        # Role HMAC check, RBAC, resource ownership enforcement
└── routes/
    ├── authentication_routes.py # /api/auth/*
    └── security_routes.py       # /api/security/*
```

---

## 3. Mathematical Foundations

### 3.1 Chunked RSA-OAEP-2048 (`rsa.py`, `rsa_oaep.py`)
1. Generate two distinct 1024-bit odd primes $p, q$ using `secrets.randbits`, small-prime trial division, and 40 rounds of **Miller-Rabin** primality testing (error probability $\le 4^{-40}$).
2. Compute modulus $n = p \cdot q$ (2048 bits) and Euler's totient $\phi(n) = (p-1)(q-1)$.
3. Select public exponent $e = 65537$ with $\gcd(e, \phi(n)) = 1$.
4. Compute private exponent $d = e^{-1} \bmod \phi(n)$ using the iterative **Extended Euclidean Algorithm**.
5. **Padding (RFC 8017 RSAES-OAEP-SHA256):** Splits arbitrary-length bytes into $\le 190$-byte chunks ($k - 2 \cdot hLen - 2 = 256 - 64 - 2 = 190$), encodes $DB = lHash \parallel PS \parallel 0x01 \parallel M$ (binding `entity_type:entity_id:field_name:v<ver>` as OAEP label), masks with `MGF1-SHA256`, and encrypts each chunk directly with $c = m^e \bmod n$.
6. Wire format: `b"RSAO" (4B) || num_chunks (4B BE) || [256-byte RSA block] * num_chunks`. Decryption uses CRT acceleration when `p, q` are present and checks `y == 0` and `lHash' == lHash` in constant time.

### 3.2 Pure ECC ElGamal on NIST P-256 (`ecc.py`, `ecc_elgamal.py`)
Curve equation over prime field $\mathbb{F}_p$: $y^2 \equiv x^3 + ax + b \pmod{p}$ with standard FIPS 186-4 parameters `(p, a, b, G, n, h=1)`.
- **Point validation (`is_valid_point`):** Rejects infinity, checks range $[0, p-1]$, checks curve equation, confirms $n \cdot P = \mathcal{O}$.
- **Jacobian projective scalar multiplication (`scalar_multiply`):** Uses $a = -3 \pmod{p}$ Jacobian coordinates to avoid modular inversions inside the loop (~20× faster than naive affine doubling).
- **Koblitz message-to-point embedding (`encode_bytes_to_point`):** Encodes `len(chunk) (1B) || chunk (<=29B)` padded to 30 bytes, shifts left 8 bits, and searches $k \in [0, 255]$ until $x^3 + ax + b$ is a quadratic residue mod $p$ (computing square root directly via $r^{(p+1)/4} \bmod p$ since $p \equiv 3 \pmod{4}$).
- **ElGamal encryption (zero AES / zero XOR):**
  - Pick fresh CSPRNG scalar $r \in [1, n-1]$ per chunk.
  - Compute $C_1 = rG$ and $C_2 = M + rQ_{\text{recipient}}$.
- **ElGamal decryption:**
  - Compute $M = C_2 - d \cdot C_1 = (M + rdG) - d(rG) = M$, then decode $M$ back to exact bytes.
- Wire format: `b"ECEL" (4B) || num_chunks (4B BE) || [C1 (65B SEC1) || C2 (65B SEC1)] * num_chunks`.

### 3.3 ECDH & ECDSA (`ecdh.py`, `ecdsa.py`)
- **ECDH (`ecdh.py`):** Computes shared secret $Z = (d_A \cdot Q_B)_x = (d_B \cdot Q_A)_x$ for key-agreement demonstration.
- **ECDSA (`ecdsa.py`):** Uses SHA-256 message digest + **RFC 6979 deterministic nonce generation** built on our custom HMAC-SHA256 + low-S canonicalization. Used to sign/verify every authenticated access token.

### 3.4 PBKDF2-HMAC-SHA256 (`pbkdf2.py`, `password_service.py`)
Explicit RFC 8018 implementation over precomputed `ipad`/`opad` SHA-256 contexts (**600,000 iterations**, unique 256-bit random salt per password, constant-time comparison). Never calls `hashlib.pbkdf2_hmac` at runtime.

### 3.5 HMAC-SHA256 & Data Integrity (`hmac_sha256.py`, `integrity_service.py`)
Explicitly computes $\mathrm{HMAC}(K, m) = H((K' \oplus \mathrm{opad}) \parallel H((K' \oplus \mathrm{ipad}) \parallel m))$. Covers canonical metadata of every row in `encrypted_records`, private keys in `crypto_keys`, uploaded file blobs in `encrypted_files`, and `user_security.role_hmac`.

---

## 4. Workflows

### Registration & Pure Asymmetric Encryption Flow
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
    API->>Crypto: Chunked RSA-OAEP-2048 encrypt PII + HMAC-SHA256
    API->>Crypto: Compute role_hmac(user_id, 'student')
    API->>DB: Store user_security + encrypted_records (DIRECT-ASYMMETRIC)
    API->>Crypto: Sign ECDSA-P256 access token + hashed refresh token
    API-->>U: Set HttpOnly cookies (cc_access_token, cc_refresh_token) + cc_csrf_token
```

### Data Retrieval (Verify-Before-Decrypt)
1. Authenticate custom ECDSA-P256 token & verify active non-revoked session in `user_sessions`.
2. Enforce CSRF double-submit header on state-changing cookie requests.
3. Verify `user_security.role_hmac` matches `users.role_id`.
4. Verify role permissions and resource ownership (`access_control.py`).
5. Fetch encrypted envelope from `encrypted_records`.
6. **Verify HMAC-SHA256 in constant time FIRST.** On mismatch, abort with `409 INTEGRITY_VIOLATION` and log critical `hmac_verification_failed` event.
7. Load private key for the recorded `key_id`/`key_version` (unwrapping from `crypto_keys` via external `RSA-OAEP-2048-KEK`).
8. Decrypt directly with chunked **RSA-OAEP-2048** or chunked **ECC ElGamal (NIST P-256)** and return authorized fields only.

---

## 5. Database Tables (`backend/db/security_migration.sql`)
- `crypto_keys` — key metadata, public key JSON, RSA-KEK-encrypted private key (`priv_nonce='RSA-OAEP-2048-KEK'`, `priv_tag='OAEP-SHA256'`), `priv_hmac`, status.
- `key_rotation_history` — tracks every rotation and count of re-encrypted & verified records.
- `user_security` — blind indexes, PBKDF2 salt/hash/iterations, RSA-OAEP encrypted TOTP secrets, replay timestep, lockout counters, hashed recovery codes, `role_hmac`.
- `encrypted_records` — pure asymmetric ciphertexts (`algorithm IN ('RSA-OAEP-2048','ECC-ELGAMAL-P256')`, `nonce_b64='ASYM'`, `auth_tag_b64='OAEP-SHA256'|'KOBLITZ-P256'`, `wrapped_dek_b64='DIRECT-ASYMMETRIC'`, `hmac_sha256`).
- `user_sessions` — active session tracking, refresh token SHA-256 hash & previous hash (replay detection), CSRF token, signing key version, revocation metadata.
- `auth_challenges` — short-lived pre-2FA login challenges.
- `encrypted_files` — registry of chunked RSA-OAEP-2048 `.enc` uploaded files on disk.
- `security_audit_logs` — sanitized event audit trail (never logs secrets, passwords, OTPs, tokens, or PII).

> **Note:** Existing columns `nonce_b64`, `auth_tag_b64`, and `wrapped_dek_b64` were retained non-destructively from the initial migration and hold explicit pure-asymmetric markers (`'ASYM'`, `'OAEP-SHA256'`/`'KOBLITZ-P256'`, `'DIRECT-ASYMMETRIC'`). Zero AES or symmetric encryption is stored or executed.

---

## 6. Key API Endpoints
- **Public Key Distribution:** `GET /api/security/keys/public` (active public keys ONLY — never private keys)
- **Auth & 2FA:** `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/login/verify-2fa`, `POST /api/auth/refresh`, `POST /api/auth/logout`, `POST /api/auth/logout-all`, `GET /api/auth/sessions`, `DELETE /api/auth/sessions/<sid>`, `POST /api/auth/2fa/enroll`, `POST /api/auth/2fa/verify-enrollment`, `POST /api/auth/2fa/disable`, `POST /api/auth/2fa/recovery-codes/regenerate`
- **Encrypted Files:** `GET /api/security/files/<file_id>` (public `/api/uploads/tasks/*` and `/api/uploads/submissions/*` return `403`)
- **SuperAdmin Security:** `GET /api/security/overview`, `GET /api/security/keys`, `GET /api/security/keys/rotations`, `POST /api/security/keys/rotate`, `GET /api/security/audit-logs`, `GET /api/security/ciphertext-sample`
- **Live Crypto Demos (SuperAdmin):** `POST /api/security/demo/rsa-oaep`, `POST /api/security/demo/ecc-suite`, `POST /api/security/demo/hmac-tamper`, `POST /api/security/demo/pbkdf2`, `POST /api/security/demo/session-signature`
