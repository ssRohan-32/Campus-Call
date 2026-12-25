from datetime import datetime, timezone
import psycopg

from ..db import execute, execute_returning, fetch_all, fetch_one, get_conn
from ..errors import ConflictError, ForbiddenError, NotFoundError, ValidationError
from ..validators import (
    optional_str,
    parse_bool,
    parse_datetime,
    require_enum,
    require_int,
    require_str,
    validate_optional_url,
)
from .notification_service import (
    create_notification,
    get_int_setting,
    log_activity,
    notify_roles,
)

VALID_STATUSES = {
    "pending_approval",
    "rejected",
    "open",
    "in_progress",
    "pending_verification",
    "completed",
    "cancelled",
}

ALLOWED_TRANSITIONS = {
    "pending_approval": {"open", "rejected", "cancelled"},
    "rejected": {"pending_approval", "cancelled"},
    "open": {"in_progress", "cancelled"},
    "in_progress": {"pending_verification", "open", "cancelled"},
    "pending_verification": {"completed", "in_progress", "cancelled"},
    "completed": set(),
    "cancelled": set(),
}

REPORT_REASONS = {
    "inappropriate",
    "academic_dishonesty",
    "spam",
    "misleading",
    "safety",
    "other",
}


def ensure_transition(current_status: str, target_status: str):
    allowed = ALLOWED_TRANSITIONS.get(current_status, set())
    if target_status not in allowed:
        raise ConflictError(
            f"Invalid task status transition from '{current_status}' to '{target_status}'."
        )


def serialize_task(row: dict) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "description": row["description"],
        "reward_points": row["reward_points"],
        "deadline": row["deadline"].isoformat() if row.get("deadline") else None,
        "location_type": row["location_type"],
        "location_details": row["location_details"],
        "status": row["status"],
        "academic_integrity_declared": bool(row.get("academic_integrity_declared")),
        "attachment_url": row.get("attachment_url"),
        "attachment_name": row.get("attachment_name"),
        "attachment_mime": row.get("attachment_mime"),
        "rejection_reason": row.get("rejection_reason"),
        "is_flagged": bool(row.get("is_flagged")),
        "flag_reason": row.get("flag_reason"),
        "is_featured": bool(row.get("is_featured")),
        "approved_at": row["approved_at"].isoformat() if row.get("approved_at") else None,
        "completed_at": row["completed_at"].isoformat() if row.get("completed_at") else None,
        "cancelled_at": row["cancelled_at"].isoformat() if row.get("cancelled_at") else None,
        "created_at": row["created_at"].isoformat() if row.get("created_at") else None,
        "updated_at": row["updated_at"].isoformat() if row.get("updated_at") else None,
        "category": {
            "id": row["category_id"],
            "name": row.get("category_name"),
            "slug": row.get("category_slug"),
            "icon": row.get("category_icon"),
            "is_academic": bool(row.get("category_is_academic")),
        },
        "creator": {
            "id": row["creator_id"],
            "full_name": row.get("creator_name"),
            "department": row.get("creator_department"),
            "student_id_number": row.get("creator_student_id"),
        },
        "assignee": (
            {
                "id": row["assignee_id"],
                "full_name": row.get("assignee_name"),
                "department": row.get("assignee_department"),
                "student_id_number": row.get("assignee_student_id"),
                "assignment_id": row.get("assignment_id"),
                "assignment_status": row.get("assignment_status"),
                "accepted_at": row["accepted_at"].isoformat() if row.get("accepted_at") else None,
            }
            if row.get("assignee_id")
            else None
        ),
        "open_reports_count": int(row.get("open_reports_count") or 0),
        "submissions_count": int(row.get("submissions_count") or 0),
    }


