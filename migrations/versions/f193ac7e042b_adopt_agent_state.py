"""Adopt existing agent state tables without destroying legacy data."""
from alembic import op

revision = "f193ac7e042b"
down_revision = "e6f0b2914c73"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
CREATE TABLE IF NOT EXISTS agent_workflow_history (
    user_id VARCHAR(36) NOT NULL,
    thread_id VARCHAR(36) NOT NULL,
    history JSONB NOT NULL DEFAULT '[]'::jsonb,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (user_id, thread_id)
)
""")
    op.execute("""
CREATE TABLE IF NOT EXISTS agent_workflow_runs (
    id UUID PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL,
    thread_id UUID NOT NULL,
    task TEXT NOT NULL,
    status VARCHAR(16) NOT NULL,
    duration_ms DOUBLE PRECISION NOT NULL,
    step_timings JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
)
""")
    op.execute("""
CREATE TABLE IF NOT EXISTS agent_approvals (
    approval_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    task TEXT NOT NULL,
    risk_level TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    decided_at TIMESTAMPTZ,
    decision_reason TEXT,
    consumed_at TIMESTAMPTZ
)
""")
    op.execute("""
CREATE TABLE IF NOT EXISTS prompt_versions (
    id BIGSERIAL PRIMARY KEY,
    user_id TEXT NOT NULL,
    name TEXT NOT NULL,
    version INTEGER NOT NULL,
    template TEXT NOT NULL,
    checksum VARCHAR(64) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(user_id, name, version)
)
""")
    op.execute("""CREATE UNIQUE INDEX IF NOT EXISTS
            idx_prompt_active_version
            ON prompt_versions(user_id, name)
            WHERE is_active = TRUE
        """)
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_agent_workflow_runs_owner_created
        ON agent_workflow_runs (user_id, created_at DESC, id DESC)
    """)
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_agent_approvals_owner_created
        ON agent_approvals (user_id, created_at DESC)
    """)


def downgrade():
    # Earlier releases already use these tables. Never drop user histories,
    # approval records, prompt versions or their existing unique constraint.
    op.execute("DROP INDEX IF EXISTS ix_agent_workflow_runs_owner_created")
    op.execute("DROP INDEX IF EXISTS ix_agent_approvals_owner_created")
