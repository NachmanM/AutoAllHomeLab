CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE TABLE activity_log (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    timestamp    TIMESTAMPTZ NOT NULL DEFAULT now(),
    service      TEXT NOT NULL,
    action       TEXT NOT NULL,
    entity_type  TEXT,
    entity_id    UUID,
    status       TEXT NOT NULL CHECK (status IN ('started','success','failed','skipped')),
    payload      JSONB,
    result       JSONB,
    duration_ms  INTEGER,
    error        TEXT,
    request_id   TEXT,
    task_id      TEXT
);
CREATE INDEX idx_activity_log_timestamp ON activity_log (timestamp DESC);
CREATE INDEX idx_activity_log_service   ON activity_log (service);
CREATE INDEX idx_activity_log_status    ON activity_log (status);
CREATE INDEX idx_activity_log_entity    ON activity_log (entity_type, entity_id);

CREATE TABLE applications (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company         TEXT NOT NULL,
    role_title      TEXT NOT NULL,
    job_url         TEXT,
    job_description TEXT,
    status          TEXT NOT NULL DEFAULT 'discovered'
                    CHECK (status IN (
                        'discovered','researched','applied',
                        'followed_up','responded','closed'
                    )),
    cv_version      TEXT,
    connection_name TEXT,
    outreach_sent   BOOLEAN NOT NULL DEFAULT false,
    source          TEXT,
    applied_at      TIMESTAMPTZ,
    notes           TEXT,
    raw_data        JSONB,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$ BEGIN NEW.updated_at = now(); RETURN NEW; END; $$
LANGUAGE plpgsql;

CREATE TRIGGER applications_updated_at
BEFORE UPDATE ON applications
FOR EACH ROW EXECUTE FUNCTION set_updated_at();
