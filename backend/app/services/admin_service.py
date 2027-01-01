"""Admin service integrated with pure asymmetric encryption (RSA-OAEP-2048 / ECC-ElGamal-P256),
PBKDF2-HMAC-SHA256, role HMAC protection, blind indexes, and security audit logging.
"""
from __future__ import annotations

import secrets
from ..config import Config
from ..db import execute, execute_returning, fetch_all, fetch_one, get_conn
from ..errors import ConflictError, NotFoundError, ValidationError
from ..security.authentication.password_service import hash_password_pbkdf2, validate_password_policy
from ..security.authentication.session_manager import revoke_all_user_sessions
from ..security.services.audit_service import record_security_event
from ..security.services.integrity_service import compute_role_hmac
from ..security.services.secure_storage import (
    compute_blind_index,
    load_encrypted_fields,
    load_encrypted_fields_batch,
    store_encrypted_fields,
)
from ..validators import (
    optional_str,
    parse_bool,
    parse_optional_date,
    require_enum,
    require_int,
    require_str,
    slugify,
    validate_email,
    validate_optional_url,
)
from .notification_service import create_notification, decrypt_activity_logs, log_activity, record_moderation_action
from .reward_service import REWARD_BASE_SELECT, serialize_reward


def get_admin_dashboard(actor_user_id: int | None = None):
    stats = fetch_one(
        """
        SELECT
            (SELECT COUNT(*) FROM users u JOIN roles r ON r.id = u.role_id WHERE r.name = 'student') AS total_students,
            (SELECT COUNT(*) FROM users u JOIN roles r ON r.id = u.role_id WHERE r.name = 'student' AND u.status = 'active') AS active_students,
            (SELECT COUNT(*) FROM users u JOIN roles r ON r.id = u.role_id WHERE r.name = 'moderator') AS total_moderators,
            (SELECT COUNT(*) FROM tasks) AS total_tasks,
            (SELECT COUNT(*) FROM tasks WHERE status = 'pending_approval') AS pending_tasks,
            (SELECT COUNT(*) FROM tasks WHERE status = 'open') AS open_tasks,
            (SELECT COUNT(*) FROM tasks WHERE status = 'in_progress') AS in_progress_tasks,
            (SELECT COUNT(*) FROM tasks WHERE status = 'pending_verification') AS pending_verifications,
            (SELECT COUNT(*) FROM tasks WHERE status = 'completed') AS completed_tasks,
            (SELECT COUNT(*) FROM task_reports WHERE status IN ('open', 'investigating')) AS open_reports,
            (SELECT COUNT(*) FROM business_partners WHERE is_active = TRUE) AS active_partners,
            (SELECT COUNT(*) FROM rewards WHERE is_active = TRUE) AS active_rewards,
            (SELECT COUNT(*) FROM reward_redemptions) AS total_redemptions,
            (SELECT COALESCE(SUM(points_delta), 0) FROM points_transactions WHERE points_delta > 0) AS total_points_issued,
            (SELECT COALESCE(SUM(-points_delta), 0) FROM points_transactions WHERE transaction_type = 'reward_redemption') AS total_points_redeemed,
            (SELECT COUNT(*) FROM contact_messages WHERE status = 'new') AS new_messages
        """
    )
    tasks_by_status = fetch_all("SELECT status, COUNT(*)::int AS count FROM tasks GROUP BY status ORDER BY count DESC")
    tasks_by_category = fetch_all(
        """
        SELECT c.name, COUNT(t.id)::int AS count
        FROM task_categories c
        LEFT JOIN tasks t ON t.category_id = c.id
        GROUP BY c.id, c.name
        ORDER BY count DESC, c.name ASC
        """
    )
    activity_trend = fetch_all(
        """
        WITH days AS (
            SELECT generate_series(CURRENT_DATE - INTERVAL '13 days', CURRENT_DATE, INTERVAL '1 day')::date AS day
        )
        SELECT
            d.day::text AS date,
            (SELECT COUNT(*)::int FROM tasks t WHERE t.created_at::date = d.day) AS tasks_created,
            (SELECT COUNT(*)::int FROM tasks t WHERE t.completed_at::date = d.day) AS tasks_completed,
            (SELECT COUNT(*)::int FROM reward_redemptions rr WHERE rr.redeemed_at::date = d.day) AS redemptions
        FROM days d
        ORDER BY d.day ASC
        """
    )
    raw_logs = fetch_all(
        """
        SELECT al.*, u.full_name AS actor_name
        FROM activity_logs al
        LEFT JOIN users u ON u.id = al.actor_id
        ORDER BY al.created_at DESC
        LIMIT 10
        """
    )
    dec_logs = decrypt_activity_logs(raw_logs, actor_user_id=actor_user_id)
    actor_enc = load_encrypted_fields_batch("users", [r["actor_id"] for r in raw_logs if r.get("actor_id")], actor_user_id=actor_user_id)

    return {
        "stats": {k: int(v or 0) for k, v in stats.items()},
        "tasks_by_status": tasks_by_status,
        "tasks_by_category": tasks_by_category,
        "activity_trend": activity_trend,
        "recent_logs": [
            {
                "id": r["id"],
                "actor_name": actor_enc.get(str(r["actor_id"]), {}).get("full_name", r["actor_name"]) if r.get("actor_id") else "System",
                "actor_role": r["actor_role"],
                "action": r["action"],
                "entity_type": r["entity_type"],
                "summary": r["summary"],
                "created_at": r["created_at"].isoformat(),
            }
            for r in dec_logs
        ],
    }


