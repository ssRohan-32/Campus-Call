-- CampusCall PostgreSQL Database Schema
-- Normalized schema for BRAC University campus task-sharing & rewards platform

-- Helper trigger function to maintain updated_at timestamps
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 1. Roles
CREATE TABLE IF NOT EXISTS roles (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(32) NOT NULL UNIQUE,
    description     TEXT NOT NULL DEFAULT '',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_roles_name CHECK (name IN ('student', 'moderator', 'superadmin'))
);

-- 2. Users
CREATE TABLE IF NOT EXISTS users (
    id              SERIAL PRIMARY KEY,
    role_id         INTEGER NOT NULL REFERENCES roles(id) ON UPDATE CASCADE,
    full_name       VARCHAR(120) NOT NULL,
    email           VARCHAR(180) NOT NULL UNIQUE,
    password_hash   VARCHAR(255) NOT NULL,
    status          VARCHAR(24) NOT NULL DEFAULT 'active',
    phone           VARCHAR(32),
    avatar_url      TEXT,
    last_login_at   TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_users_status CHECK (status IN ('active', 'suspended'))
);
CREATE INDEX IF NOT EXISTS idx_users_role_id ON users(role_id);
CREATE INDEX IF NOT EXISTS idx_users_status ON users(status);
CREATE INDEX IF NOT EXISTS idx_users_email_lower ON users(LOWER(email));

-- 3. Student Profiles
CREATE TABLE IF NOT EXISTS student_profiles (
    user_id                 INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    student_id_number       VARCHAR(24) NOT NULL UNIQUE,
    department              VARCHAR(120) NOT NULL DEFAULT 'Computer Science & Engineering',
    program                 VARCHAR(120) NOT NULL DEFAULT 'B.Sc. in CSE',
    semester                VARCHAR(40) NOT NULL DEFAULT 'Spring 2026',
    bio                     TEXT NOT NULL DEFAULT '',
    skills                  TEXT[] NOT NULL DEFAULT '{}',
    points_balance          INTEGER NOT NULL DEFAULT 0,
    lifetime_points_earned  INTEGER NOT NULL DEFAULT 0,
    total_points_redeemed   INTEGER NOT NULL DEFAULT 0,
    tasks_completed_count   INTEGER NOT NULL DEFAULT 0,
    tasks_posted_count      INTEGER NOT NULL DEFAULT 0,
    academic_integrity_agreed BOOLEAN NOT NULL DEFAULT TRUE,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_points_balance_non_negative CHECK (points_balance >= 0),
    CONSTRAINT chk_lifetime_earned_non_negative CHECK (lifetime_points_earned >= 0),
    CONSTRAINT chk_total_redeemed_non_negative CHECK (total_points_redeemed >= 0),
    CONSTRAINT chk_tasks_completed_non_negative CHECK (tasks_completed_count >= 0),
    CONSTRAINT chk_tasks_posted_non_negative CHECK (tasks_posted_count >= 0)
);
CREATE INDEX IF NOT EXISTS idx_student_profiles_dept ON student_profiles(department);

-- 4. Task Categories
CREATE TABLE IF NOT EXISTS task_categories (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(80) NOT NULL UNIQUE,
    slug            VARCHAR(96) NOT NULL UNIQUE,
    description     TEXT NOT NULL DEFAULT '',
    icon            VARCHAR(40) NOT NULL DEFAULT 'clipboard-list',
    is_academic     BOOLEAN NOT NULL DEFAULT FALSE,
    min_points      INTEGER NOT NULL DEFAULT 10,
    max_points      INTEGER NOT NULL DEFAULT 500,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    display_order   INTEGER NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_cat_points_range CHECK (min_points >= 1 AND max_points >= min_points)
);

