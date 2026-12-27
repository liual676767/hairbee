-- 发小蜜第五阶段：个人中心增量建表迁移（仅 uc_ 表，不删除/修改任何已有表）
-- 适用于 PostgreSQL + SQLAlchemy 2.x。所有语句均为 IF NOT EXISTS，可重复执行。
-- 注意：本文件不会执行 DROP / TRUNCATE，也不创建或修改其他模块的表。

CREATE TABLE IF NOT EXISTS uc_account_deletion_audit (
	id VARCHAR(36) NOT NULL, 
	deleted_counts JSON NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS uc_coupon_templates (
	id VARCHAR(36) NOT NULL, 
	code VARCHAR(32) NOT NULL, 
	title VARCHAR(60) NOT NULL, 
	description VARCHAR(200) NOT NULL, 
	coupon_type VARCHAR(16) NOT NULL, 
	amount_cents INTEGER NOT NULL, 
	min_spend_cents INTEGER NOT NULL, 
	valid_days INTEGER NOT NULL, 
	stock INTEGER NOT NULL, 
	claimed_count INTEGER NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	sort_order INTEGER NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS uc_membership_plans (
	code VARCHAR(24) NOT NULL, 
	name VARCHAR(40) NOT NULL, 
	tier VARCHAR(16) NOT NULL, 
	price_cents INTEGER NOT NULL, 
	original_price_cents INTEGER NOT NULL, 
	duration_days INTEGER NOT NULL, 
	benefits JSON NOT NULL, 
	badge VARCHAR(24) NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	sort_order INTEGER NOT NULL, 
	PRIMARY KEY (code)
);

CREATE TABLE IF NOT EXISTS uc_users (
	id VARCHAR(36) NOT NULL, 
	username VARCHAR(32) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	nickname VARCHAR(40) NOT NULL, 
	avatar VARCHAR(24) NOT NULL, 
	gender VARCHAR(16) NOT NULL, 
	birthday DATE, 
	hair_type VARCHAR(24) NOT NULL, 
	scalp_type VARCHAR(24) NOT NULL, 
	bio VARCHAR(200) NOT NULL, 
	phone VARCHAR(20), 
	phone_verified_at TIMESTAMP WITHOUT TIME ZONE, 
	status VARCHAR(16) NOT NULL, 
	invite_code_used VARCHAR(16), 
	last_login_at TIMESTAMP WITHOUT TIME ZONE, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS uc_care_plans (
	id VARCHAR(36) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	title VARCHAR(40) NOT NULL, 
	goal VARCHAR(24) NOT NULL, 
	start_date DATE NOT NULL, 
	duration_days INTEGER NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	completed_at TIMESTAMP WITHOUT TIME ZONE, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES uc_users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS uc_data_deletion_requests (
	id VARCHAR(36) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	scopes JSON NOT NULL, 
	deleted_counts JSON NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	completed_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES uc_users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS uc_favorites (
	id VARCHAR(36) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	item_type VARCHAR(16) NOT NULL, 
	item_id VARCHAR(64) NOT NULL, 
	title VARCHAR(80) NOT NULL, 
	subtitle VARCHAR(200) NOT NULL, 
	meta JSON NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_uc_fav_user_item UNIQUE (user_id, item_type, item_id), 
	FOREIGN KEY(user_id) REFERENCES uc_users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS uc_feedback (
	id VARCHAR(36) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	category VARCHAR(24) NOT NULL, 
	content TEXT NOT NULL, 
	contact VARCHAR(60) NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	reply TEXT, 
	replied_at TIMESTAMP WITHOUT TIME ZONE, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES uc_users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS uc_invite_codes (
	user_id VARCHAR(36) NOT NULL, 
	code VARCHAR(16) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (user_id), 
	FOREIGN KEY(user_id) REFERENCES uc_users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS uc_invite_records (
	id VARCHAR(36) NOT NULL, 
	inviter_id VARCHAR(36) NOT NULL, 
	invitee_user_id VARCHAR(36), 
	invitee_label VARCHAR(40) NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	reward_status VARCHAR(16) NOT NULL, 
	reward_points INTEGER NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(inviter_id) REFERENCES uc_users (id) ON DELETE CASCADE, 
	UNIQUE (invitee_user_id), 
	FOREIGN KEY(invitee_user_id) REFERENCES uc_users (id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS uc_memberships (
	user_id VARCHAR(36) NOT NULL, 
	plan_code VARCHAR(24) NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	started_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	auto_renew BOOLEAN NOT NULL, 
	source VARCHAR(24) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (user_id), 
	FOREIGN KEY(user_id) REFERENCES uc_users (id) ON DELETE CASCADE, 
	FOREIGN KEY(plan_code) REFERENCES uc_membership_plans (code) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS uc_notifications (
	id VARCHAR(36) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	category VARCHAR(24) NOT NULL, 
	title VARCHAR(80) NOT NULL, 
	body VARCHAR(400) NOT NULL, 
	link VARCHAR(120), 
	is_read BOOLEAN NOT NULL, 
	read_at TIMESTAMP WITHOUT TIME ZONE, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES uc_users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS uc_point_accounts (
	user_id VARCHAR(36) NOT NULL, 
	balance INTEGER NOT NULL, 
	total_earned INTEGER NOT NULL, 
	total_spent INTEGER NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (user_id), 
	FOREIGN KEY(user_id) REFERENCES uc_users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS uc_point_ledger (
	id VARCHAR(36) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	amount INTEGER NOT NULL, 
	balance_after INTEGER NOT NULL, 
	entry_type VARCHAR(24) NOT NULL, 
	title VARCHAR(80) NOT NULL, 
	ref_type VARCHAR(24), 
	ref_id VARCHAR(64), 
	idempotency_key VARCHAR(128) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_uc_ledger_idempotency UNIQUE (idempotency_key), 
	FOREIGN KEY(user_id) REFERENCES uc_users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS uc_privacy_consents (
	id VARCHAR(36) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	consent_type VARCHAR(40) NOT NULL, 
	version VARCHAR(20) NOT NULL, 
	granted BOOLEAN NOT NULL, 
	granted_at TIMESTAMP WITHOUT TIME ZONE, 
	revoked_at TIMESTAMP WITHOUT TIME ZONE, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_uc_consent_user_type UNIQUE (user_id, consent_type), 
	FOREIGN KEY(user_id) REFERENCES uc_users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS uc_reports (
	id VARCHAR(36) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	title VARCHAR(80) NOT NULL, 
	source VARCHAR(24) NOT NULL, 
	source_ref VARCHAR(64), 
	report_date DATE NOT NULL, 
	overall_score INTEGER NOT NULL, 
	metrics JSON NOT NULL, 
	summary TEXT NOT NULL, 
	recommendations JSON NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES uc_users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS uc_streak_reward_claims (
	id VARCHAR(36) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	milestone INTEGER NOT NULL, 
	points INTEGER NOT NULL, 
	claimed_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_uc_streak_claim_user_milestone UNIQUE (user_id, milestone), 
	FOREIGN KEY(user_id) REFERENCES uc_users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS uc_tokens (
	id VARCHAR(36) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	revoked_at TIMESTAMP WITHOUT TIME ZONE, 
	user_agent VARCHAR(200) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES uc_users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS uc_user_coupons (
	id VARCHAR(36) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	template_id VARCHAR(36) NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	source VARCHAR(24) NOT NULL, 
	claimed_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	used_at TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_uc_coupon_user_template UNIQUE (user_id, template_id), 
	FOREIGN KEY(user_id) REFERENCES uc_users (id) ON DELETE CASCADE, 
	FOREIGN KEY(template_id) REFERENCES uc_coupon_templates (id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS uc_verification_codes (
	id VARCHAR(36) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	phone VARCHAR(20) NOT NULL, 
	purpose VARCHAR(24) NOT NULL, 
	code_hash VARCHAR(64) NOT NULL, 
	expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	consumed_at TIMESTAMP WITHOUT TIME ZONE, 
	attempts INTEGER NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES uc_users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS uc_care_tasks (
	id VARCHAR(36) NOT NULL, 
	plan_id VARCHAR(36) NOT NULL, 
	day_number INTEGER NOT NULL, 
	title VARCHAR(60) NOT NULL, 
	description VARCHAR(200) NOT NULL, 
	category VARCHAR(24) NOT NULL, 
	points INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_uc_task_plan_day UNIQUE (plan_id, day_number), 
	FOREIGN KEY(plan_id) REFERENCES uc_care_plans (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS uc_checkins (
	id VARCHAR(36) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	plan_id VARCHAR(36), 
	day_number INTEGER, 
	checkin_date DATE NOT NULL, 
	note VARCHAR(200) NOT NULL, 
	points_awarded INTEGER NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_uc_checkin_user_date UNIQUE (user_id, checkin_date), 
	FOREIGN KEY(user_id) REFERENCES uc_users (id) ON DELETE CASCADE, 
	FOREIGN KEY(plan_id) REFERENCES uc_care_plans (id) ON DELETE SET NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS ix_uc_coupon_templates_code ON uc_coupon_templates (code);

CREATE UNIQUE INDEX IF NOT EXISTS ix_uc_users_phone ON uc_users (phone);
CREATE INDEX IF NOT EXISTS ix_uc_users_status ON uc_users (status);
CREATE UNIQUE INDEX IF NOT EXISTS ix_uc_users_username ON uc_users (username);

CREATE INDEX IF NOT EXISTS ix_uc_care_plans_user_id ON uc_care_plans (user_id);
CREATE INDEX IF NOT EXISTS ix_uc_care_plans_user_status ON uc_care_plans (user_id, status);

CREATE INDEX IF NOT EXISTS ix_uc_data_deletion_requests_user_id ON uc_data_deletion_requests (user_id);

CREATE INDEX IF NOT EXISTS ix_uc_favorites_user_id ON uc_favorites (user_id);

CREATE INDEX IF NOT EXISTS ix_uc_feedback_user_id ON uc_feedback (user_id);

CREATE UNIQUE INDEX IF NOT EXISTS ix_uc_invite_codes_code ON uc_invite_codes (code);

CREATE INDEX IF NOT EXISTS ix_uc_invite_inviter_created ON uc_invite_records (inviter_id, created_at);
CREATE INDEX IF NOT EXISTS ix_uc_invite_records_inviter_id ON uc_invite_records (inviter_id);

CREATE INDEX IF NOT EXISTS ix_uc_notifications_user_created ON uc_notifications (user_id, created_at);
CREATE INDEX IF NOT EXISTS ix_uc_notifications_user_id ON uc_notifications (user_id);

CREATE INDEX IF NOT EXISTS ix_uc_ledger_user_created ON uc_point_ledger (user_id, created_at);
CREATE INDEX IF NOT EXISTS ix_uc_point_ledger_user_id ON uc_point_ledger (user_id);

CREATE INDEX IF NOT EXISTS ix_uc_privacy_consents_user_id ON uc_privacy_consents (user_id);

CREATE INDEX IF NOT EXISTS ix_uc_reports_user_date ON uc_reports (user_id, report_date);
CREATE INDEX IF NOT EXISTS ix_uc_reports_user_id ON uc_reports (user_id);

CREATE INDEX IF NOT EXISTS ix_uc_streak_reward_claims_user_id ON uc_streak_reward_claims (user_id);

CREATE INDEX IF NOT EXISTS ix_uc_tokens_user_id ON uc_tokens (user_id);

CREATE INDEX IF NOT EXISTS ix_uc_user_coupons_template_id ON uc_user_coupons (template_id);
CREATE INDEX IF NOT EXISTS ix_uc_user_coupons_user_id ON uc_user_coupons (user_id);
CREATE INDEX IF NOT EXISTS ix_uc_user_coupons_user_status ON uc_user_coupons (user_id, status);

CREATE INDEX IF NOT EXISTS ix_uc_codes_user_purpose ON uc_verification_codes (user_id, purpose, created_at);
CREATE INDEX IF NOT EXISTS ix_uc_verification_codes_user_id ON uc_verification_codes (user_id);

CREATE INDEX IF NOT EXISTS ix_uc_care_tasks_plan_id ON uc_care_tasks (plan_id);

CREATE INDEX IF NOT EXISTS ix_uc_checkin_user_date ON uc_checkins (user_id, checkin_date);
CREATE INDEX IF NOT EXISTS ix_uc_checkins_plan_id ON uc_checkins (plan_id);
CREATE INDEX IF NOT EXISTS ix_uc_checkins_user_id ON uc_checkins (user_id);

-- Phase 3: one explicitly selected task set per user and local calendar day.
CREATE TABLE IF NOT EXISTS uc_daily_tasks (
    user_id VARCHAR(36) NOT NULL REFERENCES uc_users(id) ON DELETE CASCADE,
    task_date DATE NOT NULL,
    done JSON NOT NULL,
    PRIMARY KEY (user_id, task_date)
);


CREATE TABLE IF NOT EXISTS uc_care_journals (
    checkin_id VARCHAR(36) PRIMARY KEY REFERENCES uc_checkins(id) ON DELETE CASCADE,
    details JSON NOT NULL
);


CREATE TABLE IF NOT EXISTS uc_advisor_sessions (
    user_id VARCHAR(36) NOT NULL REFERENCES uc_users(id) ON DELETE CASCADE,
    session_id VARCHAR(64) NOT NULL,
    messages JSON NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    PRIMARY KEY (user_id, session_id)
);
