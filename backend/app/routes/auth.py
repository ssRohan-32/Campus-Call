from flask import Blueprint, g, jsonify, request
from ..auth import require_auth
from ..services.auth_service import change_password, login_user, register_student, serialize_user, update_profile

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/register")
def register():
    data = request.get_json(silent=True) or {}
    result = register_student(data, ip_address=request.remote_addr)
    return jsonify(result), 201


@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    result = login_user(data, ip_address=request.remote_addr)
    return jsonify(result), 200


@auth_bp.post("/logout")
def logout():
    resp = jsonify({"message": "Logged out successfully."})
    resp.delete_cookie("campuscall_token")
    return resp, 200


@auth_bp.get("/me")
@require_auth
def me():
    return jsonify({"user": serialize_user(g.current_user)}), 200


@auth_bp.put("/profile")
@require_auth
def edit_profile():
    data = request.get_json(silent=True) or {}
    user = update_profile(g.current_user, data, ip_address=request.remote_addr)
    return jsonify({"user": user, "message": "Profile updated successfully."}), 200


@auth_bp.put("/password")
@require_auth
def edit_password():
    data = request.get_json(silent=True) or {}
    result = change_password(g.current_user, data, ip_address=request.remote_addr)
    return jsonify(result), 200
