-- Wafflesome attendance system: PostgreSQL schema (SRS v1.1)
-- Starts empty: no outlets, employees or admins are inserted here.
-- Timestamps are TIMESTAMPTZ (UTC); attendance_date is the 5 AM-5 AM day in Asia/Kolkata.
BEGIN;

CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TYPE user_role         AS ENUM ('employee', 'admin');
CREATE TYPE account_status    AS ENUM ('pending', 'active', 'rejected', 'suspended', 'deactivated');
CREATE TYPE session_status    AS ENUM ('open', 'completed', 'incomplete');
CREATE TYPE session_source    AS ENUM ('app', 'correction');
CREATE TYPE correction_type   AS ENUM ('missed_checkin', 'missed_checkout');
CREATE TYPE request_status    AS ENUM ('pending', 'approved', 'rejected', 'cancelled');
CREATE TYPE face_result       AS ENUM ('matched', 'not_matched', 'not_checked');
CREATE TYPE face_check_mode   AS ENUM ('off', 'record', 'on');
CREATE TYPE sync_status       AS ENUM ('pending', 'synced', 'failed');

-- One row of company-wide settings
CREATE TABLE app_settings (
    id                      SMALLINT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    timezone                TEXT     NOT NULL DEFAULT 'Asia/Kolkata',
    day_start_hour          SMALLINT NOT NULL DEFAULT 5   CHECK (day_start_hour BETWEEN 0 AND 23),
    checkout_cutoff_hours   SMALLINT NOT NULL DEFAULT 14  CHECK (checkout_cutoff_hours BETWEEN 1 AND 23),
    paid_leaves_per_month   SMALLINT NOT NULL DEFAULT 4   CHECK (paid_leaves_per_month >= 0),
    max_leaves_per_outlet   SMALLINT NOT NULL DEFAULT 2   CHECK (max_leaves_per_outlet >= 0),
    payroll_divisor         SMALLINT NOT NULL DEFAULT 26  CHECK (payroll_divisor > 0),
    media_retention_days    SMALLINT NOT NULL DEFAULT 45  CHECK (media_retention_days > 0),
    face_match_pct          SMALLINT NOT NULL DEFAULT 80  CHECK (face_match_pct BETWEEN 1 AND 100)
);
INSERT INTO app_settings DEFAULT VALUES;

CREATE TABLE users (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    phone           VARCHAR(15)    NOT NULL CHECK (phone ~ '^\+[1-9][0-9]{7,13}$'),
    password_hash   TEXT           NOT NULL,
    full_name       VARCHAR(120)   NOT NULL,
    role            user_role      NOT NULL DEFAULT 'employee',
    status          account_status NOT NULL DEFAULT 'pending',
    token_version   INTEGER        NOT NULL DEFAULT 0,  -- raise to log a user out everywhere
    created_at      TIMESTAMPTZ    NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ    NOT NULL DEFAULT now(),
    -- 5 wrong passwords lock the account for 15 minutes
    failed_login_count    SMALLINT    NOT NULL DEFAULT 0,
    locked_until          TIMESTAMPTZ,
    must_change_password  BOOLEAN     NOT NULL DEFAULT FALSE,  -- set when an admin sets the password
    photo_id              TEXT        -- profile photo in private storage, if added
);
-- A rejected or deactivated number may register again
CREATE UNIQUE INDEX uq_users_live_phone ON users (phone)
    WHERE status IN ('pending', 'active', 'suspended');

