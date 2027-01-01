"""Security audit logging service.

Records security-relevant events to ``security_audit_logs`` and NEVER logs
passwords, OTP codes, recovery codes, private keys, access/refresh tokens, or
plaintext sensitive user data.
"""
from __future__ import annotations

import secrets
from psycopg.types.json import Jsonb

from ...db import execute_returning, fetch_all, fetch_one

_FORBIDDEN_META_KEYS = {
    "password", "password_hash", "new_password", "current_password",
    "otp", "totp", "totp_secret", "recovery_code", "private_key",
    "dek", "kek", "access_token", "refresh_token", "token", "secret",
    "hmac_key", "blind_index_key", "email", "phone",
}


def _sanitize_metadata(metadata: dict | None) -> dict:
    if not metadata:
        return {}
    clean = {}
    for k, v in metadata.items():
        if str(k).lower() in _FORBIDDEN_META_KEYS:
            clean[k] = "[REDACTED]"
        else:
            clean[k] = v
    return clean


def record_security_event(
    event_type: str,
    outcome: str = "success",
    user_id: int | None = None,
    severity: str = "info",
    ip_address: str | None = None,
    user_agent: str | None = None,
    metadata: dict | None = None,
    conn=None,
):
    if outcome not in {"success", "failure", "blocked"}:
        outcome = "info" if outcome == "info" else "failure"
        if outcome == "info":
            outcome = "success"
    if severity not in {"info", "warning", "critical"}:
        severity = "info"

    event_id = f"SEC-{secrets.token_hex(6).upper()}"
    safe_meta = _sanitize_metadata(metadata)
    try:
        return execute_returning(
            """
            INSERT INTO security_audit_logs (
                event_id, user_id, event_type, severity, outcome,
                ip_address, user_agent, metadata
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id, event_id, created_at
            """,
            (
                event_id,
                user_id,
                event_type[:64],
                severity,
                outcome,
                ip_address[:64] if ip_address else None,
                user_agent[:255] if user_agent else None,
                Jsonb(safe_meta),
            ),
            conn=conn,
        )
    except Exception:
        # Audit logging failure should not break primary flow when conn already rolled back
        return None


def list_security_events(
    event_type: str | None = None,
    outcome: str | None = None,
    severity: str | None = None,
    search: str = "",
    page: int = 1,
    page_size: int = 25,
):
    conditions = []
    params = []
    if event_type:
        conditions.append("event_type = %s")
        params.append(event_type)
    if outcome in {"success", "failure", "blocked"}:
        conditions.append("outcome = %s")
        params.append(outcome)
    if severity in {"info", "warning", "critical"}:
        conditions.append("severity = %s")
        params.append(severity)
    if search:
        like = f"%{search.strip()}%"
        conditions.append("(event_type ILIKE %s OR event_id ILIKE %s OR metadata::text ILIKE %s)")
        params.extend([like, like, like])
    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    offset = (max(1, page) - 1) * page_size

    total = fetch_one(
        f"SELECT COUNT(*) AS total FROM security_audit_logs {where_sql}",
        tuple(params),
    )["total"]

    rows = fetch_all(
        f"""
        SELECT id, event_id, user_id, event_type, severity, outcome,
               ip_address, user_agent, metadata, created_at
        FROM security_audit_logs
        {where_sql}
        ORDER BY created_at DESC
        LIMIT %s OFFSET %s
        """,
        tuple(params) + (page_size, offset),
    )
    return {
        "items": [
            {
                "id": r["id"],
                "event_id": r["event_id"],
                "user_id": r["user_id"],
                "event_type": r["event_type"],
                "severity": r["severity"],
                "outcome": r["outcome"],
                "ip_address": r["ip_address"],
                "user_agent": r["user_agent"],
                "metadata": r["metadata"] or {},
                "created_at": r["created_at"].isoformat(),
            }
            for r in rows
        ],
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total": int(total),
            "total_pages": max(1, (int(total) + page_size - 1) // page_size),
        },
    }


def get_security_overview_stats() -> dict:
    row = fetch_one(
        """
        SELECT
            (SELECT COUNT(*) FROM user_security) AS total_secured_users,
            (SELECT COUNT(*) FROM user_security WHERE totp_enabled = TRUE) AS totp_enabled_users,
            (SELECT COUNT(*) FROM user_sessions WHERE is_revoked = FALSE AND expires_at > NOW()) AS active_sessions,
            (SELECT COUNT(*) FROM security_audit_logs WHERE event_type IN ('login_failed', 'totp_failed') AND created_at >= NOW() - INTERVAL '7 days') AS auth_failures_7d,
            (SELECT COUNT(*) FROM security_audit_logs WHERE event_type IN ('hmac_verification_failed', 'role_integrity_failed') AND created_at >= NOW() - INTERVAL '30 days') AS integrity_failures_30d,
            (SELECT COUNT(*) FROM security_audit_logs WHERE event_type = 'unauthorized_access' AND created_at >= NOW() - INTERVAL '7 days') AS unauthorized_attempts_7d,
            (SELECT COUNT(*) FROM encrypted_records) AS total_encrypted_records,
            (SELECT COUNT(*) FROM encrypted_files) AS total_encrypted_files
        """
    )
    return {k: int(v or 0) for k, v in row.items()}
