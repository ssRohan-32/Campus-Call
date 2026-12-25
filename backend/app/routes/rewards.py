from flask import Blueprint, g, jsonify, request
from ..auth import require_auth, require_roles
from ..services.reward_service import (
    get_points_summary,
    get_reward_detail,
    list_my_redemptions,
    list_points_transactions,
    list_rewards,
    redeem_reward,
)
from ..validators import parse_pagination

rewards_bp = Blueprint("rewards", __name__, url_prefix="/api")


@rewards_bp.get("/rewards")
def get_rewards():
    page, page_size, offset = parse_pagination(request.args, default_size=12)
    return jsonify(list_rewards(request.args.to_dict(), page, page_size, offset, public_only=True))


@rewards_bp.get("/rewards/my-redemptions")
@require_roles("student")
def my_redemptions():
    page, page_size, offset = parse_pagination(request.args, default_size=12)
    return jsonify(list_my_redemptions(g.current_user["id"], page, page_size, offset))


@rewards_bp.get("/rewards/<int:reward_id>")
def reward_detail(reward_id: int):
    return jsonify({"reward": get_reward_detail(reward_id)})


@rewards_bp.post("/rewards/<int:reward_id>/redeem")
@require_roles("student")
def redeem(reward_id: int):
    result = redeem_reward(g.current_user, reward_id, ip_address=request.remote_addr)
    return jsonify({**result, "message": "Reward redeemed successfully!"}), 201


@rewards_bp.get("/points/summary")
@require_roles("student")
def points_summary():
    return jsonify({"summary": get_points_summary(g.current_user["id"])})


@rewards_bp.get("/points/history")
@require_auth
def points_history():
    page, page_size, offset = parse_pagination(request.args, default_size=15)
    student_id = g.current_user["id"] if g.current_user["role"] == "student" else (
        int(request.args["student_id"]) if request.args.get("student_id", "").isdigit() else None
    )
    return jsonify(
        list_points_transactions(
            student_id=student_id,
            tx_type=request.args.get("type"),
            search=request.args.get("search", ""),
            page=page,
            page_size=page_size,
            offset=offset,
        )
    )
