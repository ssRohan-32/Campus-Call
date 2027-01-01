from flask import Blueprint, current_app, g, jsonify, request
from ..auth import require_roles
from ..db import execute
from ..services.admin_service import (
    adjust_student_points,
    create_category,
    create_moderator,
    create_partner,
    create_reward,
    get_admin_dashboard,
    list_activity_logs,
    list_categories,
    list_contact_messages,
    list_partners,
    list_settings,
    list_users_by_role,
    set_user_status,
    update_category,
    update_moderator,
    update_partner,
    update_reward,
    update_settings,
)
from ..services.reward_service import list_points_transactions, list_rewards
from ..services.task_service import list_tasks
from ..validators import parse_pagination, save_uploaded_file

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


def _extract_reward_payload():
    if request.content_type and "multipart/form-data" in request.content_type:
        data = request.form.to_dict()
        file_obj = request.files.get("image")
        saved = None
        if file_obj and file_obj.filename:
            saved = save_uploaded_file(
                file_obj,
                current_app.config["UPLOAD_FOLDER"],
                "rewards",
                current_app.config["ALLOWED_IMAGE_EXTENSIONS"],
                current_app.config["MAX_UPLOAD_MB"],
            )
        return data, saved
    return request.get_json(silent=True) or {}, None


@admin_bp.get("/dashboard")
@require_roles("superadmin")
def dashboard():
    return jsonify(get_admin_dashboard(actor_user_id=g.current_user["id"]))


@admin_bp.get("/students")
@require_roles("superadmin")
def students():
    page, page_size, offset = parse_pagination(request.args, default_size=15)
    return jsonify(
        list_users_by_role(
            "student",
            request.args.get("search", ""),
            request.args.get("status"),
            page,
            page_size,
            offset,
            actor_user_id=g.current_user["id"],
        )
    )


@admin_bp.get("/moderators")
@require_roles("superadmin")
def moderators():
    page, page_size, offset = parse_pagination(request.args, default_size=15)
    return jsonify(
        list_users_by_role(
            "moderator",
            request.args.get("search", ""),
            request.args.get("status"),
            page,
            page_size,
            offset,
            actor_user_id=g.current_user["id"],
        )
    )


@admin_bp.post("/moderators")
@require_roles("superadmin")
def add_moderator():
    data = request.get_json(silent=True) or {}
    mod = create_moderator(g.current_user, data, ip_address=request.remote_addr)
    return jsonify({"moderator": mod, "message": "Moderator account created."}), 201


@admin_bp.put("/moderators/<int:moderator_id>")
@require_roles("superadmin")
def edit_moderator(moderator_id: int):
    data = request.get_json(silent=True) or {}
    mod = update_moderator(g.current_user, moderator_id, data, ip_address=request.remote_addr)
    return jsonify({"moderator": mod, "message": "Moderator account updated."})


@admin_bp.put("/users/<int:user_id>/status")
@require_roles("superadmin")
def user_status(user_id: int):
    data = request.get_json(silent=True) or {}
    result = set_user_status(g.current_user, user_id, data, ip_address=request.remote_addr)
    return jsonify({"user": result, "message": f"User status updated to {result['status']}."})


@admin_bp.get("/tasks")
@require_roles("superadmin")
def admin_tasks():
    page, page_size, offset = parse_pagination(request.args, default_size=15)
    return jsonify(list_tasks(request.args.to_dict(), page, page_size, offset, public_only=False))


@admin_bp.put("/tasks/<int:task_id>/featured")
@require_roles("superadmin")
def toggle_featured_task(task_id: int):
    data = request.get_json(silent=True) or {}
    is_featured = bool(data.get("is_featured", False))
    execute("UPDATE tasks SET is_featured = %s WHERE id = %s", (is_featured, task_id))
    return jsonify({"task_id": task_id, "is_featured": is_featured})


# Categories
@admin_bp.get("/categories")
@require_roles("superadmin")
def get_categories():
    return jsonify({"items": list_categories(include_inactive=True)})


@admin_bp.post("/categories")
@require_roles("superadmin")
def add_category():
    data = request.get_json(silent=True) or {}
    cat = create_category(g.current_user, data, ip_address=request.remote_addr)
    return jsonify({"category": cat, "message": "Category created."}), 201


