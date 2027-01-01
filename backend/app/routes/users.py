from flask import Blueprint, g, jsonify, request
from ..auth import require_auth, require_roles
from ..db import fetch_all, fetch_one
from ..services.notification_service import (
    decrypt_activity_logs,
    decrypt_notifications,
    mark_notifications_read,
)
from ..services.reward_service import list_rewards
from ..services.task_service import list_tasks
from ..validators import parse_pagination

users_bp = Blueprint("users", __name__, url_prefix="/api/users")


@users_bp.get("/dashboard")
@require_roles("student")
def student_dashboard():
    user_id = g.current_user["id"]
    profile = fetch_one(
        """
        SELECT points_balance, lifetime_points_earned, total_points_redeemed,
               tasks_completed_count, tasks_posted_count
        FROM student_profiles
        WHERE user_id = %s
        """,
        (user_id,),
    )
    task_counts = fetch_one(
        """
        SELECT
            (SELECT COUNT(*) FROM task_assignments WHERE student_id = %s AND status IN ('active', 'submitted')) AS active_accepted,
            (SELECT COUNT(*) FROM tasks WHERE creator_id = %s AND status = 'pending_approval') AS pending_approvals,
            (SELECT COUNT(*) FROM tasks WHERE creator_id = %s AND status = 'open') AS open_posted,
            (SELECT COUNT(*) FROM task_assignments WHERE student_id = %s AND status = 'completed') AS completed_by_me,
            (SELECT COUNT(*) FROM notifications WHERE user_id = %s AND is_read = FALSE) AS unread_notifications
        """,
        (user_id, user_id, user_id, user_id, user_id),
    )
    recommended = list_tasks(
        {"exclude_creator_id": user_id, "sort": "points_desc"}, 1, 4, 0, public_only=True
    )["items"]
    available_rewards = list_rewards({"in_stock": "true"}, 1, 4, 0, public_only=True)["items"]
    recent_activities = decrypt_activity_logs(
        fetch_all(
            """
            SELECT id, action, entity_type, entity_id, summary, is_encrypted, created_at
            FROM activity_logs
            WHERE actor_id = %s
            ORDER BY created_at DESC
            LIMIT 8
            """,
            (user_id,),
        ),
        actor_user_id=user_id,
    )
    recent_tx = fetch_all(
        """
        SELECT id, transaction_type, points_delta, balance_after, description, reference_code, created_at
        FROM points_transactions
        WHERE student_id = %s
        ORDER BY created_at DESC
        LIMIT 5
        """,
        (user_id,),
    )

    return jsonify(
        {
            "points": {k: int(v or 0) for k, v in profile.items()},
            "counts": {k: int(v or 0) for k, v in task_counts.items()},
            "recommended_tasks": recommended,
            "available_rewards": available_rewards,
            "recent_activities": [
                {
                    "id": a["id"],
                    "action": a["action"],
                    "entity_type": a["entity_type"],
                    "entity_id": a["entity_id"],
                    "summary": a["summary"],
                    "created_at": a["created_at"].isoformat(),
                }
                for a in recent_activities
            ],
            "recent_transactions": [
                {
                    "id": t["id"],
                    "transaction_type": t["transaction_type"],
                    "points_delta": int(t["points_delta"]),
                    "balance_after": int(t["balance_after"]),
                    "description": t["description"],
                    "reference_code": t["reference_code"],
                    "created_at": t["created_at"].isoformat(),
                }
                for t in recent_tx
            ],
        }
    )


@users_bp.get("/notifications")
@require_auth
def get_notifications():
    user_id = g.current_user["id"]
    page, page_size, offset = parse_pagination(request.args, default_size=20)
    unread_only = request.args.get("unread_only") == "true"

    where_sql = "WHERE user_id = %s" + (" AND is_read = FALSE" if unread_only else "")
    total = fetch_one(f"SELECT COUNT(*) AS total FROM notifications {where_sql}", (user_id,))["total"]
    unread_count = fetch_one(
        "SELECT COUNT(*) AS cnt FROM notifications WHERE user_id = %s AND is_read = FALSE",
        (user_id,),
    )["cnt"]
    rows = decrypt_notifications(
        fetch_all(
            f"""
            SELECT id, title, message, type, link_url, is_read, is_encrypted, created_at
            FROM notifications
            {where_sql}
            ORDER BY created_at DESC
            LIMIT %s OFFSET %s
            """,
            (user_id, page_size, offset),
        ),
        actor_user_id=user_id,
    )
    return jsonify(
        {
            "items": [
                {
                    "id": r["id"],
                    "title": r["title"],
                    "message": r["message"],
                    "type": r["type"],
                    "link_url": r["link_url"],
                    "is_read": bool(r["is_read"]),
                    "created_at": r["created_at"].isoformat(),
                }
                for r in rows
            ],
            "unread_count": int(unread_count),
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": int(total),
                "total_pages": max(1, (int(total) + page_size - 1) // page_size),
            },
        }
    )


@users_bp.get("/notifications/unread-count")
@require_auth
def unread_count():
    cnt = fetch_one(
        "SELECT COUNT(*) AS cnt FROM notifications WHERE user_id = %s AND is_read = FALSE",
        (g.current_user["id"],),
    )["cnt"]
    return jsonify({"unread_count": int(cnt)})


@users_bp.post("/notifications/<int:notification_id>/read")
@require_auth
def mark_one_read(notification_id: int):
    mark_notifications_read(g.current_user["id"], notification_id)
    return jsonify({"message": "Notification marked as read."})


@users_bp.post("/notifications/read-all")
@require_auth
def mark_all_read():
    mark_notifications_read(g.current_user["id"], None)
    return jsonify({"message": "All notifications marked as read."})
