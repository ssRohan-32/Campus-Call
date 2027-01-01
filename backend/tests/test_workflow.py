"""End-to-end workflow integration tests for CampusCall against real PostgreSQL."""
from __future__ import annotations

import concurrent.futures
import secrets
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from psycopg.types.json import Jsonb

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app import create_app  # noqa: E402
from app.db import execute, fetch_all, fetch_one  # noqa: E402
from app.security.authentication.two_factor import TOTP_PERIOD, compute_totp_code, decrypt_totp_secret  # noqa: E402


@pytest.fixture(scope="module")
def app():
    application = create_app()
    application.config.update(TESTING=True)
    orig_rows = fetch_all(
        """
        SELECT user_id, totp_enabled, totp_secret_enc, totp_pending_secret_enc,
               totp_last_timestep, totp_failed_attempts, totp_locked_until,
               recovery_codes_hashes, recovery_codes_remaining
        FROM user_security
        """
    )
    yield application
    for r in orig_rows:
        execute(
            """
            UPDATE user_security
            SET totp_enabled = %s,
                totp_secret_enc = %s,
                totp_pending_secret_enc = %s,
                totp_last_timestep = %s,
                totp_failed_attempts = %s,
                totp_locked_until = %s,
                recovery_codes_hashes = %s,
                recovery_codes_remaining = %s
            WHERE user_id = %s
            """,
            (
                r["totp_enabled"],
                Jsonb(r["totp_secret_enc"]) if r["totp_secret_enc"] is not None else None,
                Jsonb(r["totp_pending_secret_enc"]) if r["totp_pending_secret_enc"] is not None else None,
                r["totp_last_timestep"],
                r["totp_failed_attempts"],
                r["totp_locked_until"],
                Jsonb(r["recovery_codes_hashes"] or []),
                r["recovery_codes_remaining"],
                r["user_id"],
            ),
        )


@pytest.fixture()
def client(app):
    return app.test_client()


def csrf_headers(c):
    ck = c.get_cookie("cc_csrf_token")
    return {"X-CSRF-Token": ck.value} if ck else {}


