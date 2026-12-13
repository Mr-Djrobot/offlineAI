"""Persistent single-process loopback evaluation using only synthetic fixtures."""

import os
import secrets
import socket
import time
from pathlib import Path
import uvicorn


def launch():
    root = Path(__file__).resolve().parents[1] / ".pilot"
    root.mkdir(exist_ok=True)
    key = root / "workflow.key"
    if not key.exists():
        with key.open("x") as dest:
            dest.write(secrets.token_hex(32))
    os.environ.update(
        AEGIS_AUDIT_KEY=key.read_text(),
        DATABASE_URL="sqlite:///" + (root / "workflow.db").as_posix(),
        AEGIS_DESKTOP="1",
    )
    from . import main, db, quality, pipelines

    engine = main.engine
    db.migrate(engine)
    with engine.begin() as c:
        for r in c.execute(
            db.sa.select(pipelines.runs).where(
                pipelines.runs.c.status.in_(["Queued", "Running"])
            )
        ).all():
            ctx = r.payload
            ctx["error"] = (
                "Server restarted. Review evidence before submitting another run."
            )
            pipelines.persist(c, r, ctx, "Failed")
        user = c.scalar(db.sa.select(db.users.c.name).where(db.users.c.name == "demo"))
    if not user:
        password = secrets.token_urlsafe(14)
        db.create_user(engine, "demo", "editor", password)
        print("First sign-in · demo · " + password, flush=True)
        data = dict(requirements=[], cases=[], runs=[], repairs=[])
        quality.ingest(data, quality.Command(revision=0, source="Transfer sandbox"))
        quality.design(data, policy="rules")
        with engine.begin() as c:
            pid = c.execute(
                db.projects.insert().values(
                    owner="demo", name="Digital banking", created=int(time.time())
                )
            ).inserted_primary_key[0]
            c.execute(db.workspace.insert().values(project=pid, data=data, revision=1))
            db.audit(c, "demo", "pilot.created")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", int(os.getenv("AEGIS_PORT", "60638"))))
        sock.listen()
        print(f"http://localhost:{sock.getsockname()[1]}", flush=True)
        uvicorn.Server(uvicorn.Config(main.app, access_log=False)).run(sockets=[sock])


if __name__ == "__main__":
    launch()
