"""Project-owned directed workflows. Every transition is checked on the server."""

import os
import secrets
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Literal

import sqlalchemy as sa
from fastapi import Request, HTTPException
from pydantic import BaseModel, Field

from . import banking, studio, jobs, inference
from .db import audit, projects, schema, workspace, users

roles = {
    "trigger": ("Start", "Load a revision of the project"),
    "requirements": ("Requirement Analyst", "Requirement IDs and source citations"),
    "design": ("Test Designer", "Functional case drafts linked to requirements"),
    "edge": ("Edge Case Analyst", "Negative and boundary test evidence"),
    "coverage": ("Coverage Auditor", "Approved coverage and gaps"),
    "automation": ("Automation Engineer", "Reviewable source for one transfer case"),
    "execute": ("Execution Agent", "Compile and run the exact reviewed script"),
    "heal": (
        "Self-Healing Agent",
        "Propose a locator repair without changing assertions",
    ),
    "defect": ("Defect Analyst", "Group failures by case and status"),
    "risk": ("Risk Analyst", "Release recommendation with evidence"),
    "data": ("Test Data Agent", "Reproducible synthetic banking records"),
    "api": ("API Mocking Agent", "In-memory resilience checks using saved OpenAPI"),
    "quality": ("Quality Auditor", "Readiness checks and quality evidence"),
    "security": ("Security Guard", "Check execution scope and approval history"),
    "gate": ("Approval", "Wait for a named review decision"),
    "condition": ("Condition", "Continue only when an evidence rule passes"),
    "end": ("Finish", "Record final results"),
}


class Node(BaseModel, extra="forbid"):
    id: str = Field(pattern="^[a-zA-Z0-9_-]{1,45}$")
    role: str
    label: str = Field(default="", max_length=65)
    focus: str = Field(default="", max_length=350)
    policy: Literal["auto", "rules", "local"] = "auto"
    x: float = Field(ge=-10000, le=10000, allow_inf_nan=False)
    y: float = Field(ge=-10000, le=10000, allow_inf_nan=False)
    case: int = Field(default=1, ge=1, le=1000)
    language: Literal["Playwright", "Selenium"] = "Playwright"
    dataset: banking.Dataset = Field(default_factory=banking.Dataset)
    rule: Literal["No failures", "Coverage threshold", "API passed"] = "No failures"
    threshold: int = Field(default=100, ge=0, le=100)
    expiry: int = Field(default=60, ge=1, le=1440)


class Definition(BaseModel, extra="forbid"):
    name: str = Field(min_length=1, max_length=90)
    release: str = Field(default="Working release", min_length=1, max_length=60)
    nodes: list[Node] = Field(max_length=36)
    edges: list[tuple[str, str]] = Field(max_length=72)
    headed: bool = False


class Change(BaseModel):
    revision: int = 0
    graph: Definition | None = None
    flow: str = ""
    version: int = 0
    run: str = ""
    key: str = Field(default="", max_length=90)
    comment: str = Field(default="", max_length=500)
    every: int = Field(default=0, ge=0, le=10080)


flows = sa.Table(
    "pipeline_definitions",
    schema,
    sa.Column("id", sa.Text, primary_key=True),
    sa.Column("project", sa.Integer, nullable=False, index=True),
    sa.Column("revision", sa.Integer, nullable=False),
    sa.Column("draft", sa.JSON, nullable=False),
    sa.Column("versions", sa.JSON, nullable=False),
    sa.Column("interval_min", sa.Integer, default=0),
    sa.Column("next_fire", sa.BigInteger, default=0),
    sa.Column("owner", sa.Text, nullable=False),
)
runs = sa.Table(
    "pipeline_runs",
    schema,
    sa.Column("id", sa.Text, primary_key=True),
    sa.Column("project", sa.Integer, index=True, nullable=False),
    sa.Column("flow", sa.Text, nullable=False),
    sa.Column("actor", sa.Text, nullable=False),
    sa.Column("started", sa.BigInteger, nullable=False),
    sa.Column("status", sa.Text, nullable=False),
    sa.Column("key", sa.Text, nullable=False),
    sa.Column("payload", sa.JSON, nullable=False),
    sa.Column("active", sa.Integer, unique=True, nullable=True),
    sa.UniqueConstraint("project", "key"),
)
tables = [flows, runs]
pool = ThreadPoolExecutor(max_workers=3, thread_name_prefix="pipeline")
local = threading.RLock()
terminal = {"Succeeded", "Failed", "Rejected", "Cancelled", "Expired", "Partial"}