def register_with_2fa(app, payload):
    c = app.test_client()
    r = c.post("/api/auth/register", json=payload)
    assert r.status_code == 201, r.get_json()
    body = r.get_json()
    assert body["requires_2fa_enrollment"] is True
    assert c.get_cookie("cc_access_token") is None
    otp = compute_totp_code(body["secret_manual_entry"], int(time.time() // TOTP_PERIOD))
    v = c.post("/api/auth/2fa/verify-enrollment", json={"challenge_id": body["challenge_id"], "otp_code": otp})
    assert v.status_code == 200, v.get_json()
    return c, v.get_json()["user"]


def login_as(app, email, password):
    c = app.test_client()
    r = c.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.get_json()
    body = r.get_json()
    assert c.get_cookie("cc_access_token") is None
    if body.get("requires_2fa_enrollment"):
        otp = compute_totp_code(body["secret_manual_entry"], int(time.time() // TOTP_PERIOD))
        v = c.post("/api/auth/2fa/verify-enrollment", json={"challenge_id": body["challenge_id"], "otp_code": otp})
        assert v.status_code == 200, v.get_json()
        return c, v.get_json()["user"]
    chl_row = fetch_one("SELECT user_id FROM auth_challenges WHERE challenge_id = %s", (body["challenge_id"],))
    sec_row = fetch_one("SELECT totp_secret_enc FROM user_security WHERE user_id = %s", (chl_row["user_id"],))
    execute("UPDATE user_security SET totp_last_timestep = NULL WHERE user_id = %s", (chl_row["user_id"],))
    secret_b32 = decrypt_totp_secret(chl_row["user_id"], sec_row["totp_secret_enc"])
    otp = compute_totp_code(secret_b32, int(time.time() // TOTP_PERIOD))
    v = c.post("/api/auth/login/verify-2fa", json={"challenge_id": body["challenge_id"], "otp_code": otp})
    assert v.status_code == 200, v.get_json()
    return c, v.get_json()["user"]


def test_health_and_public_home(client):
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.get_json()["database"] is True

    home = client.get("/api/public/home")
    assert home.status_code == 200
    body = home.get_json()
    assert len(body["categories"]) >= 9
    assert len(body["featured_rewards"]) >= 1
    assert all(t["status"] == "open" and t["title"] != "[ENCRYPTED]" for t in body["featured_tasks"])


def test_rbac_enforcement(app, client):
    stu_c, _ = login_as(app, "rafiq.ahmed@g.bracu.ac.bd", "Student@123")
    mod_c, _ = login_as(app, "moderator@campuscall.bracu.ac.bd", "Mod@12345")
    adm_c, _ = login_as(app, "admin@campuscall.bracu.ac.bd", "Admin@1234")

    # Students blocked from moderator, admin & security admin endpoints
    assert stu_c.get("/api/moderation/dashboard").status_code == 403
    assert stu_c.get("/api/moderation/tasks/pending").status_code == 403
    assert stu_c.get("/api/admin/dashboard").status_code == 403
    assert stu_c.get("/api/admin/students").status_code == 403
    assert stu_c.get("/api/security/overview").status_code == 403

    # Moderators allowed moderation, blocked from admin & security admin
    assert mod_c.get("/api/moderation/dashboard").status_code == 200
    assert mod_c.get("/api/admin/dashboard").status_code == 403
    assert mod_c.get("/api/security/keys").status_code == 403

    # SuperAdmin allowed all
    assert adm_c.get("/api/admin/dashboard").status_code == 200
    assert adm_c.get("/api/moderation/dashboard").status_code == 200
    assert adm_c.get("/api/security/overview").status_code == 200

    # Unauthenticated blocked
    assert client.get("/api/tasks").status_code == 401
    assert client.get("/api/users/dashboard").status_code == 401


def test_full_end_to_end_workflow_and_invariants(app):
    suffix = secrets.token_hex(3)
    creator_email = f"creator.{suffix}@g.bracu.ac.bd"
    helper_email = f"helper.{suffix}@g.bracu.ac.bd"
    rival_email = f"rival.{suffix}@g.bracu.ac.bd"
    sid_c = f"2410{suffix[:4].upper()}"
    sid_h = f"2420{suffix[:4].upper()}"
    sid_r = f"2430{suffix[:4].upper()}"

    c_client, c_user = register_with_2fa(
        app,
        {
            "full_name": "Test Creator",
            "email": creator_email,
            "student_id_number": sid_c,
            "department": "Computer Science & Engineering",
            "password": "Password@123",
            "academic_integrity_agreed": True,
        },
    )
    c_id = c_user["id"]

    h_client, h_user = register_with_2fa(
        app,
        {
            "full_name": "Test Helper",
            "email": helper_email,
            "student_id_number": sid_h,
            "department": "Computer Science & Engineering",
            "password": "Password@123",
            "academic_integrity_agreed": True,
        },
    )
    h_id = h_user["id"]
    initial_helper_pts = h_user["profile"]["points_balance"]

    r_client, r_user = register_with_2fa(
        app,
        {
            "full_name": "Test Rival",
            "email": rival_email,
            "student_id_number": sid_r,
            "department": "BRAC Business School",
            "password": "Password@123",
            "academic_integrity_agreed": True,
        },
    )
    r_id = r_user["id"]

    # Non-BRAC email rejected
    bad_reg = app.test_client().post(
        "/api/auth/register",
        json={
            "full_name": "Outsider",
            "email": "user@gmail.com",
            "student_id_number": "99999999",
            "password": "Password@123",
            "academic_integrity_agreed": True,
        },
    )
    assert bad_reg.status_code == 400

    mod_client, _ = login_as(app, "moderator@campuscall.bracu.ac.bd", "Mod@12345")

    cat = fetch_one("SELECT id FROM task_categories WHERE slug = 'campus-assistance'")
    deadline = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
    create_res = c_client.post(
        "/api/tasks",
        headers=csrf_headers(c_client),
        json={
            "title": f"E2E Workflow Test Task {suffix}",
            "description": "Help organize sample study club flyers near the level 5 student desk for an afternoon meetup.",
            "category_id": cat["id"],
            "reward_points": 120,
            "deadline": deadline,
            "location_type": "campus",
            "location_details": "Level 5 Club Desk",
        },
    )
    assert create_res.status_code == 201, create_res.get_json()
    task_id = create_res.get_json()["task"]["id"]
    assert create_res.get_json()["task"]["status"] == "pending_approval"

    # Pending task must NOT appear publicly
    pub_list = app.test_client().get(f"/api/public/tasks?search={suffix}").get_json()["items"]
    assert all(t["id"] != task_id for t in pub_list)

    # Rejected task must NOT appear publicly
    rej_create = c_client.post(
        "/api/tasks",
        headers=csrf_headers(c_client),
        json={
            "title": f"Disallowed Task {suffix}",
            "description": "Please write my graded assignment report and send the completed document tonight.",
            "category_id": cat["id"],
            "reward_points": 100,
            "deadline": deadline,
            "location_type": "online",
            "location_details": "Online",
        },
    )
    rej_task_id = rej_create.get_json()["task"]["id"]
    rej_res = mod_client.post(
        f"/api/moderation/tasks/{rej_task_id}/reject",
        headers=csrf_headers(mod_client),
        json={"reason": "Violates academic integrity policy."},
    )
    assert rej_res.status_code == 200
    assert all(t["id"] != rej_task_id for t in app.test_client().get("/api/public/tasks?page_size=24").get_json()["items"])

    # Moderator approves
    appr = mod_client.post(
        f"/api/moderation/tasks/{task_id}/approve",
        headers=csrf_headers(mod_client),
        json={"notes": "Clear and compliant."},
    )
    assert appr.status_code == 200
    assert appr.get_json()["task"]["status"] == "open"

    # Creator cannot accept own task
    assert c_client.post(f"/api/tasks/{task_id}/accept", headers=csrf_headers(c_client)).status_code == 403

    # Concurrency test: extract cookies into two independent clients
    h_tok = h_client.get_cookie("cc_access_token").value
    r_tok = r_client.get_cookie("cc_access_token").value

    def try_accept(tok):
        c = app.test_client()
        return c.post(f"/api/tasks/{task_id}/accept", headers={"Authorization": f"Bearer {tok}"}).status_code

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(try_accept, h_tok)
        f2 = pool.submit(try_accept, r_tok)
        statuses = sorted([f1.result(), f2.result()])
    assert statuses == [200, 409], f"Expected [200, 409], got {statuses}"

    winner_id = fetch_one("SELECT student_id FROM task_assignments WHERE task_id = %s AND status = 'active'", (task_id,))["student_id"]
    winner_client = h_client if winner_id == h_id else r_client
    winner_initial = initial_helper_pts if winner_id == h_id else r_user["profile"]["points_balance"]

    sub_res = winner_client.post(
        f"/api/tasks/{task_id}/submit",
        headers=csrf_headers(winner_client),
        json={"submission_notes": "Organized all flyers cleanly at Level 5 Club Desk and confirmed with supervisor."},
    )
    assert sub_res.status_code == 200, sub_res.get_json()
    sub_id = sub_res.get_json()["task"]["submissions"][0]["id"]

    ver1 = mod_client.post(
        f"/api/moderation/submissions/{sub_id}/verify",
        headers=csrf_headers(mod_client),
        json={"review_notes": "Looks great, verified."},
    )
    assert ver1.status_code == 200, ver1.get_json()
    assert ver1.get_json()["student_new_balance"] == winner_initial + 120

    # Duplicate verification blocked (409)
    assert mod_client.post(
        f"/api/moderation/submissions/{sub_id}/verify",
        headers=csrf_headers(mod_client),
        json={"review_notes": "Duplicate attempt."},
    ).status_code == 409

    # Insufficient points blocked
    expensive = fetch_one("SELECT id FROM rewards WHERE required_points > %s ORDER BY required_points DESC LIMIT 1", (winner_initial + 120,))
    if expensive:
        assert winner_client.post(f"/api/rewards/{expensive['id']}/redeem", headers=csrf_headers(winner_client)).status_code == 400

    # Atomic redemption
    affordable = fetch_one("SELECT id, required_points, available_quantity FROM rewards WHERE is_active = TRUE AND available_quantity > 0 AND required_points <= %s ORDER BY required_points ASC LIMIT 1", (winner_initial + 120,))
    rdm = winner_client.post(f"/api/rewards/{affordable['id']}/redeem", headers=csrf_headers(winner_client))
    assert rdm.status_code == 201, rdm.get_json()
    rdm_body = rdm.get_json()
    assert rdm_body["redemption"]["redemption_code"].startswith("CC-")

    # Cleanup
    execute("DELETE FROM reward_redemptions WHERE id = %s", (rdm_body["redemption"]["id"],))
    execute("UPDATE rewards SET available_quantity = %s WHERE id = %s", (affordable["available_quantity"], affordable["id"]))
    execute("DELETE FROM points_transactions WHERE student_id = ANY(%s)", ([c_id, h_id, r_id],))
    execute("DELETE FROM moderation_actions WHERE task_id = ANY(%s)", ([task_id, rej_task_id],))
    execute("DELETE FROM encrypted_records WHERE entity_type = 'tasks' AND entity_id = ANY(%s)", ([str(task_id), str(rej_task_id)],))
    execute("DELETE FROM tasks WHERE id = ANY(%s)", ([task_id, rej_task_id],))
    execute("DELETE FROM encrypted_records WHERE entity_type IN ('users','student_profiles') AND entity_id = ANY(%s)", ([str(c_id), str(h_id), str(r_id)],))
    execute("DELETE FROM activity_logs WHERE actor_id = ANY(%s)", ([c_id, h_id, r_id],))
    execute("DELETE FROM users WHERE id = ANY(%s)", ([c_id, h_id, r_id],))
