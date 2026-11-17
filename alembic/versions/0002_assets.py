"""add assets table

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-13
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

UPGRADE_SQL = """CREATE TABLE assets (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    kind VARCHAR(16) NOT NULL,
    name VARCHAR(64) NOT NULL,
    currency CHAR(3) NOT NULL DEFAULT 'CNY',
    value NUMERIC(14, 2) NOT NULL,
    valued_at DATE NOT NULL,
    purchase_price NUMERIC(14, 2) NULL,
    purchased_at DATE NULL,
    note TEXT NULL,
    deleted_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_assets_name_len CHECK (char_length(name) BETWEEN 1 AND 64),
    CONSTRAINT ck_assets_value CHECK (value >= 0),
    CONSTRAINT ck_assets_purchase_price CHECK (purchase_price IS NULL OR purchase_price >= 0),
    CONSTRAINT ck_assets_currency CHECK (char_length(currency) = 3)
);

COMMENT ON TABLE assets IS '固定资产（车、房等）。与流水分开，只记用户自填的估值，不计入结余。';
COMMENT ON COLUMN assets.kind IS '类型码，取值见 constants.ASSET_KINDS。新增类型只改代码，不改表结构。';
COMMENT ON COLUMN assets.value IS '当前估值，用户自填，不是市场报价。';
COMMENT ON COLUMN assets.valued_at IS '估值日期，估值变动时更新。';
COMMENT ON COLUMN assets.purchase_price IS '购入价，可选，用于算账面折损。';
COMMENT ON COLUMN assets.deleted_at IS '软删除时间，非空即对用户不可见。';

CREATE INDEX ix_assets_user_active
    ON assets (user_id, kind)
    WHERE deleted_at IS NULL;

CREATE TRIGGER tr_assets_set_updated_at
BEFORE UPDATE ON assets
FOR EACH ROW
EXECUTE FUNCTION set_updated_at();
"""

DOWNGRADE_SQL = """
DROP TABLE IF EXISTS assets CASCADE;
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