CREATE TABLE shift_policies (
    id                BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name              VARCHAR(80) NOT NULL UNIQUE,
    required_minutes  INTEGER     NOT NULL CHECK (required_minutes BETWEEN 60 AND 1380),
    red_below_pct     SMALLINT    NOT NULL DEFAULT 75 CHECK (red_below_pct BETWEEN 1 AND 99),
    is_default        BOOLEAN     NOT NULL DEFAULT FALSE,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_one_default_policy ON shift_policies (is_default) WHERE is_default;

-- Every outlet is entered by an admin
CREATE TABLE outlets (
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name             VARCHAR(120)  NOT NULL,
    address          TEXT          NOT NULL,
    latitude         NUMERIC(9,6)  NOT NULL CHECK (latitude  BETWEEN -90  AND 90),
    longitude        NUMERIC(9,6)  NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    radius_m         INTEGER       NOT NULL CHECK (radius_m > 0),
    shift_policy_id  BIGINT        REFERENCES shift_policies(id),
    is_active        BOOLEAN       NOT NULL DEFAULT TRUE,
    created_by       BIGINT        NOT NULL REFERENCES users(id),
    created_at       TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ   NOT NULL DEFAULT now(),
    face_check       face_check_mode NOT NULL DEFAULT 'off'  -- 'record' keeps results without telling staff
);
CREATE UNIQUE INDEX uq_outlets_name ON outlets (lower(name));

-- Created when an admin approves the account
CREATE TABLE employee_profiles (
    user_id         BIGINT PRIMARY KEY REFERENCES users(id),
    employee_code   VARCHAR(20) NOT NULL UNIQUE,
    joining_date    DATE        NOT NULL,
    left_on         DATE        CHECK (left_on >= joining_date),
    approved_by     BIGINT      NOT NULL REFERENCES users(id),
    approved_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    any_outlet      BOOLEAN     NOT NULL DEFAULT FALSE  -- may check in and out at any active outlet
);

-- Dated histories, so old months keep the outlet, shift and salary used at the time.
-- A NULL end date means "still in force". The exclusion rules stop overlaps.
CREATE TABLE outlet_assignments (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id   BIGINT  NOT NULL REFERENCES employee_profiles(user_id),
    outlet_id     BIGINT  NOT NULL REFERENCES outlets(id),
    is_temporary  BOOLEAN NOT NULL DEFAULT FALSE,
    start_date    DATE    NOT NULL,
    end_date      DATE    CHECK (end_date >= start_date),
    assigned_by   BIGINT  NOT NULL REFERENCES users(id),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (NOT is_temporary OR end_date IS NOT NULL),
    EXCLUDE USING gist (employee_id WITH =, (is_temporary::int) WITH =,
                        daterange(start_date, end_date, '[]') WITH &&)
);
CREATE INDEX ix_assignments_outlet ON outlet_assignments (outlet_id, start_date);

-- Employee-level shift override; without one, use the outlet's policy, then the default
CREATE TABLE employee_shift_policies (
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id      BIGINT NOT NULL REFERENCES employee_profiles(user_id),
    shift_policy_id  BIGINT NOT NULL REFERENCES shift_policies(id),
    start_date       DATE   NOT NULL,
    end_date         DATE   CHECK (end_date >= start_date),
    assigned_by      BIGINT NOT NULL REFERENCES users(id),
    EXCLUDE USING gist (employee_id WITH =, daterange(start_date, end_date, '[]') WITH &&)
);

CREATE TABLE salaries (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id     BIGINT        NOT NULL REFERENCES employee_profiles(user_id),
    monthly_amount  NUMERIC(10,2) NOT NULL CHECK (monthly_amount >= 0),
    effective_from  DATE          NOT NULL,
    reason          TEXT          NOT NULL,
    set_by          BIGINT        NOT NULL REFERENCES users(id),
    created_at      TIMESTAMPTZ   NOT NULL DEFAULT now(),
    UNIQUE (employee_id, effective_from)
);

-- A selfie the employee agreed to, for comparing with check-in photos. The row outlives its photo.
CREATE TABLE face_photos (
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id      BIGINT         NOT NULL REFERENCES employee_profiles(user_id),
    photo_id         TEXT,          -- private storage; cleared once the photo is deleted
    status           request_status NOT NULL DEFAULT 'pending',
    consent_version  SMALLINT       NOT NULL,  -- the wording they agreed to
    consented_at     TIMESTAMPTZ    NOT NULL,
    decided_by       BIGINT         REFERENCES users(id),
    decided_at       TIMESTAMPTZ,
    admin_note       TEXT,
    created_at       TIMESTAMPTZ    NOT NULL DEFAULT now(),
    CHECK (photo_id IS NOT NULL OR status IN ('rejected', 'cancelled'))
);
CREATE UNIQUE INDEX uq_live_face_photo
    ON face_photos (employee_id) WHERE status IN ('pending', 'approved');

-- Check-in photos that did not match, per attendance day.
CREATE TABLE face_tries (
    employee_id      BIGINT      NOT NULL REFERENCES employee_profiles(user_id),
    attendance_date  DATE        NOT NULL,
    tries            SMALLINT    NOT NULL CHECK (tries > 0),
    first_at         TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (employee_id, attendance_date)
);

-- One row per employee per attendance day
CREATE TABLE attendance_sessions (
    id                    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id           BIGINT         NOT NULL REFERENCES employee_profiles(user_id),
    outlet_id             BIGINT         NOT NULL REFERENCES outlets(id),
    attendance_date       DATE           NOT NULL,
    status                session_status NOT NULL DEFAULT 'open',
    source                session_source NOT NULL DEFAULT 'app',
    check_in_at           TIMESTAMPTZ    NOT NULL,
    check_out_at          TIMESTAMPTZ,
    check_in_lat          NUMERIC(9,6),  -- coordinates and photo are cleared after 45 days
    check_in_lng          NUMERIC(9,6),
    check_in_distance_m   INTEGER,
    check_in_photo_id     TEXT,
    check_out_lat         NUMERIC(9,6),
    check_out_lng         NUMERIC(9,6),
    check_out_distance_m  INTEGER,
    required_minutes      INTEGER        NOT NULL CHECK (required_minutes > 0),  -- copied from the policy
    red_below_pct         SMALLINT       NOT NULL,                               -- copied from the policy
    worked_minutes        INTEGER GENERATED ALWAYS AS
        (floor(extract(epoch FROM (check_out_at - check_in_at)) / 60)::int) STORED,
    media_purged_at       TIMESTAMPTZ,
    created_at            TIMESTAMPTZ    NOT NULL DEFAULT now(),
    check_out_outlet_id   BIGINT         REFERENCES outlets(id),  -- where the app checkout happened
    face_result           face_result,   -- null when face checking was off
    face_similarity       NUMERIC(5,2),  -- null unless exactly one face was compared
    face_photo_id         BIGINT         REFERENCES face_photos(id),  -- what it was compared with
    face_same_person      BOOLEAN,       -- an admin's own answer
    face_reviewed_by      BIGINT         REFERENCES users(id),
    face_reviewed_at      TIMESTAMPTZ,
    UNIQUE (employee_id, attendance_date),
    CHECK (check_out_at > check_in_at),
    CHECK ((status = 'completed') = (check_out_at IS NOT NULL)),
    CHECK ((face_same_person IS NULL) = (face_reviewed_at IS NULL))
);
CREATE UNIQUE INDEX uq_one_open_session ON attendance_sessions (employee_id) WHERE status = 'open';
CREATE INDEX ix_sessions_outlet_date ON attendance_sessions (outlet_id, attendance_date);
CREATE INDEX ix_sessions_date ON attendance_sessions (attendance_date);

CREATE TABLE attendance_corrections (
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id      BIGINT          NOT NULL REFERENCES employee_profiles(user_id),
    attendance_date  DATE            NOT NULL,
    type             correction_type NOT NULL,
    session_id       BIGINT          REFERENCES attendance_sessions(id),  -- filled on approval of a missed check-in
    requested_in_at  TIMESTAMPTZ,
    requested_out_at TIMESTAMPTZ,
    reason           TEXT            NOT NULL CHECK (length(trim(reason)) > 0),
    status           request_status  NOT NULL DEFAULT 'pending',
    decided_by       BIGINT          REFERENCES users(id),
    decided_at       TIMESTAMPTZ,
    admin_note       TEXT,
    created_at       TIMESTAMPTZ     NOT NULL DEFAULT now(),
    CHECK (type <> 'missed_checkin'  OR requested_in_at IS NOT NULL),
    CHECK (type <> 'missed_checkout' OR (session_id IS NOT NULL AND requested_out_at IS NOT NULL)),
    CHECK (requested_out_at > requested_in_at)
);
CREATE UNIQUE INDEX uq_one_pending_correction
    ON attendance_corrections (employee_id, attendance_date, type) WHERE status = 'pending';

CREATE TABLE leave_requests (
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id      BIGINT         NOT NULL REFERENCES employee_profiles(user_id),
    start_date       DATE           NOT NULL,
    end_date         DATE           NOT NULL CHECK (end_date >= start_date),
    reason           TEXT,
    status           request_status NOT NULL DEFAULT 'pending',
    override_reason  TEXT,          -- required by the API when the outlet limit is exceeded
    decided_by       BIGINT         REFERENCES users(id),
    decided_at       TIMESTAMPTZ,
    admin_note       TEXT,
    created_at       TIMESTAMPTZ    NOT NULL DEFAULT now(),
    EXCLUDE USING gist (employee_id WITH =, daterange(start_date, end_date, '[]') WITH &&)
        WHERE (status IN ('pending', 'approved'))
);

-- One row per approved day; makes limits, balances and salary simple counts
CREATE TABLE leave_days (
    employee_id       BIGINT  NOT NULL REFERENCES employee_profiles(user_id),
    leave_date        DATE    NOT NULL,
    leave_request_id  BIGINT  NOT NULL REFERENCES leave_requests(id),
    outlet_id         BIGINT  NOT NULL REFERENCES outlets(id),
    is_paid           BOOLEAN NOT NULL,
    PRIMARY KEY (employee_id, leave_date)
);
CREATE INDEX ix_leave_days_outlet ON leave_days (outlet_id, leave_date);

-- Only finalized months are stored; open months are calculated live.
-- Reopening keeps the old row and the next finalization adds a new version.
CREATE TABLE monthly_summaries (
    id                 BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id        BIGINT        NOT NULL REFERENCES employee_profiles(user_id),
    month              DATE          NOT NULL CHECK (extract(day FROM month) = 1),
    version            INTEGER       NOT NULL DEFAULT 1,
    outlet_id          BIGINT        NOT NULL REFERENCES outlets(id),
    attendance_days    SMALLINT      NOT NULL,
    full_shift_days    SMALLINT      NOT NULL,
    paid_leave_days    SMALLINT      NOT NULL,
    unpaid_leave_days  SMALLINT      NOT NULL,
    absent_days        SMALLINT      NOT NULL,
    incomplete_days    SMALLINT      NOT NULL,
    worked_minutes     INTEGER       NOT NULL,
    short_minutes      INTEGER       NOT NULL,
    overtime_minutes   INTEGER       NOT NULL,
    net_minutes        INTEGER       GENERATED ALWAYS AS (overtime_minutes - short_minutes) STORED,
    monthly_salary     NUMERIC(10,2) NOT NULL,
    payroll_divisor    SMALLINT      NOT NULL CHECK (payroll_divisor > 0),
    finalized_by       BIGINT        NOT NULL REFERENCES users(id),
    finalized_at       TIMESTAMPTZ   NOT NULL DEFAULT now(),
    reopened_by        BIGINT        REFERENCES users(id),
    reopened_at        TIMESTAMPTZ,
    reopen_reason      TEXT,
    -- monthly_salary is the salary at the end of the month. A joiner, a leaver or a salary change
    -- makes the salary earned differ from it.
    salary_earned      NUMERIC(10,2) NOT NULL,
    required_minutes   INTEGER       NOT NULL,  -- shift time of the completed days
    deduction          NUMERIC(10,2) NOT NULL,
    payable            NUMERIC(10,2) GENERATED ALWAYS AS (salary_earned - deduction) STORED,
    short_deduction    NUMERIC(10,2) NOT NULL DEFAULT 0,  -- the part of deduction for short time
    UNIQUE (employee_id, month, version),
    CHECK (reopened_at IS NULL OR (reopened_by IS NOT NULL AND reopen_reason IS NOT NULL)),
    CONSTRAINT monthly_summaries_deduction_check
        CHECK (deduction >= 0 AND deduction <= salary_earned),
    CONSTRAINT monthly_summaries_short_deduction_check
        CHECK (short_deduction >= 0 AND short_deduction <= deduction)
);
CREATE UNIQUE INDEX uq_one_final_summary ON monthly_summaries (employee_id, month) WHERE reopened_at IS NULL;

CREATE TABLE notifications (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    recipient_id  BIGINT      NOT NULL REFERENCES users(id),
    type          VARCHAR(40) NOT NULL,
    message       TEXT        NOT NULL,
    data          JSONB       NOT NULL DEFAULT '{}',
    read_at       TIMESTAMPTZ,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_notifications_inbox ON notifications (recipient_id, created_at DESC);

CREATE TABLE audit_logs (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    actor_id     BIGINT      REFERENCES users(id),  -- NULL = system job
    action       VARCHAR(60) NOT NULL,
    entity       VARCHAR(40) NOT NULL,
    entity_id    BIGINT      NOT NULL,
    before_data  JSONB,
    after_data   JSONB,
    reason       TEXT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_audit_entity ON audit_logs (entity, entity_id, created_at DESC);

CREATE FUNCTION forbid_audit_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'audit_logs is append-only';
END $$;
CREATE TRIGGER trg_audit_append_only BEFORE UPDATE OR DELETE ON audit_logs
    FOR EACH ROW EXECUTE FUNCTION forbid_audit_change();

-- Work queue for Google Sheets; written in the same transaction as the change
CREATE TABLE sheet_sync_jobs (
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tab              VARCHAR(40) NOT NULL,
    record_key       VARCHAR(80) NOT NULL,
    status           sync_status NOT NULL DEFAULT 'pending',
    attempts         SMALLINT    NOT NULL DEFAULT 0,
    last_error       TEXT,
    last_attempt_at  TIMESTAMPTZ,
    synced_at        TIMESTAMPTZ,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_sync_pending ON sheet_sync_jobs (tab, record_key) WHERE status = 'pending';

COMMIT;
