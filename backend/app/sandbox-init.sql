\getenv sandbox_token QUERYFLIGHT_SANDBOX_INSTANCE_TOKEN
BEGIN;
CREATE SCHEMA qf_control;
CREATE TABLE qf_control.instance_identity (
  singleton boolean PRIMARY KEY CHECK (singleton),
  instance_token text NOT NULL,
  service_role name NOT NULL
);
INSERT INTO qf_control.instance_identity(singleton, instance_token, service_role)
VALUES (true, :'sandbox_token', current_user);
CREATE TABLE qf_control.sandboxes (
  sandbox_id uuid PRIMARY KEY,
  database_name name NOT NULL UNIQUE,
  source text NOT NULL CHECK (source IN ('managed_demo', 'external')),
  schema_name name NOT NULL,
  state text NOT NULL CHECK (state IN ('creating', 'ready', 'failed', 'deleting', 'deleted')),
  report jsonb NOT NULL,
  error varchar(500),
  token_hash text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE UNIQUE INDEX one_active_sandbox ON qf_control.sandboxes ((true))
WHERE state <> 'deleted';
COMMIT;
