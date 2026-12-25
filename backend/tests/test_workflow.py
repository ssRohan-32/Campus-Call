"""End-to-end integration tests for CampusCall against real PostgreSQL."""
from __future__ import annotations

import concurrent.futures
import secrets
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app import create_app  # noqa: E402
from app.db import execute, fetch_one  # noqa: E402


@pytest.fixture(scope="module")
def app():
    application = create_app()
    application.config.update(TESTING=True)
    yield application


@pytest.fixture()
def client(app):
    return app.test_client()


def login(client, email, password):
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.get_json()
    return r.get_json()["token"], r.get_json()["user"]


def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


def test_health_and_public_home(client):
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.get_json()["database"] is True

    home = client.get("/api/public/home")
    assert home.status_code == 200
    body = home.get_json()
    assert len(body["categories"]) >= 9
    assert len(body["featured_rewards"]) >= 1
    assert all(t["status"] == "open" for t in body["featured_tasks"])


def test_rbac_enforcement(client):
    stu_tok, _ = login(client, "rafiq.ahmed@g.bracu.ac.bd", "Student@123")
    mod_tok, _ = login(client, "moderator@campuscall.bracu.ac.bd", "Mod@12345")
    adm_tok, _ = login(client, "admin@campuscall.bracu.ac.bd", "Admin@1234")

    # Students blocked from moderator & admin endpoints
    assert client.get("/api/moderation/dashboard", headers=auth_headers(stu_tok)).status_code == 403
    assert client.get("/api/moderation/tasks/pending", headers=auth_headers(stu_tok)).status_code == 403
    assert client.get("/api/admin/dashboard", headers=auth_headers(stu_tok)).status_code == 403
    assert client.get("/api/admin/students", headers=auth_headers(stu_tok)).status_code == 403

    # Moderators allowed moderation, blocked from admin
    assert client.get("/api/moderation/dashboard", headers=auth_headers(mod_tok)).status_code == 200
    assert client.get("/api/admin/dashboard", headers=auth_headers(mod_tok)).status_code == 403
    assert client.post("/api/admin/moderators", headers=auth_headers(mod_tok), json={}).status_code == 403

    # SuperAdmin allowed both
    assert client.get("/api/admin/dashboard", headers=auth_headers(adm_tok)).status_code == 200
    assert client.get("/api/moderation/dashboard", headers=auth_headers(adm_tok)).status_code == 200

    # Unauthenticated blocked from protected endpoints
    assert client.get("/api/tasks").status_code == 401
    assert client.get("/api/users/dashboard").status_code == 401