def now():
    return int(time.time())


def demand(condition, message, code=422):
    if not condition:
        raise HTTPException(code, message)


def validate(graph):
    index = {n.id: n for n in graph.nodes}
    demand(len(index) == len(graph.nodes), "Node identifiers must be unique.")
    demand(all(n.role in roles for n in graph.nodes), "Unknown agent.")
    demand(len(graph.edges) == len(set(graph.edges)), "Remove duplicate connections.")
    parents = {i: set() for i in index}
    targets = set()
    for src, dest in graph.edges:
        demand(src in index and dest in index, "Connection points to a deleted node.")
        parents[dest].add(src)
        targets.add(src)
    for role in ("trigger", "end"):
        demand(
            sum(n.role == role for n in graph.nodes) == 1,
            "Use exactly one Start and one Finish.",
        )
    for n in graph.nodes:
        demand(
            bool(parents[n.id]) == (n.role != "trigger"),
            f"Check incoming links on {roles[n.role][0]}.",
        )
        demand(
            (n.id in targets) == (n.role != "end"),
            f"Check outgoing links on {roles[n.role][0]}.",
        )
        if n.role == "data":
            banking.generate(n.dataset.model_copy(update={"count": 1}))
        if n.policy == "local":
            demand(inference.enabled(), "Local inference is not configured.")
    order = []
    while len(order) < len(index):
        ready = [i for i in index if i not in order and parents[i].issubset(order)]
        demand(ready, "Cycle detected. Remove the circular connection.")
        order.extend(ready)
    ancestors = {}
    for i in order:
        ancestors[i] = set(parents[i])
        for p in parents[i]:
            ancestors[i].update(ancestors[p])
        if index[i].role == "execute":
            demand(len(parents[i]) == 1, "Execution needs one approval input.")
            gate = next(iter(parents[i]))
            demand(
                index[gate].role == "gate"
                and len(parents[gate]) == 1
                and index[next(iter(parents[gate]))].role == "automation",
                "Connect Automation Engineer → Approval → Execution Agent.",
            )
            demand(
                any(index[p].role == "security" for p in ancestors[gate]),
                "Add Security Guard before execution approval.",
            )
    demand(
        sum(n.role == "execute" for n in graph.nodes) <= 1
        and sum(n.role == "automation" for n in graph.nodes) <= 1,
        "One browser job per pipeline run.",
    )
    return order


def project_data(c, pid):
    row = c.execute(sa.select(workspace).where(workspace.c.project == pid)).first()
    if row:
        return row.revision, row.data
    return 0, {"requirements": [], "cases": [], "runs": [], "repairs": []}


def preflight(g, data):
    order = validate(g)
    for n in g.nodes:
        if n.role in ("requirements", "design", "edge", "coverage"):
            demand(
                data["requirements"],
                "Import requirements before running this workflow.",
            )
        if n.role == "automation":
            if n.language == "Selenium":
                demand(
                    all(
                        os.getenv(k)
                        for k in (
                            "JAVA_HOME",
                            "AEGIS_SELENIUM_JAR",
                            "AEGIS_EDGE_DRIVER",
                        )
                    ),
                    "Selenium is not provisioned.",
                )
            if n.case <= len(data["cases"]):
                demand(
                    data["cases"][n.case - 1]["amount"] is not None,
                    "Choose a numeric transfer case for automation.",
                )
            else:
                demand(
                    any(x.role == "design" for x in g.nodes),
                    "Select a case that exists in this project.",
                )
    return order


