# CampusCall

A full-stack, cryptographically secured campus task-sharing and rewards web application built exclusively for **BRAC University** students.

Students can post academic (learning-support only) and non-academic tasks, accept tasks posted by peers, submit proof of completion, earn verified reward points, and redeem discounts and vouchers from partnered local businesses. Moderators handle task approvals, completion verification, and reports, while a SuperAdmin manages users, categories, partners, rewards, points, platform settings, cryptographic keys, and security audit logs.

## Tech Stack

- **Frontend:** React 18, Vite 6, Tailwind CSS 3, React Router 6, Lucide React, Recharts
- **Backend:** Python 3.12, Flask 3.1, Flask-CORS, `psycopg` 3, `segno` (**zero** runtime `cryptography` or symmetric-encryption imports!)
- **Database:** PostgreSQL 17

## Cryptographic Security Features (Pure From-Scratch Asymmetric)

Strictly follows the **CSE447 Lab Project** rules — **exclusively asymmetric encryption**, implemented **from scratch** with **zero symmetric encryption** anywhere in runtime code:

- **Two distinct from-scratch asymmetric encryption algorithms** (`backend/app/security/crypto/`):
  - **Chunked RSA-OAEP-2048** (`rsa.py`, `rsa_oaep.py`) — Miller-Rabin primes, extended GCD modular inverse, RFC 8017 OAEP-SHA256 + MGF1. Encrypts `users`, `student_profiles`, `user_security` (TOTP secrets), `encrypted_files`, and private keys at rest via a separate external RSA-2048 KEK in `.env`.
  - **Chunked ECC ElGamal on NIST P-256** (`ecc.py`, `ecc_elgamal.py`) — Koblitz message-to-point embedding + Jacobian scalar multiplication ($C_1 = rG,\ C_2 = M + rQ,\ M = C_2 - dC_1$). Encrypts `tasks`, `task_submissions`, `business_partners`, `notifications`, `activity_logs`, and `contact_messages`.
- **Key management, distribution & rotation** (`backend/app/security/key_management/`): separate RSA/ECC keypairs, external RSA-2048 KEK protection (`CRYPTO_KEK_RSA_PUB_B64` / `CRYPTO_KEK_RSA_PRIV_B64`), public key distribution API (`GET /api/security/keys/public`), versioning, and atomic re-encryption & verification before retiring old keys.
- **Hashing, integrity & blind indexes:** Explicit RFC 2104 `HMAC-SHA256` (`hmac_sha256.py`) for verify-before-decrypt record integrity, `role_hmac`, and login blind indexes; explicit RFC 8018 `PBKDF2-HMAC-SHA256` (`pbkdf2.py`, 600,000 iterations, unique 256-bit salt) for passwords.
- **Authentication, 2FA & sessions:** RFC 6238 TOTP 2FA (SVG QR code, replay guard, lockout, hashed recovery codes), custom `ECDSA-P256` signed `HttpOnly` cookies (`ecdsa.py`, `token_signing.py` — no PyJWT), CSRF double-submit, refresh-token rotation + replay revocation (zero tokens in `localStorage`).
- **RBAC & audit:** Server-side role checks, resource ownership enforcement, and sanitized `security_audit_logs`.

See [`backend/app/security/README.md`](backend/app/security/README.md), [`SECURITY_IMPLEMENTATION.md`](SECURITY_IMPLEMENTATION.md), and [`CRYPTOGRAPHY_DEMO_GUIDE.md`](CRYPTOGRAPHY_DEMO_GUIDE.md) for the organized folder map, architecture diagrams, mathematical details, and evaluation demos.

## Quick Start (Windows)

1. Copy `.env.example` to `.env` and fill in `DATABASE_URL`, an external RSA-2048 KEK keypair (`CRYPTO_KEK_RSA_PUB_B64`, `CRYPTO_KEK_RSA_PRIV_B64` generated via `backend/app/security/crypto/rsa.py`), and two distinct 64-hex-char HMAC keys (`CRYPTO_HMAC_KEY_HEX`, `CRYPTO_BLIND_INDEX_KEY_HEX`):
   ```powershell
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
2. Start PostgreSQL (or bootstrap portable PostgreSQL 17 with `python scripts/setup_postgres.py`).
3. Set up, migrate, and start the backend:
   ```powershell
   python -m venv backend/.venv
   backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
   backend/.venv/Scripts/python.exe backend/db/init_db.py
   backend/.venv/Scripts/python.exe backend/db/migrate_security.py
   backend/.venv/Scripts/python.exe backend/run.py
   ```
4. Set up and start the frontend:
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```
5. Open `http://localhost:5173`. (Shortcut: run `.\scripts\start_dev.ps1`.)

## Demo Accounts

| Role | Email | Password |
| --- | --- | --- |
| SuperAdmin | `admin@campuscall.bracu.ac.bd` | `Admin@1234` |
| Moderator | `moderator@campuscall.bracu.ac.bd` | `Mod@12345` |
| Student | `rafiq.ahmed@g.bracu.ac.bd` | `Student@123` |

## Tests

```powershell
cd backend
.venv\Scripts\python.exe -m pytest tests/test_crypto.py tests/test_security_integration.py tests/test_workflow.py -v
```