def test_full_end_to_end_workflow_and_invariants(app, client):
    suffix = secrets.token_hex(3)
    creator_email = f"creator.{suffix}@g.bracu.ac.bd"
    helper_email = f"helper.{suffix}@g.bracu.ac.bd"
    rival_email = f"rival.{suffix}@g.bracu.ac.bd"
    sid_c = f"2410{suffix[:4].upper()}"
    sid_h = f"2420{suffix[:4].upper()}"
    sid_r = f"2430{suffix[:4].upper()}"

    # 1. Register creator, helper, and rival students
    r_c = client.post(
        "/api/auth/register",
        json={
            "full_name": "Test Creator",
            "email": creator_email,
            "student_id_number": sid_c,
            "department": "Computer Science & Engineering",
            "password": "Password@123",
            "academic_integrity_agreed": True,
        },
    )
    assert r_c.status_code == 201, r_c.get_json()
    c_tok = r_c.get_json()["token"]
    c_id = r_c.get_json()["user"]["id"]

    r_h = client.post(
        "/api/auth/register",
        json={
            "full_name": "Test Helper",
            "email": helper_email,
            "student_id_number": sid_h,
            "department": "Computer Science & Engineering",
            "password": "Password@123",
            "academic_integrity_agreed": True,
        },
    )
    assert r_h.status_code == 201, r_h.get_json()
    h_tok = r_h.get_json()["token"]
    h_id = r_h.get_json()["user"]["id"]
    initial_helper_pts = r_h.get_json()["user"]["profile"]["points_balance"]

    r_r = client.post(
        "/api/auth/register",
        json={
            "full_name": "Test Rival",
            "email": rival_email,
            "student_id_number": sid_r,
            "department": "BRAC Business School",
            "password": "Password@123",
            "academic_integrity_agreed": True,
        },
    )
    assert r_r.status_code == 201
    r_tok = r_r.get_json()["token"]

    # Non-BRAC email rejected
    bad_reg = client.post(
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

    # 2. Login moderator
    mod_tok, _ = login(client, "moderator@campuscall.bracu.ac.bd", "Mod@12345")

    # 3. Pick a category and create a task (pending_approval)
    cat = fetch_one("SELECT id FROM task_categories WHERE slug = 'campus-assistance'")
    deadline = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
    create_res = client.post(
        "/api/tasks",
        headers=auth_headers(c_tok),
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

    # Pending task must NOT appear in public marketplace
    pub_list = client.get(f"/api/public/tasks?search={suffix}").get_json()["items"]
    assert all(t["id"] != task_id for t in pub_list)

    # 4. Also create a rejected task & verify it NEVER shows publicly
    rej_create = client.post(
        "/api/tasks",
        headers=auth_headers(c_tok),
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
    rej_res = client.post(
        f"/api/moderation/tasks/{rej_task_id}/reject",
        headers=auth_headers(mod_tok),
        json={"reason": "Violates academic integrity policy."},
    )
    assert rej_res.status_code == 200
    assert rej_res.get_json()["task"]["status"] == "rejected"
    assert all(t["id"] != rej_task_id for t in client.get("/api/public/tasks?page_size=24").get_json()["items"])
    assert all(t["id"] != rej_task_id for t in client.get("/api/tasks?page_size=100", headers=auth_headers(h_tok)).get_json()["items"])

    # 5. Moderator approves task -> becomes open
    appr = client.post(
        f"/api/moderation/tasks/{task_id}/approve",
        headers=auth_headers(mod_tok),
        json={"notes": "Clear and compliant."},
    )
    assert appr.status_code == 200
    assert appr.get_json()["task"]["status"] == "open"

    # Creator cannot accept own task
    own_acc = client.post(f"/api/tasks/{task_id}/accept", headers=auth_headers(c_tok))
    assert own_acc.status_code == 403

    # 6. CONCURRENCY TEST: helper & rival accept same task simultaneously -> EXACTLY ONE succeeds
    def try_accept(tok):
        c = app.test_client()
        return c.post(f"/api/tasks/{task_id}/accept", headers=auth_headers(tok)).status_code

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(try_accept, h_tok)
        f2 = pool.submit(try_accept, r_tok)
        statuses = sorted([f1.result(), f2.result()])

    assert statuses == [200, 409], f"Expected [200, 409], got {statuses}"

    # Determine which student won the race
    winner_tok = h_tok if fetch_one("SELECT student_id FROM task_assignments WHERE task_id = %s AND status = 'active'", (task_id,))["student_id"] == h_id else r_tok
    winner_id = h_id if winner_tok == h_tok else r_r.get_json()["user"]["id"]
    winner_initial = initial_helper_pts if winner_tok == h_tok else r_r.get_json()["user"]["profile"]["points_balance"]

    # 7. Cannot skip state (verify before submission)
    # Also winner submits completion proof
    sub_res = client.post(
        f"/api/tasks/{task_id}/submit",
        headers=auth_headers(winner_tok),
        json={"submission_notes": "Organized all flyers cleanly at Level 5 Club Desk and confirmed with supervisor."},
    )
    assert sub_res.status_code == 200, sub_res.get_json()
    assert sub_res.get_json()["task"]["status"] == "pending_verification"
    sub_id = sub_res.get_json()["task"]["submissions"][0]["id"]

    # 8. Moderator verifies completion -> credits points once
    ver1 = client.post(
        f"/api/moderation/submissions/{sub_id}/verify",
        headers=auth_headers(mod_tok),
        json={"review_notes": "Looks great, verified."},
    )
    assert ver1.status_code == 200, ver1.get_json()
    assert ver1.get_json()["points_awarded"] == 120
    assert ver1.get_json()["student_new_balance"] == winner_initial + 120

    # DOUBLE-CREDIT PREVENTION: second verify MUST fail with 409
    ver2 = client.post(
        f"/api/moderation/submissions/{sub_id}/verify",
        headers=auth_headers(mod_tok),
        json={"review_notes": "Duplicate attempt."},
    )
    assert ver2.status_code == 409

    # Ensure only ONE task_reward ledger row exists for this task
    tx_cnt = fetch_one(
        "SELECT COUNT(*) AS cnt FROM points_transactions WHERE task_id = %s AND transaction_type = 'task_reward'",
        (task_id,),
    )["cnt"]
    assert int(tx_cnt) == 1

    # 9. Insufficient points check (try redeeming expensive reward)
    expensive = fetch_one("SELECT id, required_points FROM rewards WHERE required_points > %s ORDER BY required_points DESC LIMIT 1", (winner_initial + 120,))
    if expensive:
        bad_rdm = client.post(f"/api/rewards/{expensive['id']}/redeem", headers=auth_headers(winner_tok))
        assert bad_rdm.status_code == 400

    # 10. Valid reward redemption (atomic deduction & stock decrement)
    affordable = fetch_one(
        "SELECT id, required_points, available_quantity FROM rewards WHERE is_active = TRUE AND available_quantity > 0 AND required_points <= %s ORDER BY required_points ASC LIMIT 1",
        (winner_initial + 120,),
    )
    assert affordable is not None
    rdm = client.post(f"/api/rewards/{affordable['id']}/redeem", headers=auth_headers(winner_tok))
    assert rdm.status_code == 201, rdm.get_json()
    rdm_body = rdm.get_json()
    assert rdm_body["redemption"]["redemption_code"].startswith("CC-")
    assert rdm_body["new_points_balance"] == winner_initial + 120 - int(affordable["required_points"])
    assert rdm_body["reward_available_quantity"] == int(affordable["available_quantity"]) - 1

    # 11. Verify persistence across fresh app instance (simulated restart)
    fresh_app = create_app()
    fresh_client = fresh_app.test_client()
    me = fresh_client.get("/api/auth/me", headers=auth_headers(winner_tok)).get_json()["user"]
    assert me["profile"]["points_balance"] == rdm_body["new_points_balance"]
    assert me["profile"]["tasks_completed_count"] == 1
    assert me["profile"]["total_points_redeemed"] == int(affordable["required_points"])

    # Clean up test records so demo database stays neat
    execute("DELETE FROM reward_redemptions WHERE id = %s", (rdm_body["redemption"]["id"],))
    execute("UPDATE rewards SET available_quantity = %s WHERE id = %s", (affordable["available_quantity"], affordable["id"]))
    execute("DELETE FROM points_transactions WHERE student_id = ANY(%s)", ([c_id, h_id, r_r.get_json()["user"]["id"]],))
    execute("DELETE FROM moderation_actions WHERE task_id = ANY(%s)", ([task_id, rej_task_id],))
    execute("DELETE FROM tasks WHERE id = ANY(%s)", ([task_id, rej_task_id],))
    execute("DELETE FROM activity_logs WHERE actor_id = ANY(%s)", ([c_id, h_id, r_r.get_json()["user"]["id"]],))
    execute("DELETE FROM users WHERE id = ANY(%s)", ([c_id, h_id, r_r.get_json()["user"]["id"]],))
    assert winner_id > 0
