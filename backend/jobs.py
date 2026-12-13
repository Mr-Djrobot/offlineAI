"""Reserve one immutable approval per project revision before any worker launch."""

import hashlib
import os
import secrets
import time
from concurrent.futures import ThreadPoolExecutor

import sqlalchemy as sa
from celery import Celery
from fastapi import HTTPException

from .db import audit, database, schema, workspace

jobs = sa.Table(
    "execution_jobs",
    schema,
    sa.Column("id", sa.String(48), primary_key=True),
    sa.Column("project", sa.Integer, nullable=False),
    sa.Column("revision", sa.Integer, nullable=False),
    sa.Column("actor", sa.Text, nullable=False),
    sa.Column("snapshot", sa.JSON, nullable=False),
    sa.Column("digest", sa.Text, nullable=False),
    sa.Column("status", sa.Text, nullable=False),
    sa.Column("created", sa.BigInteger, nullable=False),
    sa.Column("evidence", sa.JSON),
    sa.UniqueConstraint("project", "revision"),
)

queue = Celery("aegis", broker=os.getenv("AEGIS_BROKER", "memory://"))
local_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="browser")
queue.conf.update(
    task_serializer="json",
    accept_content=["json"],
    task_ignore_result=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_default_queue="browser",
    broker_connection_retry_on_startup=True,
    task_publish_retry=False,
)


def sha(source):
    return hashlib.sha256(source.encode()).hexdigest()


def enqueue(engine, pid, rev, case, user, digest):
    from .quality import require, scripts

    require(
        case["approved"] and case["amount"] is not None,
        "Approve an executable case first.",
        409,
    )
    source = scripts(case)[case.get("language", "Playwright")]
    require(sha(source) == digest, "Review the current script before running.", 409)
    job_id = secrets.token_hex(20)
    with engine.begin() as conn:
        updated = conn.execute(
            workspace.update()
            .where(workspace.c.project == pid, workspace.c.revision == rev)
            .values(revision=rev + 1)
        )
        require(
            updated.rowcount == 1, "Project changed. Refresh before execution.", 409
        )
        conn.execute(
            jobs.insert().values(
                id=job_id,
                project=pid,
                revision=rev,
                actor=user,
                snapshot={**case, "scripts": scripts(case)},
                digest=digest,
                status="queued",
                created=int(time.time()),
            )
        )
        audit(conn, user, f"job.{job_id}.approved.{digest}")
    if os.getenv("AEGIS_BROKER"):
        try:
            run.delay(job_id)
        except Exception:
            fail(engine, job_id, "queued")
            raise HTTPException(
                503, "Queue unavailable. Refresh and review job status."
            )
    else:
        local_worker.submit(perform, engine, job_id)
    return {"job": job_id}


def fail(engine, job_id, expected):
    with engine.begin() as conn:
        conn.execute(
            jobs.update()
            .where(jobs.c.id == job_id, jobs.c.status == expected)
            .values(status="failed")
        )


def perform(engine, job_id):
    from .quality import execute, scripts

    with engine.begin() as conn:
        item = conn.execute(
            jobs.update()
            .where(jobs.c.id == job_id, jobs.c.status == "queued")
            .values(status="running")
            .returning(jobs)
        ).first()
    if not item:
        return
    try:
        case = item.snapshot
        if sha(scripts(case)[case.get("language", "Playwright")]) != item.digest:
            raise ValueError("Template changed")
        temp = {"runs": []}

        def progress(frame):
            with engine.begin() as conn:
                conn.execute(
                    jobs.update()
                    .where(jobs.c.id == job_id, jobs.c.status == "running")
                    .values(evidence=frame)
                )

        execute(temp, case, item.actor, progress)
        evidence = {**temp["runs"][0], "job": job_id, "sha256": item.digest}
        with engine.begin() as conn:
            row = conn.execute(
                sa.select(workspace)
                .where(workspace.c.project == item.project)
                .with_for_update()
            ).one()
            data = row.data
            evidence["id"] = len(data["runs"]) + 1
            data["runs"].append(evidence)
            data.pop("pilot", None)
            changed = conn.execute(
                workspace.update()
                .where(
                    workspace.c.project == item.project,
                    workspace.c.revision == row.revision,
                )
                .values(data=data, revision=row.revision + 1)
            )
            if changed.rowcount != 1:
                raise RuntimeError("Workspace changed")
            conn.execute(
                jobs.update()
                .where(jobs.c.id == job_id)
                .values(status="complete", evidence=evidence)
            )
            audit(conn, item.actor, f"job.{job_id}.complete.{item.digest}")
    except Exception:
        fail(engine, job_id, "running")
        raise


@queue.task(name="aegis.browser")
def run(job_id):
    engine = database()
    try:
        perform(engine, job_id)
    finally:
        engine.dispose()
