"""Disposable loopback workspace. No customer files, persisted passwords or approved cases."""

import os
import secrets
import socket
import time

import uvicorn

from . import db, quality


def preview():
    os.environ["AEGIS_AUDIT_KEY"] = secrets.token_hex(32)
    os.environ["DATABASE_URL"] = "sqlite://"
    from . import main

    # A unique named in-memory database allows independent worker connections.
    uri = (
        f"sqlite:///file:demo-{secrets.token_hex(8)}?mode=memory&cache=shared&uri=true"
    )
    main.engine = db.sa.create_engine(uri)
    password = secrets.token_urlsafe(12)
    with main.engine.connect(), socket.socket() as sock:
        db.migrate(main.engine)
        db.create_user(main.engine, "demo", "editor", password)
        data = dict(requirements=[], cases=[], runs=[], repairs=[])
        quality.ingest(data, quality.Command(revision=0, source="Transfer sandbox"))
        quality.studio.orchestrate(
            data,
            "Prepare full suite for digital banking",
            quality.design,
            quality.answer,
        )
        with main.engine.begin() as conn:
            pid = conn.execute(
                db.projects.insert().values(
                    owner="demo", name="Digital banking", created=int(time.time())
                )
            ).inserted_primary_key[0]
            conn.execute(
                db.workspace.insert().values(project=pid, data=data, revision=1)
            )
            db.audit(conn, "demo", "preview.created")
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        print(f"http://localhost:{sock.getsockname()[1]}  demo  {password}", flush=True)
        uvicorn.Server(uvicorn.Config(main.app, access_log=False)).run(sockets=[sock])


if __name__ == "__main__":
    preview()