TASK_BASE_SELECT = """
    SELECT
        t.*,
        c.name AS category_name,
        c.slug AS category_slug,
        c.icon AS category_icon,
        c.is_academic AS category_is_academic,
        creator.full_name AS creator_name,
        creator_sp.department AS creator_department,
        creator_sp.student_id_number AS creator_student_id,
        ta.id AS assignment_id,
        ta.student_id AS assignee_id,
        ta.status AS assignment_status,
        ta.accepted_at,
        assignee.full_name AS assignee_name,
        assignee_sp.department AS assignee_department,
        assignee_sp.student_id_number AS assignee_student_id,
        (SELECT COUNT(*) FROM task_reports tr WHERE tr.task_id = t.id AND tr.status IN ('open', 'investigating')) AS open_reports_count,
        (SELECT COUNT(*) FROM task_submissions ts WHERE ts.task_id = t.id) AS submissions_count
    FROM tasks t
    JOIN task_categories c ON c.id = t.category_id
    JOIN users creator ON creator.id = t.creator_id
    LEFT JOIN student_profiles creator_sp ON creator_sp.user_id = creator.id
    LEFT JOIN task_assignments ta ON ta.task_id = t.id AND ta.status IN ('active', 'submitted', 'completed')
    LEFT JOIN users assignee ON assignee.id = ta.student_id
    LEFT JOIN student_profiles assignee_sp ON assignee_sp.user_id = assignee.id
"""


def list_tasks(
    filters: dict,
    page: int,
    page_size: int,
    offset: int,
    public_only: bool = False,
):
    conditions = []
    params = []

    if public_only:
        conditions.append("t.status = 'open'")
    elif filters.get("status"):
        statuses = [s.strip() for s in str(filters["status"]).split(",") if s.strip() in VALID_STATUSES]
        if statuses:
            conditions.append("t.status = ANY(%s)")
            params.append(statuses)

    if filters.get("category_id"):
        try:
            conditions.append("t.category_id = %s")
            params.append(int(filters["category_id"]))
        except ValueError:
            pass

    if filters.get("category_slug"):
        conditions.append("c.slug = %s")
        params.append(str(filters["category_slug"]).strip())

    if filters.get("location_type") in {"campus", "online", "hybrid"}:
        conditions.append("t.location_type = %s")
        params.append(filters["location_type"])

    if filters.get("min_points"):
        try:
            conditions.append("t.reward_points >= %s")
            params.append(int(filters["min_points"]))
        except ValueError:
            pass

    if filters.get("max_points"):
        try:
            conditions.append("t.reward_points <= %s")
            params.append(int(filters["max_points"]))
        except ValueError:
            pass

    if filters.get("flagged") == "true":
        conditions.append("t.is_flagged = TRUE")

    if filters.get("featured") == "true":
        conditions.append("t.is_featured = TRUE")

    if filters.get("exclude_creator_id"):
        conditions.append("t.creator_id <> %s")
        params.append(int(filters["exclude_creator_id"]))

    if filters.get("creator_id"):
        conditions.append("t.creator_id = %s")
        params.append(int(filters["creator_id"]))

    if filters.get("assignee_id"):
        conditions.append("ta.student_id = %s")
        params.append(int(filters["assignee_id"]))

    search = (filters.get("search") or "").strip()
    if search:
        like = f"%{search}%"
        conditions.append(
            "(t.title ILIKE %s OR t.description ILIKE %s OR t.location_details ILIKE %s OR c.name ILIKE %s OR creator.full_name ILIKE %s)"
        )
        params.extend([like, like, like, like, like])

    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    sort_map = {
        "newest": "t.created_at DESC",
        "oldest": "t.created_at ASC",
        "points_desc": "t.reward_points DESC, t.created_at DESC",
        "points_asc": "t.reward_points ASC, t.created_at DESC",
        "deadline_asc": "t.deadline ASC",
    }
    order_sql = sort_map.get(filters.get("sort") or "newest", "t.created_at DESC")

    count_sql = f"""
        SELECT COUNT(*) AS total
        FROM tasks t
        JOIN task_categories c ON c.id = t.category_id
        JOIN users creator ON creator.id = t.creator_id
        LEFT JOIN task_assignments ta ON ta.task_id = t.id AND ta.status IN ('active', 'submitted', 'completed')
        {where_sql}
    """
    total_row = fetch_one(count_sql, tuple(params))
    total = int(total_row["total"]) if total_row else 0

    data_sql = f"""
        {TASK_BASE_SELECT}
        {where_sql}
        ORDER BY {order_sql}
        LIMIT %s OFFSET %s
    """
    rows = fetch_all(data_sql, tuple(params) + (page_size, offset))
    return {
        "items": [serialize_task(r) for r in rows],
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": max(1, (total + page_size - 1) // page_size),
        },
    }


