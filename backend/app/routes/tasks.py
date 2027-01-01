from flask import Blueprint, current_app, g, jsonify, request
from ..auth import get_optional_user, require_auth, require_roles
from ..security.services.secure_storage import save_encrypted_upload
from ..services.task_service import (
    accept_task,
    cancel_task,
    create_task,
    get_task_detail,
    list_tasks,
    release_task,
    report_task,
    submit_completion,
    update_task,
)
from ..validators import parse_pagination

tasks_bp = Blueprint("tasks", __name__, url_prefix="/api/tasks")


def _extract_payload_and_file(file_field: str, subdir: str):
    if request.content_type and "multipart/form-data" in request.content_type:
        data = request.form.to_dict()
        file_obj = request.files.get(file_field)
        saved = None
        if file_obj and file_obj.filename:
            saved = save_encrypted_upload(
                file_obj,
                current_app.config["UPLOAD_FOLDER"],
                subdir,
                current_app.config["ALLOWED_UPLOAD_EXTENSIONS"],
                current_app.config["MAX_UPLOAD_MB"],
                owner_id=g.current_user["id"],
                entity_type="tasks",
            )
        return data, saved
    return request.get_json(silent=True) or {}, None


@tasks_bp.get("")
@require_auth
def browse_tasks():
    page, page_size, offset = parse_pagination(request.args, default_size=12)
    filters = request.args.to_dict()
    # Students browsing the marketplace ONLY see open (approved) tasks
    public_only = g.current_user["role"] == "student"
    return jsonify(list_tasks(filters, page, page_size, offset, public_only=public_only))


@tasks_bp.get("/my-posted")
@require_roles("student")
def my_posted():
    page, page_size, offset = parse_pagination(request.args, default_size=12)
    filters = request.args.to_dict()
    filters["creator_id"] = g.current_user["id"]
    return jsonify(list_tasks(filters, page, page_size, offset, public_only=False))


@tasks_bp.get("/my-accepted")
@require_roles("student")
def my_accepted():
    page, page_size, offset = parse_pagination(request.args, default_size=12)
    filters = request.args.to_dict()
    filters["assignee_id"] = g.current_user["id"]
    return jsonify(list_tasks(filters, page, page_size, offset, public_only=False))


@tasks_bp.get("/<int:task_id>")
def task_detail(task_id: int):
    viewer = get_optional_user()
    return jsonify({"task": get_task_detail(task_id, viewer=viewer)})


@tasks_bp.post("")
@require_roles("student")
def create():
    data, attachment = _extract_payload_and_file("attachment", "tasks")
    task = create_task(g.current_user, data, attachment=attachment, ip_address=request.remote_addr)
    return jsonify({"task": task, "message": "Task submitted and is pending moderator approval."}), 201


@tasks_bp.put("/<int:task_id>")
@require_auth
def update(task_id: int):
    data, attachment = _extract_payload_and_file("attachment", "tasks")
    task = update_task(g.current_user, task_id, data, attachment=attachment, ip_address=request.remote_addr)
    return jsonify({"task": task, "message": "Task updated successfully."})


@tasks_bp.post("/<int:task_id>/cancel")
@require_auth
def cancel(task_id: int):
    data = request.get_json(silent=True) or {}
    reason = str(data.get("reason", "")).strip()[:500]
    task = cancel_task(g.current_user, task_id, reason=reason, ip_address=request.remote_addr)
    return jsonify({"task": task, "message": "Task cancelled."})


@tasks_bp.post("/<int:task_id>/accept")
@require_roles("student")
def accept(task_id: int):
    task = accept_task(g.current_user, task_id, ip_address=request.remote_addr)
    return jsonify({"task": task, "message": "Task accepted! It is now In Progress."})


@tasks_bp.post("/<int:task_id>/release")
@require_roles("student")
def release(task_id: int):
    task = release_task(g.current_user, task_id, ip_address=request.remote_addr)
    return jsonify({"task": task, "message": "Task released back to the open marketplace."})


@tasks_bp.post("/<int:task_id>/submit")
@require_roles("student")
def submit(task_id: int):
    data, evidence = _extract_payload_and_file("evidence", "submissions")
    task = submit_completion(g.current_user, task_id, data, evidence_file=evidence, ip_address=request.remote_addr)
    return jsonify({"task": task, "message": "Completion proof submitted for moderator verification."})


@tasks_bp.post("/<int:task_id>/report")
@require_roles("student")
def report(task_id: int):
    data = request.get_json(silent=True) or {}
    rep = report_task(g.current_user, task_id, data, ip_address=request.remote_addr)
    return jsonify({"report": rep, "message": "Report submitted. Moderators will review this task."}), 201
