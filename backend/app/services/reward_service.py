import secrets
from datetime import date

from ..db import execute, execute_returning, fetch_all, fetch_one, get_conn
from ..errors import ConflictError, ForbiddenError, NotFoundError, ValidationError
from ..security.services.secure_storage import load_encrypted_fields_batch
from .notification_service import create_notification, get_bool_setting, log_activity


def serialize_reward(row: dict) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "description": row["description"],
        "image_url": row.get("image_url"),
        "required_points": int(row["required_points"]),
        "total_quantity": int(row["total_quantity"]),
        "available_quantity": int(row["available_quantity"]),
        "expiration_date": row["expiration_date"].isoformat() if row.get("expiration_date") else None,
        "terms_and_conditions": row.get("terms_and_conditions") or "",
        "is_featured": bool(row.get("is_featured")),
        "is_active": bool(row.get("is_active")),
        "created_at": row["created_at"].isoformat() if row.get("created_at") else None,
        "partner": {
            "id": row["partner_id"],
            "name": row.get("partner_name"),
            "category": row.get("partner_category"),
            "logo_url": row.get("partner_logo_url"),
            "address": row.get("partner_address") if row.get("partner_address") != "[ENCRYPTED]" else "Merul Badda, Dhaka",
            "website_url": row.get("partner_website_url"),
        },
    }


REWARD_BASE_SELECT = """
    SELECT
        r.*,
        bp.name AS partner_name,
        bp.category AS partner_category,
        bp.logo_url AS partner_logo_url,
        bp.address AS partner_address,
        bp.website_url AS partner_website_url
    FROM rewards r
    JOIN business_partners bp ON bp.id = r.partner_id
"""


def list_rewards(filters: dict, page: int, page_size: int, offset: int, public_only: bool = True):
    conditions = []
    params = []
    if public_only:
        conditions.append("r.is_active = TRUE AND bp.is_active = TRUE")
        conditions.append("(r.expiration_date IS NULL OR r.expiration_date >= CURRENT_DATE)")
    elif filters.get("is_active") in {"true", "false"}:
        conditions.append("r.is_active = %s")
        params.append(filters["is_active"] == "true")

    if filters.get("partner_id"):
        try:
            conditions.append("r.partner_id = %s")
            params.append(int(filters["partner_id"]))
        except ValueError:
            pass

    if filters.get("partner_category"):
        conditions.append("bp.category = %s")
        params.append(filters["partner_category"])

    if filters.get("in_stock") == "true":
        conditions.append("r.available_quantity > 0")

    if filters.get("featured") == "true":
        conditions.append("r.is_featured = TRUE")

    if filters.get("max_points"):
        try:
            conditions.append("r.required_points <= %s")
            params.append(int(filters["max_points"]))
        except ValueError:
            pass

    search = (filters.get("search") or "").strip()
    if search:
        like = f"%{search}%"
        conditions.append("(r.name ILIKE %s OR r.description ILIKE %s OR bp.name ILIKE %s)")
        params.extend([like, like, like])

    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    sort_map = {
        "featured": "r.is_featured DESC, r.required_points ASC",
        "points_asc": "r.required_points ASC",
        "points_desc": "r.required_points DESC",
        "newest": "r.created_at DESC",
        "expiring_soon": "r.expiration_date ASC NULLS LAST",
    }
    order_sql = sort_map.get(filters.get("sort") or "featured", "r.is_featured DESC, r.required_points ASC")

    total = fetch_one(
        f"SELECT COUNT(*) AS total FROM rewards r JOIN business_partners bp ON bp.id = r.partner_id {where_sql}",
        tuple(params),
    )["total"]

    rows = fetch_all(
        f"{REWARD_BASE_SELECT} {where_sql} ORDER BY {order_sql} LIMIT %s OFFSET %s",
        tuple(params) + (page_size, offset),
    )

    return {
        "items": [serialize_reward(r) for r in rows],
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total": int(total),
            "total_pages": max(1, (int(total) + page_size - 1) // page_size),
        },
    }


def get_reward_detail(reward_id: int, include_inactive: bool = False):
    row = fetch_one(f"{REWARD_BASE_SELECT} WHERE r.id = %s", (reward_id,))
    if not row:
        raise NotFoundError("Reward not found.")
    if not include_inactive and not row["is_active"]:
        raise NotFoundError("This reward is no longer available.")
    return serialize_reward(row)


def _generate_unique_redemption_code(conn) -> str:
    for _ in range(10):
        part1 = secrets.token_hex(2).upper()
        part2 = secrets.token_hex(2).upper()
        code = f"CC-{part1}-{part2}"
        exists = fetch_one(
            "SELECT 1 FROM reward_redemptions WHERE redemption_code = %s",
            (code,),
            conn=conn,
        )
        if not exists:
            return code
    return f"CC-{secrets.token_hex(4).upper()}"