def get_task_detail(task_id: int, viewer: dict | None = None):
    row = fetch_one(f"{TASK_BASE_SELECT} WHERE t.id = %s", (task_id,))
    if not row:
        raise NotFoundError("Task not found.")

    viewer_role = viewer["role"] if viewer else None
    viewer_id = viewer["id"] if viewer else None
    is_staff = viewer_role in {"moderator", "superadmin"}
    is_creator = viewer_id == row["creator_id"]
    is_assignee = viewer_id == row.get("assignee_id")

    # Non-open tasks are restricted to creator, assignee, or staff
    if row["status"] != "open" and not (is_staff or is_creator or is_assignee):
        raise ForbiddenError("This task is not publicly visible.")

    data = serialize_task(row)

    # Attach submissions if authorized
    if is_staff or is_creator or is_assignee:
        subs = fetch_all(
            """
            SELECT ts.*, u.full_name AS student_name, rev.full_name AS reviewer_name
            FROM task_submissions ts
            JOIN users u ON u.id = ts.student_id
            LEFT JOIN users rev ON rev.id = ts.reviewed_by
            WHERE ts.task_id = %s
            ORDER BY ts.submitted_at DESC
            """,
            (task_id,),
        )
        data["submissions"] = [
            {
                "id": s["id"],
                "submission_notes": s["submission_notes"],
                "evidence_url": s["evidence_url"],
                "evidence_name": s["evidence_name"],
                "evidence_mime": s["evidence_mime"],
                "external_link": s["external_link"],
                "status": s["status"],
                "student_id": s["student_id"],
                "student_name": s["student_name"],
                "reviewed_by": s["reviewed_by"],
                "reviewer_name": s["reviewer_name"],
                "review_notes": s["review_notes"],
                "reviewed_at": s["reviewed_at"].isoformat() if s["reviewed_at"] else None,
                "submitted_at": s["submitted_at"].isoformat() if s["submitted_at"] else None,
            }
            for s in subs
        ]
    else:
        data["submissions"] = []

    if is_staff:
        mod_logs = fetch_all(
            """
            SELECT ma.*, u.full_name AS moderator_name
            FROM moderation_actions ma
            JOIN users u ON u.id = ma.moderator_id
            WHERE ma.task_id = %s
            ORDER BY ma.created_at DESC
            """,
            (task_id,),
        )
        data["moderation_history"] = [
            {
                "id": m["id"],
                "action_type": m["action_type"],
                "reason": m["reason"],
                "moderator_name": m["moderator_name"],
                "created_at": m["created_at"].isoformat(),
            }
            for m in mod_logs
        ]

    # Whether current student already reported this task openly
    if viewer_id:
        existing_rep = fetch_one(
            """
            SELECT id, status FROM task_reports
            WHERE task_id = %s AND reporter_id = %s AND status IN ('open', 'investigating')
            """,
            (task_id, viewer_id),
        )
        data["viewer_has_open_report"] = bool(existing_rep)
    else:
        data["viewer_has_open_report"] = False

    return data


