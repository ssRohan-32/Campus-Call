# CampusCall

A full-stack, cryptographically secured campus task-sharing and rewards web application built exclusively for **BRAC University** students.

Students can post academic (learning-support only) and non-academic tasks, accept tasks posted by peers, submit proof of completion, earn verified reward points, and redeem discounts and vouchers from partnered local businesses. Moderators handle task approvals, completion verification, and reports, while a SuperAdmin manages users, categories, partners, rewards, points, platform settings, cryptographic keys, and security audit logs.

## Tech Stack

- **Frontend:** React 18, Vite 6, Tailwind CSS 3, React Router 6, Lucide React, Recharts
- **Backend:** Python 3.12, Flask 3.1, Flask-CORS, `psycopg` 3, `segno`, `cryptography` (`AESGCM` only for symmetric encryption)
- **Database:** PostgreSQL 17

## Cryptographic Security Features

- **From-scratch asymmetric & core algorithms** (`backend/app/security/crypto/`): RSA-2048 (`rsa.py`, `rsa_oaep.py`), NIST P-256 ECC (`ecc.py`, `ecdh.py`, `ecdsa.py`, `ecies.py`), RFC 2104 `HMAC-SHA256`, RFC 5869 `HKDF-SHA256`, and RFC 8018 `PBKDF2-HMAC-SHA256` (600,000 iterations)
- **Hybrid database & file encryption:** AES-256-GCM with per-field DEKs wrapped by RSA-OAEP-2048 (users/profiles/TOTP/files) and ECIES-P256 (tasks/submissions/partners/notifications/logs/messages) + keyed HMAC blind indexes
- **Key management & rotation:** Separate KEK-encrypted private keys, versioning, metadata-only APIs, and transactional rotation with round-trip verification
- **Authentication & sessions:** TOTP 2FA (SVG QR code, replay guard, lockout, hashed recovery codes), custom ECDSA-P256 signed `HttpOnly` cookies, CSRF double-submit, refresh-token rotation + replay revocation (zero tokens in `localStorage`)
- **Integrity, RBAC & audit:** Verify-before-decrypt HMAC-SHA256 checks, `role_hmac` protection, server-side RBAC + ownership enforcement, and sanitized `security_audit_logs`

See [SECURITY_IMPLEMENTATION.md](SECURITY_IMPLEMENTATION.md) and [CRYPTOGRAPHY_DEMO_GUIDE.md](CRYPTOGRAPHY_DEMO_GUIDE.md) for architecture diagrams, mathematical details, and evaluation demos.

## Quick Start (Windows)

1. Copy `.env.example` to `.env` and fill in `DATABASE_URL` plus three distinct 64-hex-char keys (`CRYPTO_KEK_HEX`, `CRYPTO_HMAC_KEY_HEX`, `CRYPTO_BLIND_INDEX_KEY_HEX`):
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