def redeem_reward(user: dict, reward_id: int, ip_address: str | None = None):
    if user["role"] != "student":
        raise ForbiddenError("Only students can redeem rewards.")

    if not get_bool_setting("allow_reward_redemptions", True):
        raise ForbiddenError("Reward redemptions are temporarily paused.")

    with get_conn() as conn:
        # Lock both reward and student profile in a consistent order to avoid races/deadlocks
        reward = fetch_one(
            """
            SELECT r.*, bp.name AS partner_name, bp.is_active AS partner_active
            FROM rewards r
            JOIN business_partners bp ON bp.id = r.partner_id
            WHERE r.id = %s
            FOR UPDATE OF r
            """,
            (reward_id,),
            conn=conn,
        )
        if not reward:
            raise NotFoundError("Reward not found.")
        if not reward["is_active"] or not reward["partner_active"]:
            raise ConflictError("This reward offer is currently inactive.")
        if reward["expiration_date"] and reward["expiration_date"] < date.today():
            raise ConflictError("This reward offer has expired.")
        if int(reward["available_quantity"]) <= 0:
            raise ConflictError("This reward is currently out of stock.")

        profile = fetch_one(
            "SELECT * FROM student_profiles WHERE user_id = %s FOR UPDATE",
            (user["id"],),
            conn=conn,
        )
        if not profile:
            raise NotFoundError("Student profile not found.")

        cost = int(reward["required_points"])
        balance = int(profile["points_balance"])
        if balance < cost:
            raise ValidationError(
                f"Insufficient points. You need {cost} pts, but your available balance is {balance} pts."
            )

        new_balance = balance - cost
        new_total_redeemed = int(profile["total_points_redeemed"]) + cost
        new_qty = int(reward["available_quantity"]) - 1
        redemption_code = _generate_unique_redemption_code(conn)

        execute(
            "UPDATE rewards SET available_quantity = %s WHERE id = %s",
            (new_qty, reward_id),
            conn=conn,
        )
        execute(
            """
            UPDATE student_profiles
            SET points_balance = %s, total_points_redeemed = %s
            WHERE user_id = %s
            """,
            (new_balance, new_total_redeemed, user["id"]),
            conn=conn,
        )

        redemption = execute_returning(
            """
            INSERT INTO reward_redemptions (
                reward_id, student_id, points_spent, redemption_code, status, expires_at
            )
            VALUES (%s, %s, %s, %s, 'active', %s)
            RETURNING id, reward_id, points_spent, redemption_code, status, redeemed_at, expires_at
            """,
            (reward_id, user["id"], cost, redemption_code, reward["expiration_date"]),
            conn=conn,
        )

        tx_ref = f"TX-RDM-{redemption['id']}-{secrets.token_hex(3).upper()}"
        execute(
            """
            INSERT INTO points_transactions (
                student_id, transaction_type, points_delta, balance_after,
                redemption_id, description, reference_code, created_by
            )
            VALUES (%s, 'reward_redemption', %s, %s, %s, %s, %s, %s)
            """,
            (
                user["id"],
                -cost,
                new_balance,
                redemption["id"],
                f"Redeemed: {reward['name']} ({reward['partner_name']})",
                tx_ref,
                user["id"],
            ),
            conn=conn,
        )

        create_notification(
            user["id"],
            "Reward Redeemed!",
            f"You redeemed '{reward['name']}' for {cost} pts. Code: {redemption_code}",
            "reward",
            "/student/rewards/my",
            conn=conn,
        )
        log_activity(
            user["id"],
            user["role"],
            "reward_redeemed",
            "reward",
            reward_id,
            f"{user['full_name']} redeemed '{reward['name']}' ({cost} pts, ref {redemption_code}).",
            {"redemption_id": redemption["id"], "points_spent": cost},
            ip_address=ip_address,
            conn=conn,
        )

    return {
        "redemption": {
            "id": redemption["id"],
            "reward_id": reward_id,
            "reward_name": reward["name"],
            "partner_name": reward["partner_name"],
            "points_spent": cost,
            "redemption_code": redemption_code,
            "status": redemption["status"],
            "redeemed_at": redemption["redeemed_at"].isoformat(),
            "expires_at": redemption["expires_at"].isoformat() if redemption["expires_at"] else None,
        },
        "new_points_balance": new_balance,
        "reward_available_quantity": new_qty,
        "transaction_reference": tx_ref,
    }