-- 5. Tasks
CREATE TABLE IF NOT EXISTS tasks (
    id                          SERIAL PRIMARY KEY,
    creator_id                  INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    category_id                 INTEGER NOT NULL REFERENCES task_categories(id) ON DELETE RESTRICT,
    title                       VARCHAR(160) NOT NULL,
    description                 TEXT NOT NULL,
    reward_points               INTEGER NOT NULL,
    deadline                    TIMESTAMPTZ NOT NULL,
    location_type               VARCHAR(20) NOT NULL DEFAULT 'campus',
    location_details            VARCHAR(200) NOT NULL,
    status                      VARCHAR(32) NOT NULL DEFAULT 'pending_approval',
    academic_integrity_declared BOOLEAN NOT NULL DEFAULT FALSE,
    attachment_url              TEXT,
    attachment_name             VARCHAR(255),
    attachment_mime             VARCHAR(120),
    rejection_reason            TEXT,
    is_flagged                  BOOLEAN NOT NULL DEFAULT FALSE,
    flag_reason                 TEXT,
    is_featured                 BOOLEAN NOT NULL DEFAULT FALSE,
    approved_by                 INTEGER REFERENCES users(id) ON DELETE SET NULL,
    approved_at                 TIMESTAMPTZ,
    completed_at                TIMESTAMPTZ,
    cancelled_at                TIMESTAMPTZ,
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_tasks_reward_points_positive CHECK (reward_points > 0),
    CONSTRAINT chk_tasks_location_type CHECK (location_type IN ('campus', 'online', 'hybrid')),
    CONSTRAINT chk_tasks_status CHECK (status IN (
        'pending_approval',
        'rejected',
        'open',
        'in_progress',
        'pending_verification',
        'completed',
        'cancelled'
    ))
);
CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
CREATE INDEX IF NOT EXISTS idx_tasks_category_id ON tasks(category_id);
CREATE INDEX IF NOT EXISTS idx_tasks_creator_id ON tasks(creator_id);
CREATE INDEX IF NOT EXISTS idx_tasks_deadline ON tasks(deadline);
CREATE INDEX IF NOT EXISTS idx_tasks_featured ON tasks(is_featured) WHERE status = 'open';
CREATE INDEX IF NOT EXISTS idx_tasks_created_at ON tasks(created_at DESC);

