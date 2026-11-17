"""add optional ledger source key

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-17
"""
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

UPGRADE_SQL = """ALTER TABLE ledger_entries ADD COLUMN source_key VARCHAR(128) NULL;

CREATE UNIQUE INDEX uq_ledger_entries_user_source_key
    ON ledger_entries (user_id, source_key)
    WHERE deleted_at IS NULL AND source_key IS NOT NULL;

COMMENT ON COLUMN ledger_entries.source_key IS '导入来源的稳定标识；同一用户软删除后可复用。';
"""

DOWNGRADE_SQL = """DROP INDEX IF EXISTS uq_ledger_entries_user_source_key;
ALTER TABLE ledger_entries DROP COLUMN source_key;
"""


def _dsn() -> str:
    from jizhang_mcp.config import get_settings

    return get_settings().database_url.replace("+asyncpg", "")


def upgrade() -> None:
    import psycopg2

    with psycopg2.connect(_dsn()) as conn:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(UPGRADE_SQL)


def downgrade() -> None:
    import psycopg2

    with psycopg2.connect(_dsn()) as conn:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(DOWNGRADE_SQL)
