import secrets
import psycopg
from psycopg.types.json import Jsonb

from ..db import execute, execute_returning, fetch_all, fetch_one, get_conn
from ..errors import ConflictError, NotFoundError, ValidationError
from ..validators import optional_str, require_enum, require_str
from .notification_service import create_notification, log_activity
from .task_service import ensure_transition, serialize_task, TASK_BASE_SELECT


def get_moderator_dashboard():
    counts = fetch_one(
        """
        SELECT
            (SELECT COUNT(*) FROM tasks WHERE status = 'pending_approval') AS pending_approvals,
            (SELECT COUNT(*) FROM task_submissions WHERE status = 'pending') AS pending_verifications,
            (SELECT COUNT(*) FROM task_reports WHERE status IN ('open', 'investigating')) AS open_reports,
            (SELECT COUNT(*) FROM tasks WHERE is_flagged = TRUE AND status NOT IN ('completed', 'cancelled')) AS flagged_tasks,
            (SELECT COUNT(*) FROM tasks WHERE status = 'open') AS open_tasks,
            (SELECT COUNT(*) FROM tasks WHERE status = 'in_progress') AS in_progress_tasks,
            (SELECT COUNT(*) FROM tasks WHERE status = 'completed') AS completed_tasks,
            (SELECT COUNT(*) FROM moderation_actions WHERE created_at >= NOW() - INTERVAL '7 days') AS actions_last_7_days
        """
    )
    status_breakdown = fetch_all(
        """
        SELECT status, COUNT(*)::int AS count
        FROM tasks
        GROUP BY status
        ORDER BY count DESC
        """
    )
    activity_series = fetch_all(
        """
        WITH days AS (
            SELECT generate_series(
                CURRENT_DATE - INTERVAL '6 days',
                CURRENT_DATE,
                INTERVAL '1 day'
            )::date AS day
        )
        SELECT
            d.day::text AS date,
            COUNT(ma.id)::int AS actions
        FROM days d
        LEFT JOIN moderation_actions ma ON ma.created_at::date = d.day
        GROUP BY d.day
        ORDER BY d.day ASC
        """
    )
    recent_actions = fetch_all(
        """
        SELECT ma.*, u.full_name AS moderator_name, t.title AS task_title
        FROM moderation_actions ma
        JOIN users u ON u.id = ma.moderator_id
        LEFT JOIN tasks t ON t.id = ma.task_id
        ORDER BY ma.created_at DESC
        LIMIT 8
        """
    )
    return {
        "counts": {k: int(v or 0) for k, v in counts.items()},
        "status_breakdown": status_breakdown,
        "activity_series": activity_series,
        "recent_actions": [
            {
                "id": r["id"],
                "action_type": r["action_type"],
                "target_type": r["target_type"],
                "target_id": r["target_id"],
                "task_id": r["task_id"],
                "task_title": r["task_title"],
                "reason": r["reason"],
                "moderator_name": r["moderator_name"],
                "created_at": r["created_at"].isoformat(),
            }
            for r in recent_actions
        ],
    }


def approve_task(moderator: dict, task_id: int, notes: str = "", ip_address: str | None = None):
    with get_conn() as conn:
        task = fetch_one("SELECT * FROM tasks WHERE id = %s FOR UPDATE", (task_id,), conn=conn)
        if not task:
            raise NotFoundError("Task not found.")
        ensure_transition(task["status"], "open")

        execute(
            """
            UPDATE tasks
            SET status = 'open', approved_by = %s, approved_at = NOW(), rejection_reason = NULL
            WHERE id = %s
            """,
            (moderator["id"], task_id),
            conn=conn,
        )
        execute(
            """
            INSERT INTO moderation_actions (moderator_id, target_type, target_id, task_id, action_type, reason, metadata)
            VALUES (%s, 'task', %s, %s, 'approve_task', %s, %s)
            """,
            (
                moderator["id"],
                task_id,
                task_id,
                notes or "Approved for publication on CampusCall marketplace.",
                Jsonb({"previous_status": task["status"]}),
            ),
            conn=conn,
        )
        create_notification(
            task["creator_id"],
            "Task Approved & Live!",
            f"Your task '{task['title']}' has been approved and is now open to BRAC University students.",
            "moderation",
            f"/student/tasks/{task_id}",
            conn=conn,
        )
        log_activity(
            moderator["id"],
            moderator["role"],
            "task_approved",
            "task",
            task_id,
            f"{moderator['full_name']} approved task '{task['title']}'.",
            {"notes": notes},
            ip_address=ip_address,
            conn=conn,
        )

    row = fetch_one(f"{TASK_BASE_SELECT} WHERE t.id = %s", (task_id,))
    return serialize_task(row)


