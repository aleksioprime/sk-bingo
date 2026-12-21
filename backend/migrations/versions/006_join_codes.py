"""Unique six-digit participant codes, including events created before this migration."""

from secrets import SystemRandom

from alembic import op
from sqlalchemy import text

revision = "006"
down_revision = "005"


def upgrade():
    op.execute("ALTER TABLE events ADD COLUMN join_code varchar(6)")
    conn = op.get_bind()
    codes = conn.scalars(text("SELECT code FROM events")).all()
    if codes:
        numbers = SystemRandom().sample(range(100000, 1000000), len(codes))
        conn.execute(
            text("UPDATE events SET join_code=:number WHERE code=:code"),
            [{"code": code, "number": str(n)} for code, n in zip(codes, numbers, strict=True)],
        )
    op.execute("""ALTER TABLE events ALTER COLUMN join_code SET NOT NULL,
        ADD CONSTRAINT unique_join_code UNIQUE (join_code),
        ADD CONSTRAINT six_digits CHECK (join_code ~ '^[1-9][0-9]{5}$')""")


def downgrade():
    op.execute("ALTER TABLE events DROP COLUMN join_code")