def create_task(user: dict, data: dict, attachment: dict | None = None, ip_address: str | None = None):
    if user["role"] != "student":
        raise ForbiddenError("Only student accounts can submit campus tasks.")

    title = require_str(data, "title", "Task title", min_len=5, max_len=160)
    description = require_str(data, "description", "Description", min_len=20, max_len=4000)
    category_id = require_int(data, "category_id", "Category", min_val=1)
    location_type = require_enum(data, "location_type", {"campus", "online", "hybrid"}, "Location type")
    location_details = require_str(data, "location_details", "Location details", min_len=2, max_len=200)
    deadline = parse_datetime(data.get("deadline"), "Deadline")
    if deadline <= datetime.now(timezone.utc):
        raise ValidationError("Task deadline must be in the future.")

    cat = fetch_one(
        "SELECT * FROM task_categories WHERE id = %s AND is_active = TRUE",
        (category_id,),
    )
    if not cat:
        raise ValidationError("Selected task category does not exist or is inactive.")

    global_min = get_int_setting("min_task_points", 10)
    global_max = get_int_setting("max_task_points", 500)
    min_pts = max(global_min, int(cat["min_points"]))
    max_pts = min(global_max, int(cat["max_points"]))
    if min_pts > max_pts:
        min_pts, max_pts = int(cat["min_points"]), int(cat["max_points"])

    reward_points = require_int(data, "reward_points", "Reward points", min_val=min_pts, max_val=max_pts)

    academic_integrity = parse_bool(data.get("academic_integrity_declared"), False)
    if cat["is_academic"] and not academic_integrity:
        raise ValidationError(
            "For academic tasks, you must confirm this request is for legitimate learning assistance and does not ask someone to complete graded work for you."
        )

    attachment_url = attachment["url"] if attachment else validate_optional_url(data.get("attachment_url"), "Attachment URL")
    attachment_name = attachment["name"] if attachment else optional_str(data, "attachment_name", 255)
    attachment_mime = attachment["mime"] if attachment else optional_str(data, "attachment_mime", 120)

    with get_conn() as conn:
        row = execute_returning(
            """
            INSERT INTO tasks (
                creator_id, category_id, title, description, reward_points, deadline,
                location_type, location_details, status, academic_integrity_declared,
                attachment_url, attachment_name, attachment_mime
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'pending_approval', %s, %s, %s, %s)
            RETURNING id
            """,
            (
                user["id"],
                category_id,
                title,
                description,
                reward_points,
                deadline,
                location_type,
                location_details,
                academic_integrity,
                attachment_url,
                attachment_name,
                attachment_mime,
            ),
            conn=conn,
        )
        task_id = row["id"]

        execute(
            "UPDATE student_profiles SET tasks_posted_count = tasks_posted_count + 1 WHERE user_id = %s",
            (user["id"],),
            conn=conn,
        )

        create_notification(
            user["id"],
            "Task Submitted for Review",
            f"Your task '{title}' has been submitted and is pending moderator approval.",
            "task",
            f"/student/tasks/{task_id}",
            conn=conn,
        )
        notify_roles(
            ["moderator", "superadmin"],
            "New Task Pending Approval",
            f"{user['full_name']} submitted '{title}' ({reward_points} pts) for review.",
            "moderation",
            "/moderator/approvals",
            conn=conn,
        )
        log_activity(
            user["id"],
            user["role"],
            "task_created",
            "task",
            task_id,
            f"{user['full_name']} created task '{title}' ({reward_points} pts).",
            {"category_id": category_id, "reward_points": reward_points},
            ip_address=ip_address,
            conn=conn,
        )

    return get_task_detail(task_id, viewer=user)


def update_task(user: dict, task_id: int, data: dict, attachment: dict | None = None, ip_address: str | None = None):
    with get_conn() as conn:
        task = fetch_one("SELECT * FROM tasks WHERE id = %s FOR UPDATE", (task_id,), conn=conn)
        if not task:
            raise NotFoundError("Task not found.")
        if task["creator_id"] != user["id"] and user["role"] not in {"moderator", "superadmin"}:
            raise ForbiddenError("You can only edit your own tasks.")
        if task["status"] not in {"pending_approval", "rejected"} and user["role"] == "student":
            raise ConflictError("Tasks can only be edited while Pending Approval or Rejected.")

        title = optional_str(data, "title", 160) or task["title"]
        if len(title) < 5:
            raise ValidationError("Task title must be at least 5 characters.")
        description = optional_str(data, "description", 4000) or task["description"]
        if len(description) < 20:
            raise ValidationError("Description must be at least 20 characters.")
        location_type = data.get("location_type") or task["location_type"]
        if location_type not in {"campus", "online", "hybrid"}:
            raise ValidationError("Invalid location type.")
        location_details = optional_str(data, "location_details", 200) or task["location_details"]
        category_id = int(data["category_id"]) if data.get("category_id") else task["category_id"]

        cat = fetch_one("SELECT * FROM task_categories WHERE id = %s AND is_active = TRUE", (category_id,), conn=conn)
        if not cat:
            raise ValidationError("Invalid task category.")

        reward_points = int(data["reward_points"]) if data.get("reward_points") is not None else task["reward_points"]
        if reward_points < int(cat["min_points"]) or reward_points > int(cat["max_points"]):
            raise ValidationError(
                f"Reward points for {cat['name']} must be between {cat['min_points']} and {cat['max_points']}."
            )

        deadline = parse_datetime(data["deadline"], "Deadline") if data.get("deadline") else task["deadline"]
        if task["status"] in {"pending_approval", "rejected"} and deadline <= datetime.now(timezone.utc):
            raise ValidationError("Task deadline must be in the future.")

        academic_integrity = (
            parse_bool(data.get("academic_integrity_declared"), task["academic_integrity_declared"])
            if "academic_integrity_declared" in data
            else task["academic_integrity_declared"]
        )
        if cat["is_academic"] and not academic_integrity:
            raise ValidationError("Academic integrity declaration is required for academic tasks.")

        new_status = task["status"]
        rejection_reason = task["rejection_reason"]
        if task["status"] == "rejected" and user["role"] == "student" and parse_bool(data.get("resubmit"), True):
            ensure_transition("rejected", "pending_approval")
            new_status = "pending_approval"
            rejection_reason = None

        att_url = attachment["url"] if attachment else task["attachment_url"]
        att_name = attachment["name"] if attachment else task["attachment_name"]
        att_mime = attachment["mime"] if attachment else task["attachment_mime"]

        execute(
            """
            UPDATE tasks
            SET title = %s, description = %s, category_id = %s, reward_points = %s,
                deadline = %s, location_type = %s, location_details = %s,
                academic_integrity_declared = %s, status = %s, rejection_reason = %s,
                attachment_url = %s, attachment_name = %s, attachment_mime = %s
            WHERE id = %s
            """,
            (
                title, description, category_id, reward_points, deadline,
                location_type, location_details, academic_integrity, new_status,
                rejection_reason, att_url, att_name, att_mime, task_id,
            ),
            conn=conn,
        )

        log_activity(
            user["id"],
            user["role"],
            "task_updated",
            "task",
            task_id,
            f"{user['full_name']} updated task '{title}'.",
            {"resubmitted": task["status"] == "rejected" and new_status == "pending_approval"},
            ip_address=ip_address,
            conn=conn,
        )
        if task["status"] == "rejected" and new_status == "pending_approval":
            notify_roles(
                ["moderator", "superadmin"],
                "Task Resubmitted for Review",
                f"{user['full_name']} updated and resubmitted '{title}' for approval.",
                "moderation",
                "/moderator/approvals",
                conn=conn,
            )

    return get_task_detail(task_id, viewer=user)


