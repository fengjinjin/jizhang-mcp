"""restructure assets into asset and liability rows

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-17
"""
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

UPGRADE_SQL = """ALTER TABLE assets
    ADD COLUMN side VARCHAR(16) NOT NULL DEFAULT 'asset',
    ADD COLUMN category_id BIGINT NULL REFERENCES categories (id) ON DELETE RESTRICT,
    ADD COLUMN root_category_id BIGINT NULL REFERENCES categories (id) ON DELETE RESTRICT,
    ADD COLUMN category_path VARCHAR(50) NULL,
    ADD COLUMN nature VARCHAR(16) NULL,
    ADD COLUMN counted BOOLEAN NULL,
    ADD COLUMN attrs JSONB NOT NULL DEFAULT '{}'::jsonb;

UPDATE assets AS a
SET category_id = c.id,
    root_category_id = c.id,
    category_path = c.name,
    nature = CASE WHEN a.kind = 'property' THEN 'immovable' ELSE 'movable' END,
    counted = false
FROM categories AS c
WHERE c.user_id = a.user_id
  AND c.direction = 'asset'
  AND c.parent_id IS NULL
  AND c.deleted_at IS NULL
  AND c.name = CASE a.kind WHEN 'vehicle' THEN '车辆' WHEN 'property' THEN '房产' ELSE '其他' END;

ALTER TABLE assets
    ALTER COLUMN side DROP DEFAULT,
    ALTER COLUMN category_id SET NOT NULL,
    ALTER COLUMN root_category_id SET NOT NULL,
    ALTER COLUMN category_path SET NOT NULL,
    ADD CONSTRAINT ck_assets_side CHECK (side IN ('asset', 'liability')),
    ADD CONSTRAINT ck_assets_nature CHECK (nature IS NULL OR nature IN ('movable', 'immovable')),
    ADD CONSTRAINT ck_assets_side_fields CHECK (
        (side = 'asset' AND nature IS NOT NULL AND counted IS NOT NULL)
        OR (side = 'liability' AND nature IS NULL AND counted IS NULL)
    ),
    ADD CONSTRAINT ck_assets_category_path CHECK (
        char_length(category_path) BETWEEN 1 AND 50
        AND category_path ~ '^[A-Za-z0-9一-龥]{1,16}(-[A-Za-z0-9一-龥]{1,16}){0,2}$'
    ),
    ADD CONSTRAINT ck_assets_attrs_object CHECK (jsonb_typeof(attrs) = 'object');

DROP INDEX IF EXISTS ix_assets_user_active;
ALTER TABLE assets DROP COLUMN kind;

CREATE INDEX ix_assets_user_side
    ON assets (user_id, side, category_path)
    WHERE deleted_at IS NULL;

COMMENT ON TABLE assets IS '资产与欠款。资产记估值，欠款记余额；金额恒非负，方向由 side 决定。与流水分开。';
COMMENT ON COLUMN assets.side IS 'asset 资产，liability 欠款。';
COMMENT ON COLUMN assets.category_id IS '类目节点，方向与 side 一致。';
COMMENT ON COLUMN assets.nature IS '仅资产：movable 动产，immovable 不动产。只是标签，不决定计算。';
COMMENT ON COLUMN assets.counted IS '仅资产：是否参与可支配计算。动产缺省 true，不动产缺省 false，可显式覆盖。';
COMMENT ON COLUMN assets.attrs IS '按类目自定的字段，如面积、车牌、利率、到期日。服务端不解释。';
COMMENT ON COLUMN assets.value IS '估值或欠款余额，非负，单位为该币种元。';
"""

DOWNGRADE_SQL = """DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM assets WHERE side = 'liability') THEN
        RAISE EXCEPTION '存在欠款记录，降级前请先删除 side=liability 的行';
    END IF;
END $$;

ALTER TABLE assets ADD COLUMN kind VARCHAR(16) NULL;
UPDATE assets SET kind = CASE category_path
    WHEN '车辆' THEN 'vehicle'
    WHEN '房产' THEN 'property'
    ELSE 'other'
END;
ALTER TABLE assets ALTER COLUMN kind SET NOT NULL;

DROP INDEX IF EXISTS ix_assets_user_side;
ALTER TABLE assets
    DROP COLUMN side,
    DROP COLUMN category_id,
    DROP COLUMN root_category_id,
    DROP COLUMN category_path,
    DROP COLUMN nature,
    DROP COLUMN counted,
    DROP COLUMN attrs;

CREATE INDEX ix_assets_user_active
    ON assets (user_id, kind)
    WHERE deleted_at IS NULL;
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
