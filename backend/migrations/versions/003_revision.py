"""Protect questionnaires opened before an edit."""

from alembic import op

revision = "003"
down_revision = "002"


def upgrade():
    op.execute("ALTER TABLE events ADD COLUMN revision integer NOT NULL DEFAULT 1")


def downgrade():
    op.execute("ALTER TABLE events DROP COLUMN revision")