def cancel_task(user: dict, task_id: int, reason: str = "", ip_address: str | None = None):
    with get_conn() as conn:
        task = fetch_one("SELECT * FROM tasks WHERE id = %s FOR UPDATE", (task_id,), conn=conn)
        if not task:
            raise NotFoundError("Task not found.")
        is_staff = user["role"] in {"moderator", "superadmin"}
        if task["creator_id"] != user["id"] and not is_staff:
            raise ForbiddenError("You do not have permission to cancel this task.")
        if user["role"] == "student" and task["status"] not in {"pending_approval", "rejected", "open"}:
            raise ConflictError("Students cannot cancel a task that is already in progress or completed.")

        ensure_transition(task["status"], "cancelled")
        execute(
            "UPDATE tasks SET status = 'cancelled', cancelled_at = NOW() WHERE id = %s",
            (task_id,),
            conn=conn,
        )
        active_assign = fetch_one(
            "SELECT id, student_id FROM task_assignments WHERE task_id = %s AND status IN ('active', 'submitted')",
            (task_id,),
            conn=conn,
        )
        if active_assign:
            execute(
                "UPDATE task_assignments SET status = 'cancelled', released_at = NOW() WHERE id = %s",
                (active_assign["id"],),
                conn=conn,
            )
            create_notification(
                active_assign["student_id"],
                "Assigned Task Cancelled",
                f"Task '{task['title']}' was cancelled." + (f" Reason: {reason}" if reason else ""),
                "task",
                f"/student/tasks/{task_id}",
                conn=conn,
            )
        if is_staff and task["creator_id"] != user["id"]:
            execute(
                """
                INSERT INTO moderation_actions (moderator_id, target_type, target_id, task_id, action_type, reason)
                VALUES (%s, 'task', %s, %s, 'remove_task', %s)
                """,
                (user["id"], task_id, task_id, reason or "Task removed by staff."),
                conn=conn,
            )
            create_notification(
                task["creator_id"],
                "Task Removed by Moderator",
                f"Your task '{task['title']}' was removed." + (f" Reason: {reason}" if reason else ""),
                "moderation",
                f"/student/tasks/{task_id}",
                conn=conn,
            )
        log_activity(
            user["id"],
            user["role"],
            "task_cancelled",
            "task",
            task_id,
            f"{user['full_name']} cancelled task '{task['title']}'.",
            {"reason": reason},
            ip_address=ip_address,
            conn=conn,
        )
    return get_task_detail(task_id, viewer=user)