def reject_task(moderator: dict, task_id: int, data: dict, ip_address: str | None = None):
    reason = require_str(data, "reason", "Rejection reason", min_len=5, max_len=1000)

    with get_conn() as conn:
        task = fetch_one("SELECT * FROM tasks WHERE id = %s FOR UPDATE", (task_id,), conn=conn)
        if not task:
            raise NotFoundError("Task not found.")
        ensure_transition(task["status"], "rejected")

        execute(
            """
            UPDATE tasks
            SET status = 'rejected', rejection_reason = %s
            WHERE id = %s
            """,
            (reason, task_id),
            conn=conn,
        )
        execute(
            """
            INSERT INTO moderation_actions (moderator_id, target_type, target_id, task_id, action_type, reason, metadata)
            VALUES (%s, 'task', %s, %s, 'reject_task', %s, %s)
            """,
            (
                moderator["id"],
                task_id,
                task_id,
                reason,
                Jsonb({"previous_status": task["status"]}),
            ),
            conn=conn,
        )
        create_notification(
            task["creator_id"],
            "Task Rejected",
            f"Your task '{task['title']}' was not approved. Reason: {reason}",
            "moderation",
            f"/student/tasks/{task_id}",
            conn=conn,
        )
        log_activity(
            moderator["id"],
            moderator["role"],
            "task_rejected",
            "task",
            task_id,
            f"{moderator['full_name']} rejected task '{task['title']}'.",
            {"reason": reason},
            ip_address=ip_address,
            conn=conn,
        )

    row = fetch_one(f"{TASK_BASE_SELECT} WHERE t.id = %s", (task_id,))
    return serialize_task(row)


def list_submissions(status_filter: str | None, search: str, page: int, page_size: int, offset: int):
    conditions = []
    params = []
    if status_filter in {"pending", "approved", "rejected"}:
        conditions.append("ts.status = %s")
        params.append(status_filter)
    if search:
        like = f"%{search.strip()}%"
        conditions.append("(t.title ILIKE %s OR s.full_name ILIKE %s OR ts.submission_notes ILIKE %s)")
        params.extend([like, like, like])
    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    total = fetch_one(
        f"""
        SELECT COUNT(*) AS total
        FROM task_submissions ts
        JOIN tasks t ON t.id = ts.task_id
        JOIN users s ON s.id = ts.student_id
        {where_sql}
        """,
        tuple(params),
    )["total"]

    rows = fetch_all(
        f"""
        SELECT
            ts.*,
            t.title AS task_title,
            t.reward_points AS task_reward_points,
            t.status AS task_status,
            t.description AS task_description,
            t.creator_id AS task_creator_id,
            creator.full_name AS creator_name,
            c.name AS category_name,
            s.full_name AS student_name,
            s.email AS student_email,
            sp.student_id_number AS student_id_number,
            sp.department AS student_department,
            rev.full_name AS reviewer_name
        FROM task_submissions ts
        JOIN tasks t ON t.id = ts.task_id
        JOIN task_categories c ON c.id = t.category_id
        JOIN users creator ON creator.id = t.creator_id
        JOIN users s ON s.id = ts.student_id
        LEFT JOIN student_profiles sp ON sp.user_id = s.id
        LEFT JOIN users rev ON rev.id = ts.reviewed_by
        {where_sql}
        ORDER BY
            CASE WHEN ts.status = 'pending' THEN 0 ELSE 1 END,
            ts.submitted_at DESC
        LIMIT %s OFFSET %s
        """,
        tuple(params) + (page_size, offset),
    )

    items = [
        {
            "id": r["id"],
            "task_id": r["task_id"],
            "task_title": r["task_title"],
            "task_description": r["task_description"],
            "task_reward_points": r["task_reward_points"],
            "task_status": r["task_status"],
            "category_name": r["category_name"],
            "creator_name": r["creator_name"],
            "student": {
                "id": r["student_id"],
                "full_name": r["student_name"],
                "email": r["student_email"],
                "student_id_number": r["student_id_number"],
                "department": r["student_department"],
            },
            "submission_notes": r["submission_notes"],
            "evidence_url": r["evidence_url"],
            "evidence_name": r["evidence_name"],
            "evidence_mime": r["evidence_mime"],
            "external_link": r["external_link"],
            "status": r["status"],
            "review_notes": r["review_notes"],
            "reviewer_name": r["reviewer_name"],
            "submitted_at": r["submitted_at"].isoformat(),
            "reviewed_at": r["reviewed_at"].isoformat() if r["reviewed_at"] else None,
        }
        for r in rows
    ]
    return {
        "items": items,
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total": int(total),
            "total_pages": max(1, (int(total) + page_size - 1) // page_size),
        },
    }


