"""Notification, activity-log (encrypted at rest!), and platform settings helpers."""
from __future__ import annotations

import json
from psycopg.types.json import Jsonb
from ..db import execute, execute_returning, fetch_all, fetch_one
from ..security.services.secure_storage import load_encrypted_fields_batch, store_encrypted_fields


def create_notification(
    user_id: int,
    title: str,
    message: str,
    ntype: str = "system",
    link_url: str | None = None,
    conn=None,
):
    row = execute_returning(
        """
        INSERT INTO notifications (user_id, title, message, type, link_url, is_encrypted)
        VALUES (%s, '[ENCRYPTED]', '[ENCRYPTED]', %s, %s, TRUE)
        RETURNING id, user_id, type, link_url, is_read, created_at
        """,
        (user_id, ntype, link_url),
        conn=conn,
    )
    store_encrypted_fields(
        "notifications",
        row["id"],
        {"title": title[:160], "message": message},
        metadata={"user_id": user_id, "type": ntype},
        conn=conn,
    )
    row["title"] = title[:160]
    row["message"] = message
    return row


def decrypt_notifications(rows: list[dict], actor_user_id: int | None = None, ip_address: str | None = None) -> list[dict]:
    enc_ids = [r["id"] for r in rows if r.get("is_encrypted")]
    enc_map = load_encrypted_fields_batch("notifications", enc_ids, actor_user_id=actor_user_id, ip_address=ip_address)
    out = []
    for r in rows:
        item = dict(r)
        if item.get("is_encrypted"):
            fields = enc_map.get(str(item["id"]), {})
            item["title"] = fields.get("title", "[Encrypted]")
            item["message"] = fields.get("message", "[Encrypted]")
        out.append(item)
    return out


def notify_roles(
    roles: list[str],
    title: str,
    message: str,
    ntype: str = "system",
    link_url: str | None = None,
    conn=None,
):
    rows = fetch_all(
        """
        SELECT u.id
        FROM users u
        JOIN roles r ON r.id = u.role_id
        WHERE r.name = ANY(%s) AND u.status = 'active'
        """,
        (roles,),
        conn=conn,
    )
    for row in rows:
        create_notification(row["id"], title, message, ntype, link_url, conn=conn)


def log_activity(
    actor_id: int | None,
    actor_role: str | None,
    action: str,
    entity_type: str,
    entity_id: int | None,
    summary: str,
    details: dict | None = None,
    ip_address: str | None = None,
    conn=None,
):
    row = execute_returning(
        """
        INSERT INTO activity_logs (
            actor_id, actor_role, action, entity_type, entity_id,
            summary, details, ip_address, is_encrypted
        )
        VALUES (%s, %s, %s, %s, %s, '[ENCRYPTED]', %s, %s, TRUE)
        RETURNING id
        """,
        (
            actor_id,
            actor_role,
            action[:80],
            entity_type[:40],
            entity_id,
            Jsonb(details or {}),
            ip_address[:64] if ip_address else None,
        ),
        conn=conn,
    )
    store_encrypted_fields(
        "activity_logs",
        row["id"],
        {"summary": summary},
        metadata={"action": action[:80], "entity_type": entity_type[:40]},
        conn=conn,
    )
    return row


def decrypt_activity_logs(rows: list[dict], actor_user_id: int | None = None, ip_address: str | None = None) -> list[dict]:
    enc_ids = [r["id"] for r in rows if r.get("is_encrypted")]
    enc_map = load_encrypted_fields_batch("activity_logs", enc_ids, actor_user_id=actor_user_id, ip_address=ip_address)
    out = []
    for r in rows:
        item = dict(r)
        if item.get("is_encrypted"):
            item["summary"] = enc_map.get(str(item["id"]), {}).get("summary", "[Encrypted]")
        out.append(item)
    return out


def record_moderation_action(
    moderator_id: int,
    target_type: str,
    target_id: int,
    action_type: str,
    reason: str,
    task_id: int | None = None,
    metadata: dict | None = None,
    conn=None,
):
    """Insert a moderation_actions row with ECC ElGamal-encrypted reason."""
    row = execute_returning(
        """
        INSERT INTO moderation_actions (
            moderator_id, target_type, target_id, task_id,
            action_type, reason, metadata, is_encrypted
        )
        VALUES (%s, %s, %s, %s, %s, '[ENCRYPTED]', %s, TRUE)
        RETURNING id
        """,
        (moderator_id, target_type, target_id, task_id, action_type, Jsonb(metadata or {})),
        conn=conn,
    )
    store_encrypted_fields(
        "moderation_actions",
        row["id"],
        {"reason": reason or ""},
        metadata={"action_type": action_type, "target_type": target_type, "target_id": target_id},
        conn=conn,
    )
    return row


def get_setting(key: str, default=None, conn=None):
    row = fetch_one(
        "SELECT setting_value, value_type FROM platform_settings WHERE setting_key = %s",
        (key,),
        conn=conn,
    )
    if not row:
        return default
    val = row["setting_value"]
    vtype = row["value_type"]
    if vtype == "number":
        try:
            return int(val)
        except ValueError:
            try:
                return float(val)
            except ValueError:
                return default
    if vtype == "boolean":
        return val.strip().lower() in {"true", "1", "yes", "on"}
    if vtype == "json":
        try:
            return json.loads(val)
        except json.JSONDecodeError:
            return default
    return val


def get_int_setting(key: str, default: int, conn=None) -> int:
    val = get_setting(key, default, conn=conn)
    try:
        return int(val)
    except (TypeError, ValueError):
        return default


def get_bool_setting(key: str, default: bool, conn=None) -> bool:
    val = get_setting(key, default, conn=conn)
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() in {"true", "1", "yes", "on"}


def mark_notifications_read(user_id: int, notification_id: int | None = None):
    if notification_id is not None:
        return execute(
            "UPDATE notifications SET is_read = TRUE WHERE id = %s AND user_id = %s",
            (notification_id, user_id),
        )
    return execute(
        "UPDATE notifications SET is_read = TRUE WHERE user_id = %s AND is_read = FALSE",
        (user_id,),
    )