def summarize(node, data, ctx):
    inference.selection.set(data.get("model_choice"))
    from .quality import design, scripts

    role = node.role
    req = data["requirements"]
    cases = data["cases"]
    history = data["runs"]
    covered = {t["req"] for t in cases if t["approved"]}
    missing = [r["id"] for r in req if r["id"] not in covered]
    latest = {r["case"]["id"]: r for r in history}
    failed = [
        f"T{k} · {r['status']}" for k, r in latest.items() if r["status"] != "Passed"
    ]
    if role == "trigger":
        return f"Loaded {len(req)} requirements and {len(cases)} cases"
    if role == "requirements":
        return [
            f"R{r['id']} · {r['source']} · {r.get('location', r['line'])} · {r['text']}"
            for r in req
        ]
    if role in ("design", "edge"):
        if any(not any(t["req"] == r["id"] for t in cases) for r in req):
            design(data, node.policy, node.focus)
        return [
            f"T{t['id']} · R{t['req']} · {t['step']} → {t['expected']}"
            for t in cases
            if (t["kind"] == "Functional") == (role == "design")
        ]
    if role == "coverage":
        return {
            "covered": len(covered),
            "total": len(req),
            "unapprovedOrMissing": missing,
        }
    if role == "security":
        demand(
            all(r["case"]["approved"] for r in history),
            "Found an unapproved execution.",
            403,
        )
        return "Restricted to the bundled synthetic transfer form. Execution needs explicit source approval."
    if role == "data":
        item = data["dataset"] = banking.generate(node.dataset)
        return {
            "rows": len(item["rows"]),
            "accepted": item["accepted"],
            "product": node.dataset.product,
            "seed": node.dataset.seed,
        }
    if role == "api":
        results = data["api"] = studio.simulate(data.get("spec", ""))
        return {
            "passed": sum(r["ok"] for r in results),
            "checks": len(results),
            "failed": [r["scenario"] for r in results if not r["ok"]],
        }
    if role == "automation":
        demand(node.case <= len(cases), "Case not found. Check the case number.")
        t = cases[node.case - 1]
        demand(t["amount"] is not None, "Select an executable transfer case.")
        source = scripts(t)[node.language]
        ctx["proposal"] = {
            "case": node.case,
            "step": t["step"],
            "expected": t["expected"],
            "language": node.language,
            "source": source,
            "digest": jobs.sha(source),
            "version": t["version"],
            "req": t["req"],
        }
        return f"T{node.case} · {node.language} · {jobs.sha(source)}"
    if role == "heal":
        return [
            f"Run {r['id']} · #send → #submit-transfer · preserve {r['case']['expected']}"
            for r in latest.values()
            if r["status"] == "Locator missing"
            and r["case"]["selector"] == "#send"
            and 'id="submit-transfer"' in r["button"]
        ] or ["No eligible locator repairs"]
    if role == "defect":
        return [
            {
                "case": i,
                "failures": sum(
                    x["case"]["id"] == i and x["status"] != "Passed" for x in history
                ),
                "latest": r["status"],
                "evidence": r["id"],
            }
            for i, r in latest.items()
        ] or ["No execution evidence"]
    if role == "risk":
        return {
            "recommendation": "Hold"
            if missing or failed or not history or not req
            else "Review release",
            "missing": missing,
            "failed": failed,
            "runs": len(history),
        }
    if role == "quality":
        return studio.pilot(data)
    if role == "condition":
        ok = {
            "No failures": bool(history) and not failed,
            "Coverage threshold": bool(req)
            and 100 * len(covered) >= len(req) * node.threshold,
            "API passed": bool(data.get("api"))
            and all(r["ok"] for r in data.get("api", [])),
        }[node.rule]
        if not ok:
            ctx["stop"] = True
        return f"{node.rule} · " + ("passed" if ok else "not met, stopped")
    if role == "end":
        return {
            "cases": len(cases),
            "runs": len(history),
            "latestFailures": failed,
            "coverageGaps": missing,
        }
    raise ValueError("Unsupported step")


def persist(c, r, ctx, status):
    c.execute(
        runs.update()
        .where(runs.c.id == r.id)
        .values(
            status=status, payload=ctx, active=None if status in terminal else r.project
        )
    )
    audit(c, r.actor, f"pipeline.{r.id}.{len(ctx['steps'])}.{status}")


def record(c, pid, revision, data):
    if revision:
        update = c.execute(
            workspace.update()
            .where(workspace.c.project == pid, workspace.c.revision == revision)
            .values(data=data, revision=revision + 1)
        )
        demand(update.rowcount == 1, "Workspace changed during the run.", 409)
    else:
        c.execute(workspace.insert().values(project=pid, data=data, revision=1))
    return revision + 1


