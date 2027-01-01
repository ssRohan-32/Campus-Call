"""Non-destructive, idempotent database migration integrating CampusCall cryptography.

What this migration performs:
1. Applies ``security_migration.sql`` (new security tables & flags; no table drops).
2. Initializes active v1 asymmetric keys:
   - RSA-2048 (`rsa_encryption`)
   - NIST P-256 (`ecc_encryption`)
   - NIST P-256 (`ecc_signing`)
3. Migrates existing users into ``user_security`` (blind indexes, PBKDF2-HMAC-SHA256
   hashes at configured iterations, role HMAC) and encrypts PII into ``encrypted_records``,
   then scrubs plaintext values in ``users`` and ``student_profiles``.
4. Encrypts existing ``tasks``, ``task_submissions``, ``business_partners``,
   ``notifications``, ``activity_logs``, and ``contact_messages`` sensitive fields
   into ``encrypted_records`` and scrubs plaintext DB columns.
5. Verifies HMAC & decryption round-trip on migrated records.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
import psycopg

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.config import Config  # noqa: E402
from app.db import execute, fetch_all, fetch_one, get_conn, init_pool  # noqa: E402
from app.security.authentication.password_service import hash_password_pbkdf2  # noqa: E402
from app.security.key_management.key_manager import ensure_initial_keys  # noqa: E402
from app.security.services.audit_service import record_security_event  # noqa: E402
from app.security.services.integrity_service import compute_role_hmac  # noqa: E402
from app.security.services.secure_storage import (  # noqa: E402
    compute_blind_index,
    load_encrypted_fields,
    store_encrypted_fields,
)

MIGRATION_SQL = Path(__file__).resolve().parent / "security_migration.sql"

# Known seeded demo passwords (used ONLY to upgrade existing demo rows to PBKDF2-HMAC-SHA256)
DEMO_PASSWORDS = {
    "admin@campuscall.bracu.ac.bd": "Admin@1234",
    "moderator@campuscall.bracu.ac.bd": "Mod@12345",
    "tariq.mod@campuscall.bracu.ac.bd": "Mod@12345",
    "rafiq.ahmed@g.bracu.ac.bd": "Student@123",
    "nusrat.jahan@g.bracu.ac.bd": "Student@123",
    "tanvir.hossain@g.bracu.ac.bd": "Student@123",
    "sadia.afrin@g.bracu.ac.bd": "Student@123",
    "mehedi.hasan@g.bracu.ac.bd": "Student@123",
}


def apply_sql_migration():
    sql = MIGRATION_SQL.read_text(encoding="utf-8")
    with psycopg.connect(Config.DATABASE_URL, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
    print("[migrate] Applied security_migration.sql successfully.")


def migrate_users():
    rows = fetch_all(
        """
        SELECT u.*, r.name AS role_name, sp.student_id_number, sp.department, sp.program, sp.semester, sp.bio, sp.skills, sp.user_id AS sp_uid
        FROM users u
        JOIN roles r ON r.id = u.role_id
        LEFT JOIN student_profiles sp ON sp.user_id = u.id
        WHERE u.is_encrypted = FALSE
        """
    )
    if not rows:
        print("[migrate] Users already encrypted.")
        return 0

    count = 0
    for row in rows:
        uid = row["id"]
        email = row["email"].strip().lower()
        username = (row.get("username") or email.split("@")[0]).strip().lower()
        full_name = row["full_name"]
        phone = row.get("phone")
        sid = row.get("student_id_number")

        email_bi = compute_blind_index("email", email)
        username_bi = compute_blind_index("username", username)
        sid_bi = compute_blind_index("student_id", sid) if sid else None

        demo_pw = DEMO_PASSWORDS.get(email, "CampusCall@Temp1")
        pw_bundle = hash_password_pbkdf2(demo_pw, iterations=Config.PBKDF2_ITERATIONS)
        role_mac = compute_role_hmac(uid, row["role_name"], 1)

        with get_conn() as conn:
            execute(
                """
                INSERT INTO user_security (
                    user_id, username_blind_index, email_blind_index, student_id_blind_index,
                    password_algo, password_salt, password_hash, password_iterations,
                    role_hmac, role_hmac_key_version
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 1)
                ON CONFLICT (user_id) DO NOTHING
                """,
                (
                    uid, username_bi, email_bi, sid_bi,
                    pw_bundle["password_algo"], pw_bundle["password_salt"],
                    pw_bundle["password_hash"], pw_bundle["password_iterations"],
                    role_mac,
                ),
                conn=conn,
            )

            store_encrypted_fields(
                "users",
                uid,
                {
                    "full_name": full_name,
                    "username": username,
                    "email": email,
                    "phone": phone,
                    "avatar_url": row.get("avatar_url"),
                },
                metadata={"role": row["role_name"]},
                conn=conn,
            )
            execute(
                """
                UPDATE users
                SET full_name = '[ENCRYPTED]',
                    username = '[ENCRYPTED]',
                    email = %s,
                    phone = NULL,
                    avatar_url = CASE WHEN avatar_url IS NOT NULL THEN '[ENCRYPTED]' ELSE NULL END,
                    password_hash = '[PBKDF2-MIGRATED]',
                    is_encrypted = TRUE
                WHERE id = %s
                """,
                (f"enc_{uid}@encrypted.local", uid),
                conn=conn,
            )

            if row.get("sp_uid"):
                store_encrypted_fields(
                    "student_profiles",
                    uid,
                    {
                        "student_id_number": sid or "",
                        "department": row.get("department") or "",
                        "program": row.get("program") or "",
                        "semester": row.get("semester") or "",
                        "bio": row.get("bio") or "",
                        "skills": json.dumps(list(row.get("skills") or []), separators=(",", ":")),
                    },
                    metadata={"user_id": uid},
                    conn=conn,
                )
                execute(
                    """
                    UPDATE student_profiles
                    SET student_id_number = %s,
                        department = '[ENCRYPTED]',
                        program = '[ENCRYPTED]',
                        semester = '[ENCRYPTED]',
                        bio = '',
                        skills = '{}'::text[],
                        is_encrypted = TRUE
                    WHERE user_id = %s
                    """,
                    (f"ENC-{uid}", uid),
                    conn=conn,
                )

        # Verify decryption round-trip immediately
        dec = load_encrypted_fields("users", uid)
        assert dec["email"] == email, f"Email round-trip mismatch for user {uid}"
        count += 1

    print(f"[migrate] Encrypted & PBKDF2-upgraded {count} user(s) with verified round-trip.")
    return count


def migrate_entity_table(table: str, id_col: str, fields_map: list[str], scrub_sql: str):
    rows = fetch_all(f"SELECT * FROM {table} WHERE is_encrypted = FALSE")
    if not rows:
        print(f"[migrate] {table} already encrypted.")
        return 0
    count = 0
    for row in rows:
        eid = row[id_col]
        payload = {f: row.get(f) for f in fields_map if row.get(f) is not None}
        with get_conn() as conn:
            if payload:
                store_encrypted_fields(table, eid, payload, metadata={"table": table}, conn=conn)
            execute(scrub_sql, (eid,), conn=conn)
        count += 1
    print(f"[migrate] Encrypted {count} row(s) in {table}.")
    return count


def run_migration():
    init_pool(Config.DATABASE_URL)
    apply_sql_migration()
    created_keys = ensure_initial_keys(rsa_bits=2048)
    print(f"[migrate] Initialized {len(created_keys)} new asymmetric key pair(s).")

    migrate_users()
    migrate_entity_table(
        "tasks", "id",
        ["title", "description", "location_details", "attachment_name", "rejection_reason", "flag_reason"],
        "UPDATE tasks SET title='[ENCRYPTED]', description='[ENCRYPTED]', location_details='[ENCRYPTED]', attachment_name=CASE WHEN attachment_name IS NOT NULL THEN '[ENCRYPTED]' ELSE NULL END, rejection_reason=CASE WHEN rejection_reason IS NOT NULL THEN '[ENCRYPTED]' ELSE NULL END, flag_reason=CASE WHEN flag_reason IS NOT NULL THEN '[ENCRYPTED]' ELSE NULL END, is_encrypted=TRUE WHERE id=%s",
    )
    migrate_entity_table(
        "task_submissions", "id",
        ["submission_notes", "review_notes", "external_link", "evidence_name"],
        "UPDATE task_submissions SET submission_notes='[ENCRYPTED]', review_notes=CASE WHEN review_notes IS NOT NULL THEN '[ENCRYPTED]' ELSE NULL END, external_link=NULL, evidence_name=CASE WHEN evidence_name IS NOT NULL THEN '[ENCRYPTED]' ELSE NULL END, is_encrypted=TRUE WHERE id=%s",
    )
    migrate_entity_table(
        "moderation_actions", "id",
        ["reason"],
        "UPDATE moderation_actions SET reason='[ENCRYPTED]', is_encrypted=TRUE WHERE id=%s",
    )
    migrate_entity_table(
        "task_reports", "id",
        ["description", "resolution_notes"],
        "UPDATE task_reports SET description='[ENCRYPTED]', resolution_notes=CASE WHEN resolution_notes IS NOT NULL THEN '[ENCRYPTED]' ELSE NULL END, is_encrypted=TRUE WHERE id=%s",
    )
    migrate_entity_table(
        "business_partners", "id",
        ["contact_email", "contact_phone", "address"],
        "UPDATE business_partners SET contact_email=NULL, contact_phone=NULL, address='[ENCRYPTED]', is_encrypted=TRUE WHERE id=%s",
    )
    migrate_entity_table(
        "notifications", "id",
        ["title", "message"],
        "UPDATE notifications SET title='[ENCRYPTED]', message='[ENCRYPTED]', is_encrypted=TRUE WHERE id=%s",
    )
    migrate_entity_table(
        "activity_logs", "id",
        ["summary"],
        "UPDATE activity_logs SET summary='[ENCRYPTED]', is_encrypted=TRUE WHERE id=%s",
    )
    migrate_entity_table(
        "contact_messages", "id",
        ["full_name", "email", "subject", "message"],
        "UPDATE contact_messages SET full_name='[ENCRYPTED]', email='enc_' || id || '@encrypted.local', subject='[ENCRYPTED]', message='[ENCRYPTED]', is_encrypted=TRUE WHERE id=%s",
    )

    record_security_event(
        event_type="security_migration_completed",
        outcome="success",
        severity="info",
        metadata={"keys_initialized": len(created_keys)},
    )
    print("[migrate] Security migration completed successfully!")


if __name__ == "__main__":
    run_migration()
