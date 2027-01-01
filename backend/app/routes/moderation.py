from flask import Blueprint, g, jsonify, request
from ..auth import require_roles
from ..services.moderation_service import (
    approve_task,
    flag_task,
    get_moderator_dashboard,
    list_moderation_history,
    list_reports,
    list_submissions,
    reject_submission,
    reject_task,
    resolve_report,
    verify_submission,
)
from ..services.task_service import cancel_task, list_tasks
from ..validators import parse_pagination

moderation_bp = Blueprint("moderation", __name__, url_prefix="/api/moderation")


@moderation_bp.get("/dashboard")
@require_roles("moderator", "superadmin")
def dashboard():
    return jsonify(get_moderator_dashboard(actor_user_id=g.current_user["id"]))


@moderation_bp.get("/tasks")
@require_roles("moderator", "superadmin")
def mod_tasks():
    page, page_size, offset = parse_pagination(request.args, default_size=12)
    return jsonify(
        list_tasks(
            request.args.to_dict(), page, page_size, offset,
            public_only=False, actor_user_id=g.current_user["id"], include_private_ids=True,
        )
    )


@moderation_bp.get("/tasks/pending")
@require_roles("moderator", "superadmin")
def pending_tasks():
    page, page_size, offset = parse_pagination(request.args, default_size=12)
    filters = request.args.to_dict()
    filters["status"] = "pending_approval"
    return jsonify(
        list_tasks(
            filters, page, page_size, offset,
            public_only=False, actor_user_id=g.current_user["id"], include_private_ids=True,
        )
    )


@moderation_bp.post("/tasks/<int:task_id>/approve")
@require_roles("moderator", "superadmin")
def approve(task_id: int):
    data = request.get_json(silent=True) or {}
    notes = str(data.get("notes", "")).strip()[:500]
    task = approve_task(g.current_user, task_id, notes=notes, ip_address=request.remote_addr)
    return jsonify({"task": task, "message": "Task approved and published to the marketplace."})


@moderation_bp.post("/tasks/<int:task_id>/reject")
@require_roles("moderator", "superadmin")
def reject(task_id: int):
    data = request.get_json(silent=True) or {}
    task = reject_task(g.current_user, task_id, data, ip_address=request.remote_addr)
    return jsonify({"task": task, "message": "Task rejected with feedback sent to the creator."})


@moderation_bp.post("/tasks/<int:task_id>/flag")
@require_roles("moderator", "superadmin")
def flag(task_id: int):
    data = request.get_json(silent=True) or {}
    task = flag_task(g.current_user, task_id, data, ip_address=request.remote_addr)
    return jsonify({"task": task, "message": "Task flag status updated."})


@moderation_bp.post("/tasks/<int:task_id>/remove")
@require_roles("moderator", "superadmin")
def remove(task_id: int):
    data = request.get_json(silent=True) or {}
    reason = str(data.get("reason", "")).strip()[:500]
    task = cancel_task(g.current_user, task_id, reason=reason, ip_address=request.remote_addr)
    return jsonify({"task": task, "message": "Task removed from platform."})


@moderation_bp.get("/submissions")
@require_roles("moderator", "superadmin")
def submissions():
    page, page_size, offset = parse_pagination(request.args, default_size=12)
    return jsonify(
        list_submissions(
            status_filter=request.args.get("status"),
            search=request.args.get("search", ""),
            page=page,
            page_size=page_size,
            offset=offset,
            actor_user_id=g.current_user["id"],
        )
    )


@moderation_bp.post("/submissions/<int:submission_id>/verify")
@require_roles("moderator", "superadmin")
def verify(submission_id: int):
    data = request.get_json(silent=True) or {}
    notes = str(data.get("review_notes", "")).strip()[:500]
    result = verify_submission(g.current_user, submission_id, notes=notes, ip_address=request.remote_addr)
    return jsonify({**result, "message": f"Task verified and {result['points_awarded']} points credited!"})


@moderation_bp.post("/submissions/<int:submission_id>/reject")
@require_roles("moderator", "superadmin")
def reject_sub(submission_id: int):
    data = request.get_json(silent=True) or {}
    result = reject_submission(g.current_user, submission_id, data, ip_address=request.remote_addr)
    return jsonify({**result, "message": "Submission rejected and returned for revision."})


@moderation_bp.get("/reports")
@require_roles("moderator", "superadmin")
def reports():
    page, page_size, offset = parse_pagination(request.args, default_size=12)
    return jsonify(
        list_reports(
            status_filter=request.args.get("status"),
            search=request.args.get("search", ""),
            page=page,
            page_size=page_size,
            offset=offset,
            actor_user_id=g.current_user["id"],
        )
    )


@moderation_bp.post("/reports/<int:report_id>/resolve")
@require_roles("moderator", "superadmin")
def resolve(report_id: int):
    data = request.get_json(silent=True) or {}
    result = resolve_report(g.current_user, report_id, data, ip_address=request.remote_addr)
    return jsonify({"report": result, "message": "Report updated successfully."})


@moderation_bp.get("/history")
@require_roles("moderator", "superadmin")
def history():
    page, page_size, offset = parse_pagination(request.args, default_size=15)
    return jsonify(
        list_moderation_history(
            action_type=request.args.get("action_type") or None,
            search=request.args.get("search", ""),
            page=page,
            page_size=page_size,
            offset=offset,
            actor_user_id=g.current_user["id"],
        )
    )