def advance(engine, rid):
    try:
        while True:
            with local, engine.begin() as c:
                r = c.execute(
                    sa.select(runs).where(runs.c.id == rid).with_for_update()
                ).one()
                if r.status not in ("Queued", "Running"):
                    return
                ctx = r.payload
                if ctx.get("cancel"):
                    persist(c, r, ctx, "Cancelled")
                    return
                graph = Definition.model_validate(ctx["graph"])
                order = ctx["order"]
                if len(ctx["steps"]) == len(order):
                    persist(c, r, ctx, "Partial" if ctx.get("failed") else "Succeeded")
                    return
                node = next(n for n in graph.nodes if n.id == order[len(ctx["steps"])])
                revision, data = project_data(c, r.project)
                demand(
                    revision == ctx["revision"],
                    "Project changed. Start a new run to review the latest inputs.",
                    409,
                )
                ctx["current"] = node.id
                ctx["since"] = now()
                if node.role == "gate":
                    ctx["expires"] = now() + node.expiry * 60
                    persist(c, r, ctx, "Waiting for approval")
                    return
                persist(c, r, ctx, "Running")
            if node.role == "execute":
                p = ctx["proposal"]
                demand(
                    ctx.get("approvedDigest") == p["digest"],
                    "Review the current script first.",
                )
                case = data["cases"][p["case"] - 1]
                demand(
                    case["approved"] and len(data["runs"]) < 100,
                    "Execution unavailable. Check case approval and evidence capacity.",
                )
                job = jobs.enqueue(
                    engine,
                    r.project,
                    revision,
                    {**case, "language": p["language"], "headed": graph.headed},
                    r.actor,
                    p["digest"],
                )["job"]
                ctx["job"] = job
                with local, engine.begin() as c:
                    persist(c, r, ctx, "Running")
                for _ in range(240):
                    with engine.connect() as c:
                        item = c.execute(
                            sa.select(jobs.jobs.c.status, jobs.jobs.c.evidence).where(
                                jobs.jobs.c.id == job
                            )
                        ).one()
                    if item.status in ("failed", "complete"):
                        break
                    time.sleep(0.5)
                demand(
                    item.status == "complete",
                    "Worker unavailable or timed out. Review the reserved job before retrying.",
                )
                result = {
                    "job": job,
                    "run": item.evidence["id"],
                    "status": item.evidence["status"],
                    "digest": p["digest"],
                }
                ctx["failed"] = result["status"] != "Passed"
                ctx["revision"] = revision + 2
            else:
                result = summarize(node, data, ctx)
                if node.policy == "local" and node.role in (
                    "requirements",
                    "risk",
                    "defect",
                    "quality",
                    "coverage",
                ):
                    result = {
                        "evidence": result,
                        "advice": inference.generate(
                            "Give a concise QA review grounded only in this evidence. Never approve or execute actions.",
                            {"focus": node.focus, "evidence": str(result)[:1600]},
                        ),
                    }
            with local, engine.begin() as c:
                current = c.execute(
                    sa.select(runs).where(runs.c.id == rid).with_for_update()
                ).one()
                if current.status != "Running":
                    return
                if node.role in ("design", "edge", "data", "api"):
                    data.pop("pilot", None)
                    ctx["revision"] = record(c, r.project, revision, data)
                ctx["steps"].append(
                    {
                        "node": node.id,
                        "role": node.role,
                        "at": now(),
                        "output": result,
                        "seconds": now() - ctx["since"],
                    }
                )
                if current.payload.get("cancel"):
                    persist(c, r, ctx, "Cancelled")
                    return
                if ctx.get("stop"):
                    persist(c, r, ctx, "Partial")
                    return
                persist(c, r, ctx, "Running")
    except Exception as exc:
        with local, engine.begin() as c:
            row = c.execute(sa.select(runs).where(runs.c.id == rid)).one()
            ctx = row.payload
            ctx["error"] = (
                exc.detail
                if isinstance(exc, HTTPException)
                else "Step failed. Check the configured model, inputs and worker availability."
            )
            persist(c, row, ctx, "Failed")