-- 6. Task Assignments
-- Partial unique index guarantees at most one active/submitted/completed assignment per task.
CREATE TABLE IF NOT EXISTS task_assignments (
    id              SERIAL PRIMARY KEY,
    task_id         INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    student_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    status          VARCHAR(24) NOT NULL DEFAULT 'active',
    accepted_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    released_at     TIMESTAMPTZ,
    completed_at    TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_assignment_status CHECK (status IN ('active', 'submitted', 'completed', 'released', 'cancelled'))
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_task_single_active_assignment
    ON task_assignments(task_id)
    WHERE status IN ('active', 'submitted', 'completed');
CREATE INDEX IF NOT EXISTS idx_task_assignments_student ON task_assignments(student_id);
CREATE INDEX IF NOT EXISTS idx_task_assignments_task ON task_assignments(task_id);

-- 7. Task Submissions
CREATE TABLE IF NOT EXISTS task_submissions (
    id                  SERIAL PRIMARY KEY,
    task_id             INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    assignment_id       INTEGER NOT NULL REFERENCES task_assignments(id) ON DELETE CASCADE,
    student_id          INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    submission_notes    TEXT NOT NULL,
    evidence_url        TEXT,
    evidence_name       VARCHAR(255),
    evidence_mime       VARCHAR(120),
    external_link       TEXT,
    status              VARCHAR(24) NOT NULL DEFAULT 'pending',
    reviewed_by         INTEGER REFERENCES users(id) ON DELETE SET NULL,
    review_notes        TEXT,
    reviewed_at         TIMESTAMPTZ,
    submitted_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_submission_status CHECK (status IN ('pending', 'approved', 'rejected'))
);
CREATE INDEX IF NOT EXISTS idx_task_submissions_status ON task_submissions(status);
CREATE INDEX IF NOT EXISTS idx_task_submissions_task ON task_submissions(task_id);
CREATE INDEX IF NOT EXISTS idx_task_submissions_student ON task_submissions(student_id);

-- 8. Moderation Actions
CREATE TABLE IF NOT EXISTS moderation_actions (
    id              SERIAL PRIMARY KEY,
    moderator_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    target_type     VARCHAR(24) NOT NULL,
    target_id       INTEGER NOT NULL,
    task_id         INTEGER REFERENCES tasks(id) ON DELETE SET NULL,
    action_type     VARCHAR(40) NOT NULL,
    reason          TEXT NOT NULL DEFAULT '',
    metadata        JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_mod_target_type CHECK (target_type IN ('task', 'submission', 'report', 'user')),
    CONSTRAINT chk_mod_action_type CHECK (action_type IN (
        'approve_task',
        'reject_task',
        'verify_completion',
        'reject_completion',
        'remove_task',
        'flag_task',
        'unflag_task',
        'resolve_report',
        'dismiss_report',
        'suspend_user',
        'reactivate_user'
    ))
);
CREATE INDEX IF NOT EXISTS idx_moderation_actions_moderator ON moderation_actions(moderator_id);
CREATE INDEX IF NOT EXISTS idx_moderation_actions_task ON moderation_actions(task_id);
CREATE INDEX IF NOT EXISTS idx_moderation_actions_created ON moderation_actions(created_at DESC);

-- 9. Task Reports
CREATE TABLE IF NOT EXISTS task_reports (
    id                  SERIAL PRIMARY KEY,
    task_id             INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    reporter_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    reason_category     VARCHAR(40) NOT NULL,
    description         TEXT NOT NULL,
    status              VARCHAR(24) NOT NULL DEFAULT 'open',
    handled_by          INTEGER REFERENCES users(id) ON DELETE SET NULL,
    resolution_notes    TEXT,
    resolved_at         TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_report_reason CHECK (reason_category IN (
        'inappropriate', 'academic_dishonesty', 'spam', 'misleading', 'safety', 'other'
    )),
    CONSTRAINT chk_report_status CHECK (status IN ('open', 'investigating', 'resolved', 'dismissed'))
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_task_report_open_per_user
    ON task_reports(task_id, reporter_id)
    WHERE status IN ('open', 'investigating');
CREATE INDEX IF NOT EXISTS idx_task_reports_status ON task_reports(status);
CREATE INDEX IF NOT EXISTS idx_task_reports_task ON task_reports(task_id);

-- 10. Business Partners
CREATE TABLE IF NOT EXISTS business_partners (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(140) NOT NULL UNIQUE,
    category        VARCHAR(80) NOT NULL,
    description     TEXT NOT NULL DEFAULT '',
    logo_url        TEXT,
    website_url     TEXT,
    contact_email   VARCHAR(180),
    contact_phone   VARCHAR(40),
    address         TEXT NOT NULL DEFAULT '',
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 11. Rewards
CREATE TABLE IF NOT EXISTS rewards (
    id                      SERIAL PRIMARY KEY,
    partner_id              INTEGER NOT NULL REFERENCES business_partners(id) ON DELETE RESTRICT,
    name                    VARCHAR(160) NOT NULL,
    description             TEXT NOT NULL,
    image_url               TEXT,
    required_points         INTEGER NOT NULL,
    total_quantity          INTEGER NOT NULL,
    available_quantity      INTEGER NOT NULL,
    expiration_date         DATE,
    terms_and_conditions    TEXT NOT NULL DEFAULT '',
    is_featured             BOOLEAN NOT NULL DEFAULT FALSE,
    is_active               BOOLEAN NOT NULL DEFAULT TRUE,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_rewards_points_positive CHECK (required_points > 0),
    CONSTRAINT chk_rewards_total_qty CHECK (total_quantity >= 0),
    CONSTRAINT chk_rewards_avail_qty CHECK (available_quantity >= 0 AND available_quantity <= total_quantity)
);
CREATE INDEX IF NOT EXISTS idx_rewards_partner ON rewards(partner_id);
CREATE INDEX IF NOT EXISTS idx_rewards_active ON rewards(is_active);
CREATE INDEX IF NOT EXISTS idx_rewards_featured ON rewards(is_featured) WHERE is_active = TRUE;

-- 12. Reward Redemptions
CREATE TABLE IF NOT EXISTS reward_redemptions (
    id                  SERIAL PRIMARY KEY,
    reward_id           INTEGER NOT NULL REFERENCES rewards(id) ON DELETE RESTRICT,
    student_id          INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    points_spent        INTEGER NOT NULL,
    redemption_code     VARCHAR(40) NOT NULL UNIQUE,
    status              VARCHAR(24) NOT NULL DEFAULT 'active',
    redeemed_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    used_at             TIMESTAMPTZ,
    expires_at          DATE,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_redemption_points_positive CHECK (points_spent > 0),
    CONSTRAINT chk_redemption_status CHECK (status IN ('active', 'used', 'expired', 'cancelled'))
);
CREATE INDEX IF NOT EXISTS idx_redemptions_student ON reward_redemptions(student_id);
CREATE INDEX IF NOT EXISTS idx_redemptions_reward ON reward_redemptions(reward_id);
CREATE INDEX IF NOT EXISTS idx_redemptions_code ON reward_redemptions(redemption_code);

-- 13. Points Transactions
-- Partial unique index guarantees points can NEVER be credited twice for the same task.
CREATE TABLE IF NOT EXISTS points_transactions (
    id                  SERIAL PRIMARY KEY,
    student_id          INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    transaction_type    VARCHAR(32) NOT NULL,
    points_delta        INTEGER NOT NULL,
    balance_after       INTEGER NOT NULL,
    task_id             INTEGER REFERENCES tasks(id) ON DELETE SET NULL,
    redemption_id       INTEGER REFERENCES reward_redemptions(id) ON DELETE SET NULL,
    description         TEXT NOT NULL,
    reference_code      VARCHAR(60) NOT NULL UNIQUE,
    created_by          INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_tx_type CHECK (transaction_type IN (
        'task_reward', 'reward_redemption', 'admin_adjustment', 'bonus', 'refund'
    )),
    CONSTRAINT chk_tx_nonzero CHECK (points_delta <> 0),
    CONSTRAINT chk_tx_balance_non_negative CHECK (balance_after >= 0)
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_single_task_reward_credit
    ON points_transactions(task_id)
    WHERE transaction_type = 'task_reward' AND task_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_points_tx_student ON points_transactions(student_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_points_tx_type ON points_transactions(transaction_type);

-- 14. Notifications
CREATE TABLE IF NOT EXISTS notifications (
    id              SERIAL PRIMARY KEY,
    user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title           VARCHAR(160) NOT NULL,
    message         TEXT NOT NULL,
    type            VARCHAR(24) NOT NULL DEFAULT 'system',
    link_url        TEXT,
    is_read         BOOLEAN NOT NULL DEFAULT FALSE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_notification_type CHECK (type IN ('task', 'moderation', 'points', 'reward', 'report', 'system'))
);
CREATE INDEX IF NOT EXISTS idx_notifications_user_unread ON notifications(user_id, is_read, created_at DESC);

-- 15. Activity Logs
CREATE TABLE IF NOT EXISTS activity_logs (
    id              SERIAL PRIMARY KEY,
    actor_id        INTEGER REFERENCES users(id) ON DELETE SET NULL,
    actor_role      VARCHAR(32),
    action          VARCHAR(80) NOT NULL,
    entity_type     VARCHAR(40) NOT NULL,
    entity_id       INTEGER,
    summary         TEXT NOT NULL,
    details         JSONB NOT NULL DEFAULT '{}'::jsonb,
    ip_address      VARCHAR(64),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_activity_logs_created ON activity_logs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_activity_logs_actor ON activity_logs(actor_id);
CREATE INDEX IF NOT EXISTS idx_activity_logs_entity ON activity_logs(entity_type, entity_id);

-- 16. Platform Settings
CREATE TABLE IF NOT EXISTS platform_settings (
    id              SERIAL PRIMARY KEY,
    setting_key     VARCHAR(100) NOT NULL UNIQUE,
    setting_value   TEXT NOT NULL,
    value_type      VARCHAR(20) NOT NULL DEFAULT 'string',
    category        VARCHAR(40) NOT NULL DEFAULT 'general',
    description     TEXT NOT NULL DEFAULT '',
    updated_by      INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_setting_value_type CHECK (value_type IN ('string', 'number', 'boolean', 'json'))
);

-- 17. Contact Messages (for public Contact page form persistence)
CREATE TABLE IF NOT EXISTS contact_messages (
    id              SERIAL PRIMARY KEY,
    full_name       VARCHAR(120) NOT NULL,
    email           VARCHAR(180) NOT NULL,
    subject         VARCHAR(180) NOT NULL,
    message         TEXT NOT NULL,
    status          VARCHAR(24) NOT NULL DEFAULT 'new',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_contact_status CHECK (status IN ('new', 'reviewed', 'archived'))
);

-- Attach updated_at triggers idempotently
DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY[
        'roles', 'users', 'student_profiles', 'task_categories', 'tasks',
        'task_assignments', 'task_submissions', 'moderation_actions',
        'task_reports', 'business_partners', 'rewards', 'reward_redemptions',
        'points_transactions', 'notifications', 'activity_logs',
        'platform_settings', 'contact_messages'
    ] LOOP
        EXECUTE format('DROP TRIGGER IF EXISTS trg_%I_updated_at ON %I;', tbl, tbl);
        EXECUTE format(
            'CREATE TRIGGER trg_%I_updated_at BEFORE UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION set_updated_at();',
            tbl, tbl
        );
    END LOOP;
END $$;
