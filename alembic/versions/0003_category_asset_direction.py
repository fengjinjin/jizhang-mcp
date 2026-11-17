"""allow asset and liability category directions

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-17
"""
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

UPGRADE_SQL = """ALTER TABLE categories DROP CONSTRAINT ck_categories_direction;
ALTER TABLE categories ADD CONSTRAINT ck_categories_direction
    CHECK (direction IN ('expense', 'income', 'asset', 'liability'));

INSERT INTO categories (user_id, direction, parent_id, level, name, is_system, sort_order)
SELECT u.id, d.direction, NULL, 1, d.name, true, d.ord
FROM users u
CROSS JOIN (VALUES
    ('asset', '存款', 0),
    ('asset', '公积金', 1),
    ('asset', '车辆', 2),
    ('asset', '房产', 3),
    ('asset', '借出', 4),
    ('asset', '押金', 5),
    ('asset', '其他', 6),
    ('liability', '借款', 0),
    ('liability', '信用卡', 1),
    ('liability', '其他', 2)
) AS d (direction, name, ord)
WHERE NOT EXISTS (
    SELECT 1 FROM categories c
    WHERE c.user_id = u.id
      AND c.direction = d.direction
      AND c.parent_id IS NULL
      AND c.deleted_at IS NULL
      AND LOWER(c.name) = LOWER(d.name)
);
"""

DOWNGRADE_SQL = """DELETE FROM categories WHERE direction IN ('asset', 'liability');
ALTER TABLE categories DROP CONSTRAINT ck_categories_direction;
ALTER TABLE categories ADD CONSTRAINT ck_categories_direction
    CHECK (direction IN ('expense', 'income'));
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