def submit(c, flow, key, version, actor):
    existing = c.scalar(
        sa.select(runs.c.id).where(runs.c.project == flow.project, runs.c.key == key)
    )
    if existing:
        return existing, False
    demand(1 <= version <= len(flow.versions), "Publish the workflow first.")
    graph = Definition.model_validate(flow.versions[version - 1]["graph"])
    rev, data = project_data(c, flow.project)
    order = preflight(graph, data)
    rid = secrets.token_hex(10)
    ctx = dict(
        graph=graph.model_dump(),
        version=version,
        revision=rev,
        order=order,
        steps=[],
        inputs={
            "revision": rev,
            "requirements": data["requirements"],
            "cases": data["cases"],
        },
    )
    try:
        c.execute(
            runs.insert().values(
                id=rid,
                project=flow.project,
                active=flow.project,
                flow=flow.id,
                actor=actor,
                started=now(),
                status="Queued",
                key=key,
                payload=ctx,
            )
        )
    except sa.exc.IntegrityError:
        raise HTTPException(
            409, "This project already has an active run. Finish or cancel it first."
        )
    audit(c, actor, f"pipeline.{rid}.queued.v{version}")
    return rid, True


def register(app, current, get_engine):
    @app.api_route("/api/v1/projects/{pid}/pipelines/{action}", methods=["GET", "POST"])
    def endpoint(pid: int, action: str, request: Request, body: Change | None = None):
        from .quality import scripts

        engine = get_engine()
        launch = None
        with local, engine.begin() as c:
            user = current(c, request)
            demand(
                c.scalar(
                    sa.select(projects.c.id).where(
                        projects.c.owner == user.name, projects.c.id == pid
                    )
                ),
                "Project unavailable.",
                404,
            )
            if action == "list":
                library = (
                    c.execute(sa.select(flows).where(flows.c.project == pid))
                    .mappings()
                    .all()
                )
                history = (
                    c.execute(
                        sa.select(
                            runs.c.id,
                            runs.c.status,
                            runs.c.started,
                            runs.c.flow,
                            runs.c.actor,
                        )
                        .where(runs.c.project == pid)
                        .order_by(runs.c.started.desc())
                        .limit(60)
                    )
                    .mappings()
                    .all()
                )
                return {
                    "roles": roles,
                    "flows": [dict(f) for f in library],
                    "runs": [dict(r) for r in history],
                    "edit": user.role == "editor",
                }
            if action == "detail":
                row = c.execute(
                    sa.select(runs).where(
                        runs.c.project == pid,
                        runs.c.id == request.query_params.get("id"),
                    )
                ).first()
                demand(row, "Run unavailable.", 404)
                return dict(
                    id=row.id,
                    actor=row.actor,
                    status=row.status,
                    started=row.started,
                    **{k: v for k, v in row.payload.items() if k != "inputs"},
                )
            demand(
                request.method == "POST" and body and user.role == "editor",
                "Editor access required.",
                403,
            )
            if action == "validate":
                demand(body.graph, "Missing definition.")
                rev, data = project_data(c, pid)
                return {"steps": preflight(body.graph, data), "revision": rev}
            if action in ("approve", "reject", "cancel"):
                r = c.execute(
                    sa.select(runs)
                    .where(runs.c.project == pid, runs.c.id == body.run)
                    .with_for_update()
                ).first()
                demand(r and r.status not in terminal, "Run is closed.", 409)
                ctx = r.payload
                if action == "cancel":
                    if r.status == "Running":
                        ctx["cancel"] = True
                        persist(c, r, ctx, "Running")
                    else:
                        persist(c, r, ctx, "Cancelled")
                    return {"cancelled": True}
                demand(
                    r.status == "Waiting for approval" and ctx["current"] == body.key,
                    "Stale decision.",
                    409,
                )
                demand(body.comment.strip(), "Record a review comment.")
                if now() >= ctx["expires"]:
                    persist(c, r, ctx, "Expired")
                    return {"expired": True}
                rev, data = project_data(c, pid)
                if action == "approve":
                    demand(
                        rev == ctx["revision"],
                        "Inputs changed. Cancel and submit a new run.",
                        409,
                    )
                    proposal = ctx.get("proposal")
                    if proposal:
                        t = data["cases"][proposal["case"] - 1]
                        demand(
                            jobs.sha(scripts(t)[proposal["language"]])
                            == proposal["digest"],
                            "Script changed.",
                            409,
                        )
                        t.update(approved=True, reviewer=user.name, scripts=scripts(t))
                        ctx["revision"] = record(c, pid, rev, data)
                        ctx["approvedDigest"] = proposal["digest"]
                    launch = r.id
                ctx["steps"].append(
                    dict(
                        node=ctx["current"],
                        role="gate",
                        at=now(),
                        output={
                            "reviewer": user.name,
                            "decision": action,
                            "comment": body.comment,
                        },
                    )
                )
                persist(c, r, ctx, "Queued" if launch else "Rejected")
                response = {"id": r.id}
            elif action == "save" and not body.flow:
                demand(body.graph, "Missing draft.")
                uid = secrets.token_hex(10)
                c.execute(
                    flows.insert().values(
                        id=uid,
                        project=pid,
                        owner=user.name,
                        revision=1,
                        draft=body.graph.model_dump(),
                        versions=[],
                    )
                )
                audit(c, user.name, f"workflow.{uid}.created")
                return {"id": uid, "revision": 1}
            else:
                f = c.execute(
                    sa.select(flows)
                    .where(flows.c.project == pid, flows.c.id == body.flow)
                    .with_for_update()
                ).first()
                demand(f, "Unknown workflow.", 404)
                if action == "run":
                    demand(body.key, "Each run needs a request key.")
                    rid, new = submit(c, f, body.key, body.version, user.name)
                    if new:
                        launch = rid
                    response = {"id": rid}
                else:
                    demand(
                        f.revision == body.revision,
                        "A newer revision exists. Reload before editing.",
                        409,
                    )
                    update = {"revision": f.revision + 1}
                    if action == "save":
                        demand(body.graph, "Missing draft.")
                        update["draft"] = body.graph.model_dump()
                    elif action == "publish":
                        g = Definition.model_validate(f.draft)
                        validate(g)
                        update.update(
                            versions=f.versions
                            + [dict(graph=f.draft, at=now(), owner=user.name)],
                            interval_min=0,
                            next_fire=0,
                        )
                    elif action == "schedule":
                        demand(
                            f.versions and (body.every == 0 or body.every >= 5),
                            "Publish first. Minimum interval is five minutes.",
                        )
                        update.update(
                            interval_min=body.every,
                            next_fire=now() + body.every * 60 if body.every else 0,
                        )
                    else:
                        raise HTTPException(404, "Unknown workflow action.")
                    result = c.execute(
                        flows.update()
                        .where(flows.c.id == f.id, flows.c.revision == f.revision)
                        .values(**update)
                    )
                    demand(result.rowcount == 1, "Revision conflict.", 409)
                    audit(c, user.name, f"workflow.{f.id}.{action}.r{f.revision + 1}")
                    response = {"id": f.id, "revision": f.revision + 1}
        if launch:
            pool.submit(advance, engine, launch)
        return response