def verify_submission(moderator: dict, submission_id: int, notes: str = "", ip_address: str | None = None):
    """Atomically verify task completion and credit reward points exactly once."""
    try:
        with get_conn() as conn:
            sub = fetch_one(
                "SELECT * FROM task_submissions WHERE id = %s FOR UPDATE",
                (submission_id,),
                conn=conn,
            )
            if not sub:
                raise NotFoundError("Submission not found.")
            if sub["status"] != "pending":
                raise ConflictError(f"This submission has already been {sub['status']}.")

            task = fetch_one("SELECT * FROM tasks WHERE id = %s FOR UPDATE", (sub["task_id"],), conn=conn)
            if not task:
                raise NotFoundError("Associated task not found.")
            ensure_transition(task["status"], "completed")

            # Guarantee idempotency before inserting reward ledger row
            existing_credit = fetch_one(
                """
                SELECT id FROM points_transactions
                WHERE task_id = %s AND transaction_type = 'task_reward'
                """,
                (task["id"],),
                conn=conn,
            )
            if existing_credit:
                raise ConflictError("Reward points have already been credited for this task.")

            profile = fetch_one(
                "SELECT * FROM student_profiles WHERE user_id = %s FOR UPDATE",
                (sub["student_id"],),
                conn=conn,
            )
            if not profile:
                raise NotFoundError("Completing student profile not found.")

            points_awarded = int(task["reward_points"])
            new_balance = int(profile["points_balance"]) + points_awarded
            new_lifetime = int(profile["lifetime_points_earned"]) + points_awarded

            execute(
                """
                UPDATE task_submissions
                SET status = 'approved', reviewed_by = %s, review_notes = %s, reviewed_at = NOW()
                WHERE id = %s
                """,
                (moderator["id"], notes or "Completion verified.", submission_id),
                conn=conn,
            )
            execute(
                "UPDATE task_assignments SET status = 'completed', completed_at = NOW() WHERE id = %s",
                (sub["assignment_id"],),
                conn=conn,
            )
            execute(
                "UPDATE tasks SET status = 'completed', completed_at = NOW() WHERE id = %s",
                (task["id"],),
                conn=conn,
            )
            execute(
                """
                UPDATE student_profiles
                SET points_balance = %s,
                    lifetime_points_earned = %s,
                    tasks_completed_count = tasks_completed_count + 1
                WHERE user_id = %s
                """,
                (new_balance, new_lifetime, sub["student_id"]),
                conn=conn,
            )

            ref_code = f"TX-TSK-{task['id']}-{secrets.token_hex(3).upper()}"
            execute(
                """
                INSERT INTO points_transactions (
                    student_id, transaction_type, points_delta, balance_after,
                    task_id, description, reference_code, created_by
                )
                VALUES (%s, 'task_reward', %s, %s, %s, %s, %s, %s)
                """,
                (
                    sub["student_id"],
                    points_awarded,
                    new_balance,
                    task["id"],
                    f"Completed task: {task['title']}",
                    ref_code,
                    moderator["id"],
                ),
                conn=conn,
            )

            execute(
                """
                INSERT INTO moderation_actions (moderator_id, target_type, target_id, task_id, action_type, reason, metadata)
                VALUES (%s, 'submission', %s, %s, 'verify_completion', %s, %s)
                """,
                (
                    moderator["id"],
                    submission_id,
                    task["id"],
                    notes or "Completion proof verified and reward points credited.",
                    Jsonb({"points_awarded": points_awarded, "student_id": sub["student_id"], "reference_code": ref_code}),
                ),
                conn=conn,
            )

            create_notification(
                sub["student_id"],
                f"+{points_awarded} Points Earned!",
                f"Your completion of '{task['title']}' was verified. Your new balance is {new_balance} pts.",
                "points",
                "/student/points",
                conn=conn,
            )
            create_notification(
                task["creator_id"],
                "Task Completed & Verified",
                f"Your posted task '{task['title']}' has been completed and verified by a moderator.",
                "task",
                f"/student/tasks/{task['id']}",
                conn=conn,
            )
            log_activity(
                moderator["id"],
                moderator["role"],
                "completion_verified",
                "task",
                task["id"],
                f"{moderator['full_name']} verified completion of '{task['title']}' (+{points_awarded} pts).",
                {"submission_id": submission_id, "student_id": sub["student_id"], "points_awarded": points_awarded},
                ip_address=ip_address,
                conn=conn,
            )
    except psycopg.errors.UniqueViolation:
        raise ConflictError("Reward points have already been credited for this task.")

    return {
        "submission_id": submission_id,
        "task_id": task["id"],
        "status": "approved",
        "points_awarded": points_awarded,
        "student_new_balance": new_balance,
        "reference_code": ref_code,
    }


