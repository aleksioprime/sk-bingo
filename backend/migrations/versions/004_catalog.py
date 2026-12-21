"""Public directory and optional organizer selection."""

from alembic import op

revision = "004"
down_revision = "003"


def upgrade():
    op.execute("ALTER TABLE events ADD COLUMN listed boolean NOT NULL DEFAULT true")
    op.execute("""CREATE TABLE catalog (
        singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
        selected varchar(40) REFERENCES events(code) ON DELETE SET NULL
    )""")
    op.execute("INSERT INTO catalog DEFAULT VALUES")


def downgrade():
    op.execute("DROP TABLE catalog")
    op.execute("ALTER TABLE events DROP COLUMN listed")