def tick(engine):
    with local, engine.begin() as c:
        waiting = c.execute(
            sa.select(runs).where(runs.c.status == "Waiting for approval")
        ).all()
        for row in waiting:
            if row.payload["expires"] <= now():
                persist(c, row, row.payload, "Expired")
        due = c.execute(
            sa.select(flows).where(flows.c.next_fire > 0, flows.c.next_fire <= now())
        ).all()
    for f in due:
        with local, engine.begin() as c:
            won = c.execute(
                flows.update()
                .where(
                    flows.c.id == f.id,
                    flows.c.next_fire == f.next_fire,
                    flows.c.interval_min > 0,
                )
                .values(next_fire=now() + f.interval_min * 60)
            )
            if not won.rowcount:
                continue
            if c.scalar(sa.select(runs.c.id).where(runs.c.active == f.project)):
                continue
            if (
                c.scalar(sa.select(users.c.role).where(users.c.name == f.owner))
                != "editor"
            ):
                continue
            try:
                rid, new = submit(
                    c, f, f"timer-{f.id}-{f.next_fire}", len(f.versions), f.owner
                )
            except HTTPException:
                audit(c, f.owner, f"workflow.{f.id}.schedule.failed")
                continue
        if new:
            pool.submit(advance, engine, rid)


def scheduler(engine, stop):
    while not stop.wait(10):
        try:
            tick(engine)
        except sa.exc.SQLAlchemyError:
            continue
