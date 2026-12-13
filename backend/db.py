import hashlib
import hmac
import json
import os
import re
import secrets
import sys
import time
from getpass import getpass

import sqlalchemy as sa

schema = sa.MetaData()
Column = sa.Column
users = sa.Table(
    "users",
    schema,
    Column("name", sa.Text, primary_key=True),
    Column("role", sa.Text, nullable=False),
    Column("salt", sa.Text, nullable=False),
    Column("digest", sa.Text, nullable=False),
    Column("attempts", sa.Integer, default=0, nullable=False),
    Column("blocked_until", sa.BigInteger, default=0, nullable=False),
)
sessions = sa.Table(
    "sessions",
    schema,
    Column("token_hash", sa.Text, primary_key=True),
    Column("owner", sa.ForeignKey("users.name"), nullable=False),
    Column("expires", sa.BigInteger, nullable=False),
)
projects = sa.Table(
    "projects",
    schema,
    Column("id", sa.Integer, primary_key=True),
    Column("owner", sa.ForeignKey("users.name"), nullable=False),
    Column("name", sa.Text, nullable=False),
    Column("created", sa.BigInteger, nullable=False),
    sa.UniqueConstraint("owner", "name"),
)
events = sa.Table(
    "events",
    schema,
    Column("id", sa.Integer, primary_key=True),
    Column("actor", sa.Text, nullable=False),
    Column("action", sa.Text, nullable=False),
    Column("at", sa.BigInteger, nullable=False),
    Column("signature", sa.Text, nullable=False),
)
workspace = sa.Table(
    "workspace",
    schema,
    Column("project", sa.ForeignKey("projects.id"), primary_key=True),
    Column("revision", sa.Integer, nullable=False),
    Column("data", sa.JSON, nullable=False),
)
version = sa.Table(
    "schema_version", schema, Column("revision", sa.Integer, primary_key=True)
)


def database():
    return sa.create_engine(os.getenv("DATABASE_URL", "sqlite:///aegis.db"))


def migrate(engine):
    with engine.begin() as conn:
        version.create(conn, checkfirst=True)
        revision = conn.scalar(sa.select(version.c.revision))
        if revision is None:
            schema.create_all(conn)
            conn.execute(version.insert().values(revision=2))
        elif revision == 1:
            workspace.create(conn, checkfirst=True)
            conn.execute(version.update().values(revision=2))
        elif revision != 2:
            raise RuntimeError("Unsupported schema revision")
        from .knowledge import initialize

        initialize(conn)
        from .jobs import jobs

        jobs.create(conn, checkfirst=True)
        from .pipelines import tables

        for table in tables:
            table.create(conn, checkfirst=True)


def password_hash(password, salt):
    return hashlib.scrypt(
        password.encode(),
        salt=bytes.fromhex(salt),
        n=2**15,
        r=8,
        p=3,
        maxmem=128 * 1024**2,
    ).hex()


def audit(conn, actor, action):
    key = os.environ["AEGIS_AUDIT_KEY"]
    if len(key) < 32:
        raise RuntimeError("Provide a private audit key of at least 32 characters")
    at = int(time.time())
    payload = json.dumps([actor, action, at]).encode()
    signature = hmac.new(key.encode(), payload, hashlib.sha256).hexdigest()
    conn.execute(
        events.insert().values(actor=actor, action=action, at=at, signature=signature)
    )


def create_user(engine, name, role, password):
    if not re.fullmatch(r"[a-z0-9_.-]{1,64}", name) or role not in ("editor", "viewer"):
        raise ValueError("Use a lowercase username and editor or viewer role")
    if not 14 <= len(password) <= 256:
        raise ValueError("Password must contain 14 to 256 characters")
    salt = secrets.token_hex(16)
    with engine.begin() as conn:
        conn.execute(
            users.insert().values(
                name=name, role=role, salt=salt, digest=password_hash(password, salt)
            )
        )
        audit(conn, name, "account.provisioned." + role)


if __name__ == "__main__":
    engine = database()
    migrate(engine)
    if len(sys.argv) == 3:
        password = getpass("New password: ")
        if password != getpass("Confirm password: "):
            sys.exit("Passwords differ")
        create_user(engine, *sys.argv[1:], password)
    elif len(sys.argv) != 1:
        sys.exit("Usage: python -m backend.db [USERNAME editor|viewer]")