@admin_bp.put("/categories/<int:category_id>")
@require_roles("superadmin")
def edit_category(category_id: int):
    data = request.get_json(silent=True) or {}
    cat = update_category(g.current_user, category_id, data, ip_address=request.remote_addr)
    return jsonify({"category": cat, "message": "Category updated."})


# Partners
@admin_bp.get("/partners")
@require_roles("superadmin")
def get_partners():
    return jsonify({"items": list_partners(include_inactive=True, decrypt_private=True, actor_user_id=g.current_user["id"])})


@admin_bp.post("/partners")
@require_roles("superadmin")
def add_partner():
    data = request.get_json(silent=True) or {}
    partner = create_partner(g.current_user, data, ip_address=request.remote_addr)
    return jsonify({"partner": partner, "message": "Business partner added."}), 201


@admin_bp.put("/partners/<int:partner_id>")
@require_roles("superadmin")
def edit_partner(partner_id: int):
    data = request.get_json(silent=True) or {}
    partner = update_partner(g.current_user, partner_id, data, ip_address=request.remote_addr)
    return jsonify({"partner": partner, "message": "Business partner updated."})


# Rewards
@admin_bp.get("/rewards")
@require_roles("superadmin")
def get_admin_rewards():
    page, page_size, offset = parse_pagination(request.args, default_size=15)
    return jsonify(list_rewards(request.args.to_dict(), page, page_size, offset, public_only=False))


@admin_bp.post("/rewards")
@require_roles("superadmin")
def add_reward():
    data, image = _extract_reward_payload()
    reward = create_reward(g.current_user, data, uploaded_image=image, ip_address=request.remote_addr)
    return jsonify({"reward": reward, "message": "Reward created."}), 201


@admin_bp.put("/rewards/<int:reward_id>")
@require_roles("superadmin")
def edit_reward(reward_id: int):
    data, image = _extract_reward_payload()
    reward = update_reward(g.current_user, reward_id, data, uploaded_image=image, ip_address=request.remote_addr)
    return jsonify({"reward": reward, "message": "Reward updated."})


# Points
@admin_bp.get("/points/transactions")
@require_roles("superadmin")
def all_points_transactions():
    page, page_size, offset = parse_pagination(request.args, default_size=20)
    return jsonify(
        list_points_transactions(
            student_id=int(request.args["student_id"]) if request.args.get("student_id", "").isdigit() else None,
            tx_type=request.args.get("type"),
            search=request.args.get("search", ""),
            page=page,
            page_size=page_size,
            offset=offset,
        )
    )


@admin_bp.post("/points/adjust")
@require_roles("superadmin")
def adjust_points():
    data = request.get_json(silent=True) or {}
    result = adjust_student_points(g.current_user, data, ip_address=request.remote_addr)
    return jsonify({**result, "message": "Student points balance updated."})


# Activity Logs
@admin_bp.get("/activity-logs")
@require_roles("superadmin")
def activity_logs():
    page, page_size, offset = parse_pagination(request.args, default_size=25)
    return jsonify(
        list_activity_logs(
            action=request.args.get("action") or None,
            entity_type=request.args.get("entity_type") or None,
            search=request.args.get("search", ""),
            page=page,
            page_size=page_size,
            offset=offset,
            actor_user_id=g.current_user["id"],
        )
    )


# Platform Settings
@admin_bp.get("/settings")
@require_roles("superadmin")
def get_settings():
    return jsonify({"items": list_settings()})


@admin_bp.put("/settings")
@require_roles("superadmin")
def edit_settings():
    data = request.get_json(silent=True) or {}
    updates = data.get("settings") if "settings" in data else data
    items = update_settings(g.current_user, updates, ip_address=request.remote_addr)
    return jsonify({"items": items, "message": "Platform settings saved."})


# Contact Messages
@admin_bp.get("/messages")
@require_roles("superadmin")
def contact_messages():
    return jsonify({"items": list_contact_messages(actor_user_id=g.current_user["id"])})


@admin_bp.put("/messages/<int:message_id>/status")
@require_roles("superadmin")
def update_message_status(message_id: int):
    data = request.get_json(silent=True) or {}
    st = data.get("status", "reviewed")
    if st not in {"new", "reviewed", "archived"}:
        st = "reviewed"
    execute("UPDATE contact_messages SET status = %s WHERE id = %s", (st, message_id))
    return jsonify({"id": message_id, "status": st})
