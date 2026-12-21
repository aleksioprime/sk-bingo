from alembic import op

revision = "001"
down_revision = None


def upgrade():
    op.execute("""CREATE TABLE events (
        code varchar(40) PRIMARY KEY,
        content jsonb NOT NULL,
        state text NOT NULL DEFAULT 'open',
        published boolean NOT NULL DEFAULT true,
        n integer NOT NULL DEFAULT 0,
        counts jsonb NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("""CREATE TABLE submissions (
        event varchar(40) REFERENCES events(code),
        token uuid NOT NULL,
        PRIMARY KEY(event,token)
    )""")
    op.execute("""CREATE TABLE phrases (
        event varchar(40) REFERENCES events(code),
        phrase text NOT NULL,
        approved boolean NOT NULL,
        amount integer NOT NULL DEFAULT 1,
        PRIMARY KEY(event,phrase)
    )""")


def downgrade():
    for table in ("phrases", "submissions", "events"):
        op.drop_table(table)