def reject_submission(moderator: dict, submission_id: int, data: dict, ip_address: str | None = None):
    notes = require_str(data, "review_notes", "Rejection explanation", min_len=5, max_len=1000)

    with get_conn() as conn:
        sub = fetch_one("SELECT * FROM task_submissions WHERE id = %s FOR UPDATE", (submission_id,), conn=conn)
        if not sub:
            raise NotFoundError("Submission not found.")
        if sub["status"] != "pending":
            raise ConflictError(f"This submission has already been {sub['status']}.")

        task = fetch_one("SELECT * FROM tasks WHERE id = %s FOR UPDATE", (sub["task_id"],), conn=conn)
        if not task:
            raise NotFoundError("Task not found.")
        ensure_transition(task["status"], "in_progress")

        execute(
            """
            UPDATE task_submissions
            SET status = 'rejected', reviewed_by = %s, review_notes = %s, reviewed_at = NOW()
            WHERE id = %s
            """,
            (moderator["id"], notes, submission_id),
            conn=conn,
        )
        execute("UPDATE task_assignments SET status = 'active' WHERE id = %s", (sub["assignment_id"],), conn=conn)
        execute("UPDATE tasks SET status = 'in_progress' WHERE id = %s", (task["id"],), conn=conn)

        execute(
            """
            INSERT INTO moderation_actions (moderator_id, target_type, target_id, task_id, action_type, reason)
            VALUES (%s, 'submission', %s, %s, 'reject_completion', %s)
            """,
            (moderator["id"], submission_id, task["id"], notes),
            conn=conn,
        )
        create_notification(
            sub["student_id"],
            "Completion Needs Revision",
            f"Your proof for '{task['title']}' was not verified yet. Feedback: {notes}",
            "moderation",
            f"/student/tasks/{task['id']}/submit",
            conn=conn,
        )
        log_activity(
            moderator["id"],
            moderator["role"],
            "completion_rejected",
            "submission",
            submission_id,
            f"{moderator['full_name']} returned submission for '{task['title']}' for revision.",
            {"reason": notes},
            ip_address=ip_address,
            conn=conn,
        )

    return {"submission_id": submission_id, "task_id": task["id"], "status": "rejected", "review_notes": notes}


def flag_task(moderator: dict, task_id: int, data: dict, ip_address: str | None = None):
    is_flagged = bool(data.get("is_flagged", True))
    reason = optional_str(data, "reason", 500) or ("Flagged as suspicious activity." if is_flagged else "Flag cleared.")

    with get_conn() as conn:
        task = fetch_one("SELECT * FROM tasks WHERE id = %s FOR UPDATE", (task_id,), conn=conn)
        if not task:
            raise NotFoundError("Task not found.")
        execute(
            "UPDATE tasks SET is_flagged = %s, flag_reason = %s WHERE id = %s",
            (is_flagged, reason if is_flagged else None, task_id),
            conn=conn,
        )
        execute(
            """
            INSERT INTO moderation_actions (moderator_id, target_type, target_id, task_id, action_type, reason)
            VALUES (%s, 'task', %s, %s, %s, %s)
            """,
            (moderator["id"], task_id, task_id, "flag_task" if is_flagged else "unflag_task", reason),
            conn=conn,
        )
        log_activity(
            moderator["id"],
            moderator["role"],
            "task_flagged" if is_flagged else "task_unflagged",
            "task",
            task_id,
            f"{moderator['full_name']} {'flagged' if is_flagged else 'unflagged'} task '{task['title']}'.",
            {"reason": reason},
            ip_address=ip_address,
            conn=conn,
        )
    row = fetch_one(f"{TASK_BASE_SELECT} WHERE t.id = %s", (task_id,))
    return serialize_task(row)


