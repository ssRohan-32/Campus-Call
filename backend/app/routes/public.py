from flask import Blueprint, jsonify, request
from ..db import execute, execute_returning, fetch_all, fetch_one, get_conn
from ..security.services.secure_storage import store_encrypted_fields
from ..services.admin_service import list_categories, list_partners
from ..services.reward_service import list_rewards
from ..services.task_service import list_tasks
from ..validators import require_str, validate_email

public_bp = Blueprint("public", __name__, url_prefix="/api/public")


@public_bp.get("/home")
def home_summary():
    stats = fetch_one(
        """
        SELECT
            (SELECT COUNT(*) FROM users u JOIN roles r ON r.id = u.role_id WHERE r.name = 'student') AS total_students,
            (SELECT COUNT(*) FROM tasks WHERE status = 'open') AS open_tasks,
            (SELECT COUNT(*) FROM tasks WHERE status = 'completed') AS completed_tasks,
            (SELECT COUNT(*) FROM business_partners WHERE is_active = TRUE) AS partner_count,
            (SELECT COUNT(*) FROM rewards WHERE is_active = TRUE AND available_quantity > 0) AS active_rewards,
            (SELECT COALESCE(SUM(points_delta), 0) FROM points_transactions WHERE transaction_type = 'task_reward') AS total_points_awarded
        """
    )
    featured_tasks = list_tasks({"featured": "true", "sort": "newest"}, 1, 6, 0, public_only=True)["items"]
    if len(featured_tasks) < 3:
        featured_tasks = list_tasks({"sort": "newest"}, 1, 6, 0, public_only=True)["items"]

    featured_rewards = list_rewards({"featured": "true", "in_stock": "true"}, 1, 4, 0, public_only=True)["items"]
    if len(featured_rewards) < 4:
        featured_rewards = list_rewards({"in_stock": "true"}, 1, 4, 0, public_only=True)["items"]

    categories = list_categories(include_inactive=False)
    partners = fetch_all(
        "SELECT id, name, category, description, logo_url, address FROM business_partners WHERE is_active = TRUE ORDER BY name ASC LIMIT 8"
    )
    return jsonify(
        {
            "stats": {k: int(v or 0) for k, v in stats.items()},
            "featured_tasks": featured_tasks,
            "featured_rewards": featured_rewards,
            "categories": categories,
            "partners": partners,
        }
    )


@public_bp.get("/categories")
def public_categories():
    return jsonify({"items": list_categories(include_inactive=False)})


@public_bp.get("/partners")
def public_partners():
    return jsonify({"items": list_partners(include_inactive=False)})


@public_bp.get("/tasks")
def public_tasks():
    try:
        page = max(1, int(request.args.get("page", 1)))
        page_size = max(1, min(24, int(request.args.get("page_size", 9))))
    except ValueError:
        page, page_size = 1, 9
    offset = (page - 1) * page_size
    return jsonify(list_tasks(request.args.to_dict(), page, page_size, offset, public_only=True))


@public_bp.get("/rewards")
def public_rewards():
    try:
        page = max(1, int(request.args.get("page", 1)))
        page_size = max(1, min(24, int(request.args.get("page_size", 12))))
    except ValueError:
        page, page_size = 1, 12
    offset = (page - 1) * page_size
    return jsonify(list_rewards(request.args.to_dict(), page, page_size, offset, public_only=True))


@public_bp.post("/contact")
def submit_contact():
    data = request.get_json(silent=True) or {}
    full_name = require_str(data, "full_name", "Full name", min_len=2, max_len=120)
    email = validate_email(require_str(data, "email", "Email"))
    subject = require_str(data, "subject", "Subject", min_len=3, max_len=180)
    message = require_str(data, "message", "Message", min_len=10, max_len=3000)

    with get_conn() as conn:
        row = execute_returning(
            """
            INSERT INTO contact_messages (full_name, email, subject, message, is_encrypted)
            VALUES ('[ENCRYPTED]', 'pending@encrypted.local', '[ENCRYPTED]', '[ENCRYPTED]', TRUE)
            RETURNING id, created_at
            """,
            conn=conn,
        )
        execute(
            "UPDATE contact_messages SET email = %s WHERE id = %s",
            (f"enc_{row['id']}@encrypted.local", row["id"]),
            conn=conn,
        )
        store_encrypted_fields(
            "contact_messages",
            row["id"],
            {"full_name": full_name, "email": email, "subject": subject, "message": message},
            metadata={"channel": "public_contact"},
            conn=conn,
        )
    return jsonify(
        {
            "id": row["id"],
            "message": "Thank you for reaching out! Our CampusCall team will respond shortly.",
            "created_at": row["created_at"].isoformat(),
        }
    ), 201
