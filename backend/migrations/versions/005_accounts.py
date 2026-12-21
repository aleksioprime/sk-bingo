"""Registered organizers, individual catalog selection and expiring sessions."""

import os

from alembic import op
from argon2 import PasswordHasher
from sqlalchemy import text

revision = "005"
down_revision = "004"


def upgrade():
    admin, moderator = os.environ["ADMIN_KEY"], os.environ["MODERATOR_KEY"]
    if min(len(admin), len(moderator)) < 12 or admin == moderator:
        raise ValueError("Укажите разные начальные пароли длиной от 12 символов")
    op.execute("""CREATE TABLE users (
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        login varchar(40) UNIQUE NOT NULL,
        password_hash text NOT NULL,
        is_admin boolean NOT NULL DEFAULT false,
        is_active boolean NOT NULL DEFAULT true,
        moderator_for bigint REFERENCES users(id),
        selected varchar(40) REFERENCES events(code) ON DELETE SET NULL,
        CHECK (NOT is_admin OR moderator_for IS NULL)
    )""")
    hasher = PasswordHasher()
    conn = op.get_bind()
    conn.execute(
        text("""INSERT INTO users(login,password_hash,is_admin,selected)
        SELECT 'admin',:hash,true,selected FROM catalog"""),
        {"hash": hasher.hash(admin)},
    )
    conn.execute(
        text("""INSERT INTO users(login,password_hash,moderator_for)
        SELECT 'moderator',:hash,id FROM users WHERE login='admin'"""),
        {"hash": hasher.hash(moderator)},
    )
    op.execute("ALTER TABLE events ADD COLUMN owner_id bigint REFERENCES users(id)")
    op.execute("UPDATE events SET owner_id=(SELECT id FROM users WHERE login='admin')")
    op.execute("ALTER TABLE events ALTER COLUMN owner_id SET NOT NULL")
    op.execute("CREATE INDEX events_owner ON events(owner_id)")
    op.execute("""CREATE TABLE sessions(
        digest text PRIMARY KEY, user_id bigint NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        expires_at timestamptz NOT NULL DEFAULT now()+interval '12 hours'
    )""")
    op.execute("DROP TABLE catalog")


def downgrade():
    op.execute(
        "CREATE TABLE catalog (singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton), selected varchar(40) REFERENCES events(code) ON DELETE SET NULL)"
    )
    op.execute("INSERT INTO catalog(selected) SELECT selected FROM users WHERE login='admin'")
    op.execute("ALTER TABLE events DROP COLUMN owner_id")
    op.execute("DROP TABLE sessions")
    op.execute("DROP TABLE users")