def list_reports(status_filter: str | None, search: str, page: int, page_size: int, offset: int):
    conditions = []
    params = []
    if status_filter in {"open", "investigating", "resolved", "dismissed"}:
        conditions.append("tr.status = %s")
        params.append(status_filter)
    if search:
        like = f"%{search.strip()}%"
        conditions.append("(t.title ILIKE %s OR rep.full_name ILIKE %s OR tr.description ILIKE %s)")
        params.extend([like, like, like])
    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    total = fetch_one(
        f"""
        SELECT COUNT(*) AS total
        FROM task_reports tr
        JOIN tasks t ON t.id = tr.task_id
        JOIN users rep ON rep.id = tr.reporter_id
        {where_sql}
        """,
        tuple(params),
    )["total"]

    rows = fetch_all(
        f"""
        SELECT
            tr.*,
            t.title AS task_title,
            t.status AS task_status,
            t.is_flagged AS task_is_flagged,
            c.name AS category_name,
            creator.full_name AS creator_name,
            rep.full_name AS reporter_name,
            rep.email AS reporter_email,
            handler.full_name AS handler_name
        FROM task_reports tr
        JOIN tasks t ON t.id = tr.task_id
        JOIN task_categories c ON c.id = t.category_id
        JOIN users creator ON creator.id = t.creator_id
        JOIN users rep ON rep.id = tr.reporter_id
        LEFT JOIN users handler ON handler.id = tr.handled_by
        {where_sql}
        ORDER BY
            CASE WHEN tr.status IN ('open', 'investigating') THEN 0 ELSE 1 END,
            tr.created_at DESC
        LIMIT %s OFFSET %s
        """,
        tuple(params) + (page_size, offset),
    )

    items = [
        {
            "id": r["id"],
            "task_id": r["task_id"],
            "task_title": r["task_title"],
            "task_status": r["task_status"],
            "task_is_flagged": bool(r["task_is_flagged"]),
            "category_name": r["category_name"],
            "creator_name": r["creator_name"],
            "reporter_name": r["reporter_name"],
            "reporter_email": r["reporter_email"],
            "reason_category": r["reason_category"],
            "description": r["description"],
            "status": r["status"],
            "handler_name": r["handler_name"],
            "resolution_notes": r["resolution_notes"],
            "resolved_at": r["resolved_at"].isoformat() if r["resolved_at"] else None,
            "created_at": r["created_at"].isoformat(),
        }
        for r in rows
    ]
    return {
        "items": items,
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total": int(total),
            "total_pages": max(1, (int(total) + page_size - 1) // page_size),
        },
    }