def list_my_redemptions(user_id: int, page: int, page_size: int, offset: int):
    total = fetch_one(
        "SELECT COUNT(*) AS total FROM reward_redemptions WHERE student_id = %s",
        (user_id,),
    )["total"]

    rows = fetch_all(
        """
        SELECT
            rr.*,
            r.name AS reward_name,
            r.description AS reward_description,
            r.image_url AS reward_image_url,
            r.terms_and_conditions,
            bp.name AS partner_name,
            bp.category AS partner_category,
            bp.address AS partner_address
        FROM reward_redemptions rr
        JOIN rewards r ON r.id = rr.reward_id
        JOIN business_partners bp ON bp.id = r.partner_id
        WHERE rr.student_id = %s
        ORDER BY rr.redeemed_at DESC
        LIMIT %s OFFSET %s
        """,
        (user_id, page_size, offset),
    )

    return {
        "items": [
            {
                "id": r["id"],
                "reward_id": r["reward_id"],
                "reward_name": r["reward_name"],
                "reward_description": r["reward_description"],
                "reward_image_url": r["reward_image_url"],
                "terms_and_conditions": r["terms_and_conditions"],
                "partner_name": r["partner_name"],
                "partner_category": r["partner_category"],
                "partner_address": r["partner_address"],
                "points_spent": r["points_spent"],
                "redemption_code": r["redemption_code"],
                "status": r["status"],
                "redeemed_at": r["redeemed_at"].isoformat(),
                "used_at": r["used_at"].isoformat() if r["used_at"] else None,
                "expires_at": r["expires_at"].isoformat() if r["expires_at"] else None,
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


def get_points_summary(user_id: int):
    row = fetch_one(
        """
        SELECT points_balance, lifetime_points_earned, total_points_redeemed,
               tasks_completed_count, tasks_posted_count
        FROM student_profiles
        WHERE user_id = %s
        """,
        (user_id,),
    )
    if not row:
        raise NotFoundError("Student profile not found.")
    return {k: int(v or 0) for k, v in row.items()}


def list_points_transactions(
    student_id: int | None,
    tx_type: str | None,
    search: str,
    page: int,
    page_size: int,
    offset: int,
):
    conditions = []
    params = []
    if student_id is not None:
        conditions.append("pt.student_id = %s")
        params.append(student_id)
    if tx_type in {"task_reward", "reward_redemption", "admin_adjustment", "bonus", "refund"}:
        conditions.append("pt.transaction_type = %s")
        params.append(tx_type)
    if search:
        like = f"%{search.strip()}%"
        conditions.append("(pt.description ILIKE %s OR pt.reference_code ILIKE %s OR u.full_name ILIKE %s)")
        params.extend([like, like, like])
    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    total = fetch_one(
        f"""
        SELECT COUNT(*) AS total
        FROM points_transactions pt
        JOIN users u ON u.id = pt.student_id
        {where_sql}
        """,
        tuple(params),
    )["total"]

    rows = fetch_all(
        f"""
        SELECT
            pt.*,
            u.full_name AS student_name,
            u.email AS student_email,
            sp.student_id_number,
            t.title AS task_title,
            t.is_encrypted AS task_is_encrypted,
            rr.redemption_code
        FROM points_transactions pt
        JOIN users u ON u.id = pt.student_id
        LEFT JOIN student_profiles sp ON sp.user_id = u.id
        LEFT JOIN tasks t ON t.id = pt.task_id
        LEFT JOIN reward_redemptions rr ON rr.id = pt.redemption_id
        {where_sql}
        ORDER BY pt.created_at DESC
        LIMIT %s OFFSET %s
        """,
        tuple(params) + (page_size, offset),
    )

    s_ids = [r["student_id"] for r in rows]
    t_ids = [r["task_id"] for r in rows if r.get("task_id") and r.get("task_is_encrypted")]
    user_enc = load_encrypted_fields_batch("users", s_ids, actor_user_id=student_id)
    sp_enc = load_encrypted_fields_batch("student_profiles", s_ids, actor_user_id=student_id)
    task_enc = load_encrypted_fields_batch("tasks", t_ids, actor_user_id=student_id)

    return {
        "items": [
            {
                "id": r["id"],
                "student_id": r["student_id"],
                "student_name": user_enc.get(str(r["student_id"]), {}).get("full_name", r["student_name"]),
                "student_email": user_enc.get(str(r["student_id"]), {}).get("email", r["student_email"]),
                "student_id_number": sp_enc.get(str(r["student_id"]), {}).get("student_id_number", r["student_id_number"]),
                "transaction_type": r["transaction_type"],
                "points_delta": int(r["points_delta"]),
                "balance_after": int(r["balance_after"]),
                "task_id": r["task_id"],
                "task_title": task_enc.get(str(r["task_id"]), {}).get("title", r["task_title"]) if r.get("task_id") else None,
                "redemption_id": r["redemption_id"],
                "redemption_code": r["redemption_code"],
                "description": r["description"],
                "reference_code": r["reference_code"],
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