def accept_task(user: dict, task_id: int, ip_address: str | None = None):
    if user["role"] != "student":
        raise ForbiddenError("Only student accounts can accept tasks.")

    max_active = get_int_setting("max_active_assignments_per_student", 5)

    try:
        with get_conn() as conn:
            # Lock the task row to prevent race conditions during concurrent accepts
            task = fetch_one("SELECT * FROM tasks WHERE id = %s FOR UPDATE", (task_id,), conn=conn)
            if not task:
                raise NotFoundError("Task not found.")
            if task["creator_id"] == user["id"]:
                raise ForbiddenError("You cannot accept a task you posted yourself.")
            if task["status"] != "open":
                raise ConflictError(
                    f"This task is no longer available to accept (current status: {task['status'].replace('_', ' ')})."
                )
            if task["deadline"] <= datetime.now(timezone.utc):
                raise ConflictError("This task's deadline has already passed.")

            active_count = fetch_one(
                """
                SELECT COUNT(*) AS cnt FROM task_assignments
                WHERE student_id = %s AND status IN ('active', 'submitted')
                """,
                (user["id"],),
                conn=conn,
            )["cnt"]
            if int(active_count) >= max_active:
                raise ConflictError(f"You can hold at most {max_active} active tasks at a time.")

            # Double-check active assignment exists under lock
            existing = fetch_one(
                """
                SELECT id FROM task_assignments
                WHERE task_id = %s AND status IN ('active', 'submitted', 'completed')
                """,
                (task_id,),
                conn=conn,
            )
            if existing:
                raise ConflictError("This task has already been accepted by another student.")

            ensure_transition("open", "in_progress")

            execute(
                "INSERT INTO task_assignments (task_id, student_id, status) VALUES (%s, %s, 'active')",
                (task_id, user["id"]),
                conn=conn,
            )
            execute("UPDATE tasks SET status = 'in_progress' WHERE id = %s", (task_id,), conn=conn)

            create_notification(
                task["creator_id"],
                "Task Accepted!",
                f"{user['full_name']} accepted your task '{task['title']}' and it is now In Progress.",
                "task",
                f"/student/tasks/{task_id}",
                conn=conn,
            )
            create_notification(
                user["id"],
                "Task Added to Your Active List",
                f"You accepted '{task['title']}' ({task['reward_points']} pts). Submit proof once finished.",
                "task",
                f"/student/tasks/{task_id}/submit",
                conn=conn,
            )
            log_activity(
                user["id"],
                user["role"],
                "task_accepted",
                "task",
                task_id,
                f"{user['full_name']} accepted task '{task['title']}'.",
                ip_address=ip_address,
                conn=conn,
            )
    except psycopg.errors.UniqueViolation:
        raise ConflictError("This task has already been accepted by another student.")

    return get_task_detail(task_id, viewer=user)


def release_task(user: dict, task_id: int, ip_address: str | None = None):
    with get_conn() as conn:
        task = fetch_one("SELECT * FROM tasks WHERE id = %s FOR UPDATE", (task_id,), conn=conn)
        if not task:
            raise NotFoundError("Task not found.")
        assignment = fetch_one(
            """
            SELECT * FROM task_assignments
            WHERE task_id = %s AND student_id = %s AND status = 'active'
            FOR UPDATE
            """,
            (task_id, user["id"]),
            conn=conn,
        )
        if not assignment:
            raise ForbiddenError("You do not have an active assignment for this task.")

        ensure_transition(task["status"], "open")
        execute(
            "UPDATE task_assignments SET status = 'released', released_at = NOW() WHERE id = %s",
            (assignment["id"],),
            conn=conn,
        )
        execute("UPDATE tasks SET status = 'open' WHERE id = %s", (task_id,), conn=conn)

        create_notification(
            task["creator_id"],
            "Task Released Back to Marketplace",
            f"{user['full_name']} released '{task['title']}'. It is now Open again for other students.",
            "task",
            f"/student/tasks/{task_id}",
            conn=conn,
        )
        log_activity(
            user["id"],
            user["role"],
            "task_released",
            "task",
            task_id,
            f"{user['full_name']} released task '{task['title']}' back to Open.",
            ip_address=ip_address,
            conn=conn,
        )
    return get_task_detail(task_id, viewer=user)