def resolve_report(moderator: dict, report_id: int, data: dict, ip_address: str | None = None):
    status = require_enum(data, "status", {"investigating", "resolved", "dismissed"}, "Report status")
    resolution_notes = require_str(data, "resolution_notes", "Resolution notes", min_len=5, max_len=1000)
    remove_task = bool(data.get("remove_task", False))
    flag_reported_task = bool(data.get("flag_task", False))

    with get_conn() as conn:
        report = fetch_one("SELECT * FROM task_reports WHERE id = %s FOR UPDATE", (report_id,), conn=conn)
        if not report:
            raise NotFoundError("Report not found.")
        task = fetch_one("SELECT * FROM tasks WHERE id = %s FOR UPDATE", (report["task_id"],), conn=conn)

        resolved_at_sql = "NOW()" if status in {"resolved", "dismissed"} else "NULL"
        execute(
            f"""
            UPDATE task_reports
            SET status = %s, handled_by = %s, resolution_notes = %s, resolved_at = {resolved_at_sql}
            WHERE id = %s
            """,
            (status, moderator["id"], resolution_notes, report_id),
            conn=conn,
        )

        if task and remove_task and task["status"] not in {"completed", "cancelled"}:
            execute("UPDATE tasks SET status = 'cancelled', cancelled_at = NOW() WHERE id = %s", (task["id"],), conn=conn)
            active_assign = fetch_one(
                "SELECT id, student_id FROM task_assignments WHERE task_id = %s AND status IN ('active', 'submitted')",
                (task["id"],),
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
                    "Assigned Task Removed",
                    f"Task '{task['title']}' was removed following a moderation review.",
                    "moderation",
                    f"/student/tasks/{task['id']}",
                    conn=conn,
                )
            create_notification(
                task["creator_id"],
                "Task Removed After Review",
                f"Your task '{task['title']}' was removed following a report review. Notes: {resolution_notes}",
                "moderation",
                f"/student/tasks/{task['id']}",
                conn=conn,
            )
            execute(
                """
                INSERT INTO moderation_actions (moderator_id, target_type, target_id, task_id, action_type, reason)
                VALUES (%s, 'task', %s, %s, 'remove_task', %s)
                """,
                (moderator["id"], task["id"], task["id"], resolution_notes),
                conn=conn,
            )
        elif task and flag_reported_task:
            execute(
                "UPDATE tasks SET is_flagged = TRUE, flag_reason = %s WHERE id = %s",
                (resolution_notes, task["id"]),
                conn=conn,
            )

        action_type = "resolve_report" if status == "resolved" else "dismiss_report"
        if status in {"resolved", "dismissed"}:
            execute(
                """
                INSERT INTO moderation_actions (moderator_id, target_type, target_id, task_id, action_type, reason)
                VALUES (%s, 'report', %s, %s, %s, %s)
                """,
                (moderator["id"], report_id, report["task_id"], action_type, resolution_notes),
                conn=conn,
            )
            create_notification(
                report["reporter_id"],
                f"Report {status.title()}",
                f"Your report regarding '{task['title'] if task else 'a task'}' has been {status}. Notes: {resolution_notes}",
                "report",
                "/student/notifications",
                conn=conn,
            )

        log_activity(
            moderator["id"],
            moderator["role"],
            f"report_{status}",
            "report",
            report_id,
            f"{moderator['full_name']} marked report #{report_id} as {status}.",
            {"remove_task": remove_task, "flag_task": flag_reported_task},
            ip_address=ip_address,
            conn=conn,
        )

    return {"id": report_id, "status": status, "resolution_notes": resolution_notes}


def list_moderation_history(action_type: str | None, search: str, page: int, page_size: int, offset: int):
    conditions = []
    params = []
    if action_type:
        conditions.append("ma.action_type = %s")
        params.append(action_type)
    if search:
        like = f"%{search.strip()}%"
        conditions.append("(ma.reason ILIKE %s OR u.full_name ILIKE %s OR COALESCE(t.title, '') ILIKE %s)")
        params.extend([like, like, like])
    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    total = fetch_one(
        f"""
        SELECT COUNT(*) AS total
        FROM moderation_actions ma
        JOIN users u ON u.id = ma.moderator_id
        LEFT JOIN tasks t ON t.id = ma.task_id
        {where_sql}
        """,
        tuple(params),
    )["total"]

    rows = fetch_all(
        f"""
        SELECT ma.*, u.full_name AS moderator_name, r.name AS moderator_role, t.title AS task_title
        FROM moderation_actions ma
        JOIN users u ON u.id = ma.moderator_id
        JOIN roles r ON r.id = u.role_id
        LEFT JOIN tasks t ON t.id = ma.task_id
        {where_sql}
        ORDER BY ma.created_at DESC
        LIMIT %s OFFSET %s
        """,
        tuple(params) + (page_size, offset),
    )

    return {
        "items": [
            {
                "id": r["id"],
                "moderator_name": r["moderator_name"],
                "moderator_role": r["moderator_role"],
                "target_type": r["target_type"],
                "target_id": r["target_id"],
                "task_id": r["task_id"],
                "task_title": r["task_title"],
                "action_type": r["action_type"],
                "reason": r["reason"],
                "metadata": r["metadata"],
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
