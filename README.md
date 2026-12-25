# CampusCall

A full-stack campus task-sharing and rewards web application built exclusively for **BRAC University** students.

Students can post academic (learning-support only) and non-academic tasks, accept tasks posted by peers, submit proof of completion, earn verified reward points, and redeem discounts and vouchers from partnered local businesses. Moderators handle task approvals, completion verification, and reports, while a SuperAdmin manages users, categories, partners, rewards, points, and platform settings.

## Tech Stack

- **Frontend:** React, Vite, Tailwind CSS, React Router, Lucide React, Recharts
- **Backend:** Python, Flask, Flask-CORS, psycopg 3, bcrypt, PyJWT
- **Database:** PostgreSQL

## Key Features

- Role-based access control for **Students**, **Moderators**, and **SuperAdmin**
- Enforced task workflow: `Pending Approval` → `Open` → `In Progress` → `Pending Verification` → `Completed` (plus `Rejected` and `Cancelled`)
- Concurrency-safe task acceptance and duplicate-credit prevention using PostgreSQL row locks and partial unique indexes
- Atomic reward redemptions generating unique `CC-XXXX-XXXX` voucher codes
- Full points transaction ledger, notifications, activity logs, and dynamic platform settings

## Quick Start (Windows)

1. Copy `.env.example` to `.env` and configure your PostgreSQL connection (`DATABASE_URL`).
2. Start PostgreSQL (or bootstrap portable PostgreSQL 17 with `python scripts/setup_postgres.py`).
3. Set up and start the backend:
   ```powershell
   python -m venv backend/.venv
   backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
   backend/.venv/Scripts/python.exe backend/db/init_db.py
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
| Student | `rafiq.ahmed@g.bracu.ac.bd` | `Student@123` |
| Moderator | `moderator@campuscall.bracu.ac.bd` | `Mod@12345` |
| SuperAdmin | `admin@campuscall.bracu.ac.bd` | `Admin@1234` |

## Tests

```powershell
cd backend
.venv\Scripts\python.exe -m pytest tests/test_workflow.py -v
```