def submit_completion(
    user: dict,
    task_id: int,
    data: dict,
    evidence_file: dict | None = None,
    ip_address: str | None = None,
):
    submission_notes = require_str(data, "submission_notes", "Completion notes", min_len=10, max_len=3000)
    external_link = validate_optional_url(data.get("external_link"), "Evidence link")

    with get_conn() as conn:
        task = fetch_one("SELECT * FROM tasks WHERE id = %s FOR UPDATE", (task_id,), conn=conn)
        if not task:
            raise NotFoundError("Task not found.")
        if task["status"] != "in_progress":
            raise ConflictError(
                f"Cannot submit completion when task status is '{task['status'].replace('_', ' ')}'."
            )

        assignment = fetch_one(
            """
            SELECT * FROM task_assignments
            WHERE task_id = %s AND student_id = %s AND status = 'active'
            FOR UPDATE
            """,
            (task_id, user["id"]),
            conn=conn,
        )
        if not assignment:
            raise ForbiddenError("Only the currently assigned student can submit completion proof.")

        ensure_transition("in_progress", "pending_verification")

        sub = execute_returning(
            """
            INSERT INTO task_submissions (
                task_id, assignment_id, student_id, submission_notes,
                evidence_url, evidence_name, evidence_mime, external_link, status
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'pending')
            RETURNING id
            """,
            (
                task_id,
                assignment["id"],
                user["id"],
                submission_notes,
                evidence_file["url"] if evidence_file else None,
                evidence_file["name"] if evidence_file else None,
                evidence_file["mime"] if evidence_file else None,
                external_link,
            ),
            conn=conn,
        )

        execute("UPDATE task_assignments SET status = 'submitted' WHERE id = %s", (assignment["id"],), conn=conn)
        execute("UPDATE tasks SET status = 'pending_verification' WHERE id = %s", (task_id,), conn=conn)

        create_notification(
            task["creator_id"],
            "Completion Proof Submitted",
            f"{user['full_name']} submitted proof for '{task['title']}'. A moderator will verify it shortly.",
            "task",
            f"/student/tasks/{task_id}",
            conn=conn,
        )
        notify_roles(
            ["moderator", "superadmin"],
            "Task Completion Pending Verification",
            f"{user['full_name']} submitted proof for '{task['title']}' ({task['reward_points']} pts).",
            "moderation",
            "/moderator/verifications",
            conn=conn,
        )
        log_activity(
            user["id"],
            user["role"],
            "submission_created",
            "submission",
            sub["id"],
            f"{user['full_name']} submitted completion proof for task '{task['title']}'.",
            {"task_id": task_id},
            ip_address=ip_address,
            conn=conn,
        )

    return get_task_detail(task_id, viewer=user)


def report_task(user: dict, task_id: int, data: dict, ip_address: str | None = None):
    reason_category = require_enum(data, "reason_category", REPORT_REASONS, "Report reason")
    description = require_str(data, "description", "Details", min_len=10, max_len=1500)

    try:
        with get_conn() as conn:
            task = fetch_one("SELECT id, title, creator_id, status FROM tasks WHERE id = %s", (task_id,), conn=conn)
            if not task:
                raise NotFoundError("Task not found.")
            if task["creator_id"] == user["id"]:
                raise ValidationError("You cannot report your own task.")

            existing = fetch_one(
                """
                SELECT id FROM task_reports
                WHERE task_id = %s AND reporter_id = %s AND status IN ('open', 'investigating')
                """,
                (task_id, user["id"]),
                conn=conn,
            )
            if existing:
                raise ConflictError("You already have an open report for this task.")

            rep = execute_returning(
                """
                INSERT INTO task_reports (task_id, reporter_id, reason_category, description, status)
                VALUES (%s, %s, %s, %s, 'open')
                RETURNING id, task_id, reason_category, description, status, created_at
                """,
                (task_id, user["id"], reason_category, description),
                conn=conn,
            )

            notify_roles(
                ["moderator", "superadmin"],
                "Task Reported",
                f"{user['full_name']} reported '{task['title']}' for {reason_category.replace('_', ' ')}.",
                "report",
                "/moderator/reports",
                conn=conn,
            )
            log_activity(
                user["id"],
                user["role"],
                "task_reported",
                "report",
                rep["id"],
                f"{user['full_name']} reported task '{task['title']}' ({reason_category}).",
                {"task_id": task_id},
                ip_address=ip_address,
                conn=conn,
            )
    except psycopg.errors.UniqueViolation:
        raise ConflictError("You already have an open report for this task.")

    return {
        "id": rep["id"],
        "task_id": rep["task_id"],
        "reason_category": rep["reason_category"],
        "description": rep["description"],
        "status": rep["status"],
        "created_at": rep["created_at"].isoformat(),
    }
