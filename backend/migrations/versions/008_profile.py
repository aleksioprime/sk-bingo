"""Names for organizer profiles. Existing logins and credentials stay valid."""

from alembic import op

revision = "008"
down_revision = "007"


def upgrade():
    op.execute("ALTER TABLE users ADD COLUMN display_name varchar(100) NOT NULL DEFAULT ''")


def downgrade():
    op.execute("ALTER TABLE users DROP COLUMN display_name")