def list_users_by_role(role_name: str, search: str, status_filter: str | None, page: int, page_size: int, offset: int, actor_user_id: int | None = None):
    conditions = ["r.name = %s"]
    params = [role_name]
    if status_filter in {"active", "suspended"}:
        conditions.append("u.status = %s")
        params.append(status_filter)
    where_sql = f"WHERE {' AND '.join(conditions)}"

    rows = fetch_all(
        f"""
        SELECT
            u.id, u.full_name, u.email, u.status, u.phone, u.is_encrypted,
            u.last_login_at, u.created_at,
            r.name AS role,
            us.totp_enabled, us.password_algo,
            sp.student_id_number, sp.department, sp.program, sp.semester,
            sp.points_balance, sp.lifetime_points_earned, sp.total_points_redeemed,
            sp.tasks_completed_count, sp.tasks_posted_count, sp.is_encrypted AS sp_is_encrypted,
            (SELECT COUNT(*) FROM moderation_actions ma WHERE ma.moderator_id = u.id) AS moderation_actions_count
        FROM users u
        JOIN roles r ON r.id = u.role_id
        LEFT JOIN user_security us ON us.user_id = u.id
        LEFT JOIN student_profiles sp ON sp.user_id = u.id
        {where_sql}
        ORDER BY u.created_at DESC
        LIMIT 250
        """,
        tuple(params),
    )

    uids = [r["id"] for r in rows]
    u_enc = load_encrypted_fields_batch("users", uids, actor_user_id=actor_user_id)
    sp_enc = load_encrypted_fields_batch("student_profiles", uids, actor_user_id=actor_user_id) if role_name == "student" else {}

    q = (search or "").strip().lower()
    items = []
    for r in rows:
        uf = u_enc.get(str(r["id"]), {}) if r.get("is_encrypted") else {}
        sf = sp_enc.get(str(r["id"]), {}) if r.get("sp_is_encrypted") else {}
        item = {
            "id": r["id"],
            "full_name": uf.get("full_name", r["full_name"]),
            "email": uf.get("email", r["email"]),
            "role": r["role"],
            "status": r["status"],
            "phone": uf.get("phone", r["phone"]),
            "totp_enabled": bool(r.get("totp_enabled")),
            "password_algo": r.get("password_algo") or "PBKDF2-HMAC-SHA256",
            "last_login_at": r["last_login_at"].isoformat() if r["last_login_at"] else None,
            "created_at": r["created_at"].isoformat(),
            "student_id_number": sf.get("student_id_number", r["student_id_number"]),
            "department": sf.get("department", r["department"]),
            "program": sf.get("program", r["program"]),
            "semester": sf.get("semester", r["semester"]),
            "points_balance": int(r["points_balance"] or 0),
            "lifetime_points_earned": int(r["lifetime_points_earned"] or 0),
            "total_points_redeemed": int(r["total_points_redeemed"] or 0),
            "tasks_completed_count": int(r["tasks_completed_count"] or 0),
            "tasks_posted_count": int(r["tasks_posted_count"] or 0),
            "moderation_actions_count": int(r["moderation_actions_count"] or 0),
        }
        if q and not (
            q in item["full_name"].lower()
            or q in item["email"].lower()
            or q in (item["student_id_number"] or "").lower()
            or q in (item["department"] or "").lower()
        ):
            continue
        items.append(item)

    total = len(items)
    return {
        "items": items[offset : offset + page_size],
        "pagination": {
            "page": page, "page_size": page_size, "total": total,
            "total_pages": max(1, (total + page_size - 1) // page_size),
        },
    }


def create_moderator(admin: dict, data: dict, ip_address: str | None = None):
    full_name = require_str(data, "full_name", "Full name", min_len=2, max_len=120)
    email = validate_email(require_str(data, "email", "Email"))
    username = email.split("@")[0].strip().lower()
    password = validate_password_policy(require_str(data, "password", "Password", min_len=8))
    phone = optional_str(data, "phone", 32)

    email_bi = compute_blind_index("email", email)
    username_bi = compute_blind_index("username", username)
    pw_bundle = hash_password_pbkdf2(password, iterations=Config.PBKDF2_ITERATIONS)

    with get_conn() as conn:
        if fetch_one("SELECT user_id FROM user_security WHERE email_blind_index = %s", (email_bi,), conn=conn):
            raise ConflictError("An account with this email already exists.")
        role_row = fetch_one("SELECT id FROM roles WHERE name = 'moderator'", conn=conn)
        created = execute_returning(
            """
            INSERT INTO users (role_id, full_name, username, email, password_hash, status, phone, is_encrypted)
            VALUES (%s, '[ENCRYPTED]', '[ENCRYPTED]', %s, '[PBKDF2-SECURED]', 'active', NULL, TRUE)
            RETURNING id, status, created_at
            """,
            (role_row["id"], f"pending_{secrets.token_hex(6)}@encrypted.local"),
            conn=conn,
        )
        mid = created["id"]
        execute("UPDATE users SET email = %s WHERE id = %s", (f"enc_{mid}@encrypted.local", mid), conn=conn)

        role_mac = compute_role_hmac(mid, "moderator", 1)
        execute(
            """
            INSERT INTO user_security (
                user_id, username_blind_index, email_blind_index,
                password_algo, password_salt, password_hash, password_iterations,
                role_hmac, role_hmac_key_version
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 1)
            """,
            (mid, username_bi, email_bi, pw_bundle["password_algo"], pw_bundle["password_salt"], pw_bundle["password_hash"], pw_bundle["password_iterations"], role_mac),
            conn=conn,
        )
        store_encrypted_fields(
            "users", mid, {"full_name": full_name, "username": username, "email": email, "phone": phone},
            metadata={"role": "moderator"}, conn=conn,
        )
        log_activity(admin["id"], admin["role"], "moderator_created", "user", mid, f"SuperAdmin created moderator #{mid}.", ip_address=ip_address, conn=conn)
        record_security_event("moderator_created", "success", admin["id"], "info", ip_address, metadata={"moderator_id": mid}, conn=conn)

    return {"id": mid, "full_name": full_name, "email": email, "role": "moderator", "status": created["status"], "phone": phone, "created_at": created["created_at"].isoformat()}


def update_moderator(admin: dict, moderator_id: int, data: dict, ip_address: str | None = None):
    with get_conn() as conn:
        mod = fetch_one(
            "SELECT u.*, r.name AS role FROM users u JOIN roles r ON r.id = u.role_id WHERE u.id = %s AND r.name = 'moderator'",
            (moderator_id,),
            conn=conn,
        )
        if not mod:
            raise NotFoundError("Moderator not found.")
        cur_enc = load_encrypted_fields("users", moderator_id, actor_user_id=admin["id"], conn=conn)
        full_name = optional_str(data, "full_name", 120) or cur_enc.get("full_name") or mod["full_name"]
        phone = data.get("phone", cur_enc.get("phone"))
        if data.get("new_password"):
            pw = validate_password_policy(str(data["new_password"]))
            pw_b = hash_password_pbkdf2(pw, iterations=Config.PBKDF2_ITERATIONS)
            execute(
                "UPDATE user_security SET password_algo=%s, password_salt=%s, password_hash=%s, password_iterations=%s WHERE user_id=%s",
                (pw_b["password_algo"], pw_b["password_salt"], pw_b["password_hash"], pw_b["password_iterations"], moderator_id),
                conn=conn,
            )
            revoke_all_user_sessions(moderator_id, reason="admin_password_reset", ip_address=ip_address)
        store_encrypted_fields(
            "users", moderator_id,
            {"full_name": full_name, "username": cur_enc.get("username", ""), "email": cur_enc.get("email", ""), "phone": phone},
            metadata={"role": "moderator"}, conn=conn,
        )
        log_activity(admin["id"], admin["role"], "moderator_updated", "user", moderator_id, f"Updated moderator #{moderator_id}.", ip_address=ip_address, conn=conn)
        record_security_event("moderator_updated", "success", admin["id"], "info", ip_address, metadata={"moderator_id": moderator_id}, conn=conn)
    return {"id": moderator_id, "full_name": full_name, "phone": phone}


def set_user_status(admin: dict, user_id: int, data: dict, ip_address: str | None = None):
    new_status = require_enum(data, "status", {"active", "suspended"}, "Status")
    reason = optional_str(data, "reason", 500) or ""
    if user_id == admin["id"]:
        raise ValidationError("You cannot suspend your own SuperAdmin account.")

    with get_conn() as conn:
        target = fetch_one("SELECT u.*, r.name AS role FROM users u JOIN roles r ON r.id = u.role_id WHERE u.id = %s FOR UPDATE", (user_id,), conn=conn)
        if not target:
            raise NotFoundError("User not found.")
        if target["role"] == "superadmin":
            raise ValidationError("Cannot modify another SuperAdmin's status here.")
        execute("UPDATE users SET status = %s WHERE id = %s", (new_status, user_id), conn=conn)
        action_type = "suspend_user" if new_status == "suspended" else "reactivate_user"
        record_moderation_action(
            admin["id"], "user", user_id, action_type,
            reason or f"Account set to {new_status}.",
            conn=conn,
        )
        create_notification(user_id, "Account Reactivated" if new_status == "active" else "Account Suspended", "Your account has been reactivated." if new_status == "active" else f"Your account was suspended. {reason}", "system", "/student/profile" if target["role"] == "student" else None, conn=conn)
        log_activity(admin["id"], admin["role"], action_type, "user", user_id, f"Set user #{user_id} ({target['role']}) status to {new_status}.", {"status": new_status}, ip_address=ip_address, conn=conn)
        record_security_event(action_type, "success", admin["id"], "warning" if new_status == "suspended" else "info", ip_address, metadata={"target_user_id": user_id, "role": target["role"]}, conn=conn)

    if new_status == "suspended":
        revoke_all_user_sessions(user_id, reason="account_suspended", ip_address=ip_address)
    return {"id": user_id, "status": new_status}


def adjust_student_points(admin: dict, data: dict, ip_address: str | None = None):
    student_id = require_int(data, "student_id", "Student", min_val=1)
    delta = require_int(data, "points_delta", "Points adjustment", min_val=-10000, max_val=10000)
    if delta == 0:
        raise ValidationError("Points adjustment must be non-zero.")
    reason = require_str(data, "reason", "Reason", min_len=5, max_len=500)
    tx_type = data.get("transaction_type", "admin_adjustment")
    if tx_type not in {"admin_adjustment", "bonus", "refund"}:
        tx_type = "admin_adjustment"

    with get_conn() as conn:
        user = fetch_one("SELECT u.id, r.name AS role FROM users u JOIN roles r ON r.id = u.role_id WHERE u.id = %s", (student_id,), conn=conn)
        if not user or user["role"] != "student":
            raise NotFoundError("Student account not found.")
        profile = fetch_one("SELECT * FROM student_profiles WHERE user_id = %s FOR UPDATE", (student_id,), conn=conn)
        new_balance = int(profile["points_balance"]) + delta
        if new_balance < 0:
            raise ValidationError(f"Cannot deduct {abs(delta)} pts; student only has {profile['points_balance']} pts.")
        new_lifetime = int(profile["lifetime_points_earned"]) + (delta if delta > 0 else 0)
        execute("UPDATE student_profiles SET points_balance = %s, lifetime_points_earned = %s WHERE user_id = %s", (new_balance, new_lifetime, student_id), conn=conn)
        ref = f"TX-ADM-{student_id}-{secrets.token_hex(3).upper()}"
        execute("INSERT INTO points_transactions (student_id, transaction_type, points_delta, balance_after, description, reference_code, created_by) VALUES (%s, %s, %s, %s, %s, %s, %s)", (student_id, tx_type, delta, new_balance, reason, ref, admin["id"]), conn=conn)
        sign = f"+{delta}" if delta > 0 else str(delta)
        create_notification(student_id, f"Points Adjusted ({sign} pts)", f"An administrator adjusted your points balance by {sign} pts. Reason: {reason}", "points", "/student/points", conn=conn)
        log_activity(admin["id"], admin["role"], "points_adjusted", "user", student_id, f"Adjusted student #{student_id} balance by {sign} pts.", {"reason": reason, "reference_code": ref}, ip_address=ip_address, conn=conn)
    return {"student_id": student_id, "points_delta": delta, "new_balance": new_balance, "reference_code": ref}


def list_categories(include_inactive: bool = True):
    where = "" if include_inactive else "WHERE c.is_active = TRUE"
    return fetch_all(
        f"""
        SELECT c.*, (SELECT COUNT(*)::int FROM tasks t WHERE t.category_id = c.id) AS task_count,
               (SELECT COUNT(*)::int FROM tasks t WHERE t.category_id = c.id AND t.status = 'open') AS open_task_count
        FROM task_categories c
        {where}
        ORDER BY c.display_order ASC, c.name ASC
        """
    )


def create_category(admin: dict, data: dict, ip_address: str | None = None):
    name = require_str(data, "name", "Category name", min_len=2, max_len=80)
    slug = slugify(optional_str(data, "slug", 96) or name)
    description = optional_str(data, "description", 500) or ""
    icon = optional_str(data, "icon", 40) or "clipboard-list"
    is_academic = parse_bool(data.get("is_academic"), False)
    min_points = require_int(data, "min_points", "Minimum points", min_val=1, max_val=5000)
    max_points = require_int(data, "max_points", "Maximum points", min_val=min_points, max_val=10000)
    display_order = int(data.get("display_order", 0) or 0)
    with get_conn() as conn:
        row = execute_returning(
            "INSERT INTO task_categories (name, slug, description, icon, is_academic, min_points, max_points, display_order) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *",
            (name, slug, description, icon, is_academic, min_points, max_points, display_order),
            conn=conn,
        )
        log_activity(admin["id"], admin["role"], "category_created", "category", row["id"], f"Created category '{name}'.", ip_address=ip_address, conn=conn)
    return row


def update_category(admin: dict, category_id: int, data: dict, ip_address: str | None = None):
    with get_conn() as conn:
        cat = fetch_one("SELECT * FROM task_categories WHERE id = %s", (category_id,), conn=conn)
        if not cat:
            raise NotFoundError("Category not found.")
        name = optional_str(data, "name", 80) or cat["name"]
        slug = slugify(data["slug"]) if data.get("slug") else cat["slug"]
        description = data.get("description", cat["description"])
        icon = optional_str(data, "icon", 40) or cat["icon"]
        is_academic = parse_bool(data["is_academic"], cat["is_academic"]) if "is_academic" in data else cat["is_academic"]
        is_active = parse_bool(data["is_active"], cat["is_active"]) if "is_active" in data else cat["is_active"]
        min_points = int(data["min_points"]) if data.get("min_points") is not None else cat["min_points"]
        max_points = int(data["max_points"]) if data.get("max_points") is not None else cat["max_points"]
        if min_points < 1 or max_points < min_points:
            raise ValidationError("Maximum points must be >= minimum points (min >= 1).")
        display_order = int(data["display_order"]) if data.get("display_order") is not None else cat["display_order"]
        row = execute_returning(
            "UPDATE task_categories SET name=%s, slug=%s, description=%s, icon=%s, is_academic=%s, min_points=%s, max_points=%s, is_active=%s, display_order=%s WHERE id=%s RETURNING *",
            (name, slug, description, icon, is_academic, min_points, max_points, is_active, display_order, category_id),
            conn=conn,
        )
        log_activity(admin["id"], admin["role"], "category_updated", "category", category_id, f"Updated category '{name}'.", ip_address=ip_address, conn=conn)
    return row


def list_partners(include_inactive: bool = True, decrypt_private: bool = False, actor_user_id: int | None = None):
    where = "" if include_inactive else "WHERE bp.is_active = TRUE"
    rows = fetch_all(
        f"""
        SELECT bp.*,
               (SELECT COUNT(*)::int FROM rewards r WHERE r.partner_id = bp.id) AS reward_count,
               (SELECT COUNT(*)::int FROM rewards r WHERE r.partner_id = bp.id AND r.is_active = TRUE) AS active_reward_count
        FROM business_partners bp
        {where}
        ORDER BY bp.name ASC
        """
    )
    if decrypt_private:
        enc_map = load_encrypted_fields_batch("business_partners", [r["id"] for r in rows if r.get("is_encrypted")], actor_user_id=actor_user_id)
        for r in rows:
            if r.get("is_encrypted"):
                ef = enc_map.get(str(r["id"]), {})
                r["contact_email"] = ef.get("contact_email")
                r["contact_phone"] = ef.get("contact_phone")
                r["address"] = ef.get("address", "")
    else:
        for r in rows:
            r["contact_email"] = None
            r["contact_phone"] = None
            if r.get("address") == "[ENCRYPTED]":
                r["address"] = "Merul Badda, Dhaka"
    return rows


def create_partner(admin: dict, data: dict, ip_address: str | None = None):
    name = require_str(data, "name", "Partner name", min_len=2, max_len=140)
    category = require_str(data, "category", "Business category", min_len=2, max_len=80)
    description = optional_str(data, "description", 1000) or ""
    logo_url = validate_optional_url(data.get("logo_url"), "Logo URL")
    website_url = validate_optional_url(data.get("website_url"), "Website URL")
    contact_email = optional_str(data, "contact_email", 180)
    contact_phone = optional_str(data, "contact_phone", 40)
    address = optional_str(data, "address", 400) or ""
    is_active = parse_bool(data.get("is_active"), True)

    with get_conn() as conn:
        row = execute_returning(
            """
            INSERT INTO business_partners (
                name, category, description, logo_url, website_url,
                contact_email, contact_phone, address, is_active, is_encrypted
            )
            VALUES (%s,%s,%s,%s,%s,NULL,NULL,'[ENCRYPTED]',%s,TRUE)
            RETURNING *
            """,
            (name, category, description, logo_url, website_url, is_active),
            conn=conn,
        )
        store_encrypted_fields(
            "business_partners", row["id"],
            {"contact_email": contact_email, "contact_phone": contact_phone, "address": address},
            metadata={"partner_name": name}, conn=conn,
        )
        log_activity(admin["id"], admin["role"], "partner_created", "partner", row["id"], f"Added business partner '{name}'.", ip_address=ip_address, conn=conn)
    row["contact_email"] = contact_email
    row["contact_phone"] = contact_phone
    row["address"] = address
    return row


def update_partner(admin: dict, partner_id: int, data: dict, ip_address: str | None = None):
    with get_conn() as conn:
        bp = fetch_one("SELECT * FROM business_partners WHERE id = %s", (partner_id,), conn=conn)
        if not bp:
            raise NotFoundError("Business partner not found.")
        cur_enc = load_encrypted_fields("business_partners", partner_id, actor_user_id=admin["id"], conn=conn) if bp.get("is_encrypted") else {}
        name = optional_str(data, "name", 140) or bp["name"]
        category = optional_str(data, "category", 80) or bp["category"]
        description = data.get("description", bp["description"])
        logo_url = validate_optional_url(data["logo_url"], "Logo URL") if "logo_url" in data else bp["logo_url"]
        website_url = validate_optional_url(data["website_url"], "Website URL") if "website_url" in data else bp["website_url"]
        contact_email = data.get("contact_email", cur_enc.get("contact_email"))
        contact_phone = data.get("contact_phone", cur_enc.get("contact_phone"))
        address = data.get("address", cur_enc.get("address", ""))
        is_active = parse_bool(data["is_active"], bp["is_active"]) if "is_active" in data else bp["is_active"]

        row = execute_returning(
            "UPDATE business_partners SET name=%s, category=%s, description=%s, logo_url=%s, website_url=%s, contact_email=NULL, contact_phone=NULL, address='[ENCRYPTED]', is_active=%s, is_encrypted=TRUE WHERE id=%s RETURNING *",
            (name, category, description, logo_url, website_url, is_active, partner_id),
            conn=conn,
        )
        store_encrypted_fields(
            "business_partners", partner_id,
            {"contact_email": contact_email, "contact_phone": contact_phone, "address": address},
            metadata={"partner_name": name}, conn=conn,
        )
        log_activity(admin["id"], admin["role"], "partner_updated", "partner", partner_id, f"Updated business partner '{name}'.", ip_address=ip_address, conn=conn)
    row["contact_email"] = contact_email
    row["contact_phone"] = contact_phone
    row["address"] = address
    return row


def create_reward(admin: dict, data: dict, uploaded_image: dict | None = None, ip_address: str | None = None):
    partner_id = require_int(data, "partner_id", "Partner business", min_val=1)
    name = require_str(data, "name", "Reward name", min_len=3, max_len=160)
    description = require_str(data, "description", "Description", min_len=10, max_len=2000)
    required_points = require_int(data, "required_points", "Required points", min_val=1, max_val=100000)
    total_quantity = require_int(data, "total_quantity", "Total quantity", min_val=1, max_val=100000)
    avail_raw = data.get("available_quantity")
    available_quantity = int(avail_raw) if avail_raw not in (None, "") else total_quantity
    if available_quantity < 0 or available_quantity > total_quantity:
        raise ValidationError("Available quantity must be between 0 and total quantity.")
    expiration_date = parse_optional_date(data.get("expiration_date"), "Expiration date")
    terms = optional_str(data, "terms_and_conditions", 2000) or ""
    image_url = uploaded_image["url"] if uploaded_image else validate_optional_url(data.get("image_url"), "Image URL")
    is_featured = parse_bool(data.get("is_featured"), False)
    is_active = parse_bool(data.get("is_active"), True)

    with get_conn() as conn:
        if not fetch_one("SELECT id FROM business_partners WHERE id = %s", (partner_id,), conn=conn):
            raise ValidationError("Selected partner business does not exist.")
        created = execute_returning(
            "INSERT INTO rewards (partner_id, name, description, image_url, required_points, total_quantity, available_quantity, expiration_date, terms_and_conditions, is_featured, is_active) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
            (partner_id, name, description, image_url, required_points, total_quantity, available_quantity, expiration_date, terms, is_featured, is_active),
            conn=conn,
        )
        log_activity(admin["id"], admin["role"], "reward_created", "reward", created["id"], f"Created reward '{name}' ({required_points} pts).", ip_address=ip_address, conn=conn)
    row = fetch_one(f"{REWARD_BASE_SELECT} WHERE r.id = %s", (created["id"],))
    return serialize_reward(row)


def update_reward(admin: dict, reward_id: int, data: dict, uploaded_image: dict | None = None, ip_address: str | None = None):
    with get_conn() as conn:
        existing = fetch_one("SELECT * FROM rewards WHERE id = %s FOR UPDATE", (reward_id,), conn=conn)
        if not existing:
            raise NotFoundError("Reward not found.")
        partner_id = int(data["partner_id"]) if data.get("partner_id") else existing["partner_id"]
        name = optional_str(data, "name", 160) or existing["name"]
        description = optional_str(data, "description", 2000) or existing["description"]
        required_points = int(data["required_points"]) if data.get("required_points") not in (None, "") else existing["required_points"]
        total_quantity = int(data["total_quantity"]) if data.get("total_quantity") not in (None, "") else existing["total_quantity"]
        available_quantity = int(data["available_quantity"]) if data.get("available_quantity") not in (None, "") else existing["available_quantity"]
        if required_points < 1:
            raise ValidationError("Required points must be at least 1.")
        if total_quantity < 0 or available_quantity < 0 or available_quantity > total_quantity:
            raise ValidationError("Available quantity must be between 0 and total quantity.")
        expiration_date = parse_optional_date(data.get("expiration_date"), "Expiration date") if "expiration_date" in data else existing["expiration_date"]
        terms = data.get("terms_and_conditions", existing["terms_and_conditions"])
        image_url = uploaded_image["url"] if uploaded_image else (validate_optional_url(data.get("image_url"), "Image URL") if "image_url" in data else existing["image_url"])
        is_featured = parse_bool(data["is_featured"], existing["is_featured"]) if "is_featured" in data else existing["is_featured"]
        is_active = parse_bool(data["is_active"], existing["is_active"]) if "is_active" in data else existing["is_active"]

        execute(
            "UPDATE rewards SET partner_id=%s, name=%s, description=%s, image_url=%s, required_points=%s, total_quantity=%s, available_quantity=%s, expiration_date=%s, terms_and_conditions=%s, is_featured=%s, is_active=%s WHERE id=%s",
            (partner_id, name, description, image_url, required_points, total_quantity, available_quantity, expiration_date, terms, is_featured, is_active, reward_id),
            conn=conn,
        )
        log_activity(admin["id"], admin["role"], "reward_updated", "reward", reward_id, f"Updated reward '{name}'.", ip_address=ip_address, conn=conn)
    row = fetch_one(f"{REWARD_BASE_SELECT} WHERE r.id = %s", (reward_id,))
    return serialize_reward(row)


def list_activity_logs(action: str | None, entity_type: str | None, search: str, page: int, page_size: int, offset: int, actor_user_id: int | None = None):
    conditions = []
    params = []
    if action:
        conditions.append("al.action = %s")
        params.append(action)
    if entity_type:
        conditions.append("al.entity_type = %s")
        params.append(entity_type)
    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    raw_rows = fetch_all(
        f"""
        SELECT al.*, u.full_name AS actor_name, u.email AS actor_email
        FROM activity_logs al
        LEFT JOIN users u ON u.id = al.actor_id
        {where_sql}
        ORDER BY al.created_at DESC
        LIMIT 250
        """,
        tuple(params),
    )
    dec_rows = decrypt_activity_logs(raw_rows, actor_user_id=actor_user_id)
    actor_enc = load_encrypted_fields_batch("users", [r["actor_id"] for r in raw_rows if r.get("actor_id")], actor_user_id=actor_user_id)

    q = (search or "").strip().lower()
    items = []
    for r in dec_rows:
        af = actor_enc.get(str(r["actor_id"]), {}) if r.get("actor_id") else {}
        aname = af.get("full_name", r["actor_name"]) or "System"
        if q and not (q in (r["summary"] or "").lower() or q in r["action"].lower() or q in aname.lower()):
            continue
        items.append(
            {
                "id": r["id"],
                "actor_id": r["actor_id"],
                "actor_name": aname,
                "actor_email": af.get("email", r["actor_email"]),
                "actor_role": r["actor_role"],
                "action": r["action"],
                "entity_type": r["entity_type"],
                "entity_id": r["entity_id"],
                "summary": r["summary"],
                "details": r["details"],
                "ip_address": r["ip_address"],
                "created_at": r["created_at"].isoformat(),
            }
        )
    total = len(items)
    return {
        "items": items[offset : offset + page_size],
        "pagination": {
            "page": page, "page_size": page_size, "total": total,
            "total_pages": max(1, (total + page_size - 1) // page_size),
        },
    }


def list_settings():
    return fetch_all(
        """
        SELECT ps.*, u.full_name AS updated_by_name
        FROM platform_settings ps
        LEFT JOIN users u ON u.id = ps.updated_by
        ORDER BY ps.category ASC, ps.setting_key ASC
        """
    )


def update_settings(admin: dict, updates: dict, ip_address: str | None = None):
    if not isinstance(updates, dict) or not updates:
        raise ValidationError("Provide at least one setting to update.")
    with get_conn() as conn:
        for key, value in updates.items():
            row = fetch_one("SELECT * FROM platform_settings WHERE setting_key = %s", (key,), conn=conn)
            if not row:
                continue
            str_val = "true" if value is True else ("false" if value is False else str(value).strip())
            if row["value_type"] == "number":
                try:
                    num = int(str_val)
                    if num < 0:
                        raise ValidationError(f"{key} cannot be negative.")
                except ValueError:
                    raise ValidationError(f"{key} must be a valid integer.")
            if row["value_type"] == "boolean":
                str_val = "true" if str_val.lower() in {"true", "1", "yes", "on"} else "false"
            execute("UPDATE platform_settings SET setting_value = %s, updated_by = %s WHERE setting_key = %s", (str_val, admin["id"], key), conn=conn)
        log_activity(admin["id"], admin["role"], "settings_updated", "setting", None, f"Updated settings: {', '.join(updates.keys())}.", {"keys": list(updates.keys())}, ip_address=ip_address, conn=conn)
        record_security_event("settings_updated", "success", admin["id"], "info", ip_address, metadata={"keys": list(updates.keys())}, conn=conn)
    return list_settings()


def list_contact_messages(actor_user_id: int | None = None):
    rows = fetch_all("SELECT * FROM contact_messages ORDER BY created_at DESC LIMIT 100")
    enc_map = load_encrypted_fields_batch("contact_messages", [r["id"] for r in rows if r.get("is_encrypted")], actor_user_id=actor_user_id)
    out = []
    for r in rows:
        ef = enc_map.get(str(r["id"]), {}) if r.get("is_encrypted") else {}
        out.append(
            {
                "id": r["id"],
                "full_name": ef.get("full_name", r["full_name"]),
                "email": ef.get("email", r["email"]),
                "subject": ef.get("subject", r["subject"]),
                "message": ef.get("message", r["message"]),
                "status": r["status"],
                "created_at": r["created_at"].isoformat(),
            }
        )
    return out
