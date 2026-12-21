"""Separate editable templates from immutable questionnaires used by participants."""

from alembic import op

revision = "007"
down_revision = "006"


def upgrade():
    op.execute("""CREATE TABLE templates (
        code varchar(40) PRIMARY KEY,
        content jsonb NOT NULL,
        revision integer NOT NULL DEFAULT 1,
        state text NOT NULL DEFAULT 'open',
        published boolean NOT NULL DEFAULT true,
        listed boolean NOT NULL DEFAULT true,
        owner_id bigint NOT NULL REFERENCES users(id),
        created_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("CREATE INDEX templates_owner ON templates(owner_id)")
    # The old load tester used reserved random event names and archived its fixtures.
    op.execute("""INSERT INTO templates(code,content,revision,state,published,listed,owner_id,created_at)
        SELECT code,content,revision,state,published,listed,owner_id,created_at FROM events
        WHERE NOT (code ~ '^load-[a-f0-9]{10}$' AND state='archived' AND NOT published)""")
    op.execute("ALTER TABLE users DROP CONSTRAINT users_selected_fkey")
    op.execute("UPDATE users SET selected=NULL WHERE selected NOT IN (SELECT code FROM templates)")
    op.execute(
        "ALTER TABLE users ADD FOREIGN KEY (selected) REFERENCES templates(code) ON DELETE SET NULL"
    )
    op.execute("""ALTER TABLE events ADD COLUMN template_code varchar(40) REFERENCES templates(code),
        ADD COLUMN ended_at timestamptz""")
    op.execute("CREATE INDEX runs_by_template ON events(template_code,created_at DESC)")
    # Preserve real results on installations which have already collected submissions.
    # Empty pre-launch records and synthetic data remain detached, with retired codes.
    op.execute("""UPDATE events SET template_code=code
        WHERE n>0 AND code IN (SELECT code FROM templates)""")


def downgrade():
    op.execute("""DO $$ BEGIN
        IF EXISTS(SELECT FROM events WHERE template_code IS NOT NULL AND template_code<>code)
            OR EXISTS(SELECT FROM templates t LEFT JOIN events e ON t.code=e.code
                WHERE e.code IS NULL OR e.content<>t.content OR e.revision<>t.revision
                OR e.state<>t.state OR e.listed<>t.listed OR e.published<>t.published) THEN
            RAISE EXCEPTION 'Cannot merge sessions and templates without losing data';
        END IF;
    END $$""")
    op.execute("ALTER TABLE users DROP CONSTRAINT users_selected_fkey")
    op.execute(
        "ALTER TABLE users ADD FOREIGN KEY (selected) REFERENCES events(code) ON DELETE SET NULL"
    )
    op.execute("ALTER TABLE events DROP COLUMN template_code, DROP COLUMN ended_at")
    op.execute("DROP TABLE templates")
