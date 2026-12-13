"""Offline tools for the bounded project agent. No external targets or code execution."""

import csv
import hashlib
import hmac
import io
import json
import os
import random
import re
import statistics
import time
from html.parser import HTMLParser

import httpx
import sqlalchemy as sa
from fastapi import HTTPException

from . import encoder, inference
from .db import events


def check(condition, message):
    if not condition:
        raise HTTPException(422, message)


def dataset(seed, count):
    check(
        1 <= count <= 1000 and 0 <= seed <= 999999,
        "Choose 1–1000 rows and a six-digit or smaller seed.",
    )
    rng = random.Random(seed)
    records = []
    edges = [0, 1, 9999, 10000, 10001, None, -1]
    for i in range(count):
        amount = edges[i] if i < len(edges) else rng.randrange(1, 15001)
        valid = amount is not None and 1 <= amount <= 10000
        records.append(
            dict(
                customer=f"Test Customer {i + 1}",
                account=f"TEST-{seed:06}-{i + 1:04}",
                destination=f"qa{i + 1}@example.invalid",
                amount=amount,
                currency="INR",
                expected="Accepted" if valid else "Rejected",
            )
        )
    return dict(
        seed=seed,
        rows=records,
        accepted=sum(r["expected"] == "Accepted" for r in records),
    )


SCENARIOS = {
    "Success": 200,
    "Invalid input": 400,
    "Unauthorized": 401,
    "Rate limited": 429,
    "Server error": 500,
    "Unavailable": 503,
    "Slow response": 200,
    "Malformed JSON": 200,
    "Missing reference": 200,
    "Duplicate": 200,
}


def mapping(path, method, scenario):
    reply = {
        "status": SCENARIOS[scenario],
        "headers": {"Content-Type": "application/json"},
    }
    if scenario == "Malformed JSON":
        reply["body"] = "{"
    elif reply["status"] >= 400:
        reply["jsonBody"] = {"error": scenario}
    else:
        reply["jsonBody"] = {"status": "ok"}
        if scenario != "Missing reference":
            reply["jsonBody"]["reference"] = "TEST-001"
        if scenario == "Slow response":
            reply["fixedDelayMilliseconds"] = 1500
    return {"request": {"method": method, "urlPath": path}, "response": reply}


def simulate(spec=""):
    operations = [("/transfers", "POST")]
    if spec.strip():
        try:
            doc = json.loads(spec)
            check(
                isinstance(doc, dict)
                and isinstance(doc.get("paths"), dict)
                and doc.get("openapi"),
                "Expected an OpenAPI JSON document with paths.",
            )
            operations = [
                (path, method.upper())
                for path, item in doc["paths"].items()
                if isinstance(item, dict)
                for method in item
                if method.lower() in ("get", "post", "put", "patch", "delete")
            ]
        except ValueError:
            raise HTTPException(422, "Invalid OpenAPI JSON.")
    check(1 <= len(operations) <= 15, "Supply 1–15 operations.")
    results = []
    for path, method in operations:
        check(
            re.fullmatch(r"/[a-zA-Z0-9_./{}-]{0,150}", path)
            and ".." not in path
            and "//" not in path,
            "Only local API paths are supported.",
        )
        path = re.sub(r"{[^{}]+}", "test-id", path)
        for scenario in SCENARIOS:
            stub = mapping(path, method, scenario)
            reply = stub["response"]

            def handler(request, method=method, path=path, reply=reply):
                if request.method != method or request.url.path != path:
                    return httpx.Response(404)
                if reply.get("fixedDelayMilliseconds", 0) > 1000:
                    raise httpx.ReadTimeout("Simulated one-second client deadline")
                return httpx.Response(
                    reply["status"],
                    headers=reply["headers"],
                    content=reply.get("body") or json.dumps(reply.get("jsonBody")),
                )

            with httpx.Client(
                transport=httpx.MockTransport(handler), trust_env=False
            ) as client:
                url = "http://fixture.invalid" + path
                try:
                    response = client.request(method, url)
                    response.raise_for_status()
                    payload = response.json()
                    outcome = (
                        "Success" if payload.get("reference") else "Missing reference"
                    )
                    if (
                        scenario == "Duplicate"
                        and client.request(method, url).json() == payload
                    ):
                        outcome = "Duplicate"
                except httpx.ReadTimeout:
                    outcome = "Slow response"
                except httpx.HTTPStatusError as exc:
                    outcome = {
                        400: "Invalid input",
                        401: "Unauthorized",
                        429: "Rate limited",
                        500: "Server error",
                        503: "Unavailable",
                    }.get(exc.response.status_code, "Unexpected")
                except ValueError:
                    outcome = "Malformed JSON"
            results.append(
                dict(
                    scenario=scenario,
                    observed=outcome,
                    ok=outcome == scenario,
                    mapping=stub,
                )
            )
    return results


class PageText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.lines = []

    def handle_data(self, value):
        if value.strip():
            self.lines.append(value.strip())


def convert(source, text):
    check(len(text) <= 64000, "Export exceeds 64 KB.")
    lines = []
    if source in ("Jira", "Xray"):
        try:
            for row in csv.DictReader(io.StringIO(text.lstrip("\ufeff"))):
                fields = {str(k).lower().strip(): v for k, v in row.items()}
                key = (
                    fields.get("issue key")
                    or fields.get("key")
                    or fields.get("test key")
                )
                title = fields.get("summary") or fields.get("test summary")
                check(key and title, "CSV requires Issue key and Summary columns.")
                lines.append(" ".join(f"{key} | {title}".split()))
        except csv.Error:
            raise HTTPException(422, "Invalid CSV export.")
    elif source in ("GitLab", "Bitbucket", "Jenkins"):
        from .connectors import parse

        lines = parse(source, text)
    elif source == "Confluence":
        parser = PageText()
        parser.feed(text)
        lines = [" ".join(line.split()) for line in parser.lines]
    else:
        raise HTTPException(422, "Choose Jira, Xray or Confluence.")
    check(lines, "No records in the export.")
    return "\n".join(lines)


def verify_audit(conn, actor):
    key = os.environ["AEGIS_AUDIT_KEY"].encode()
    rows = conn.execute(
        sa.select(events).where(events.c.actor == actor).order_by(events.c.id.desc())
    ).all()
    invalid = []
    for row in rows:
        payload = json.dumps([row.actor, row.action, row.at]).encode()
        if not hmac.compare_digest(
            hmac.new(key, payload, hashlib.sha256).hexdigest(), row.signature
        ):
            invalid.append(row.id)
    return dict(
        total=len(rows),
        invalid=invalid,
        recent=[dict(id=r.id, action=r.action, at=r.at) for r in rows[:15]],
    )


def pilot(data):
    durations = []
    stable = True
    first = dataset(17, 100)
    for _ in range(10):
        start = time.perf_counter()
        stable &= dataset(17, 100) == first
        durations.append((time.perf_counter() - start) * 1000)
    cases = data["cases"]
    approved = {case["id"] for case in cases if case["approved"]}
    req = {r["id"] for r in data["requirements"]}
    covered = {t["req"] for t in cases if t["approved"]}
    latest = {r["case"]["id"]: r for r in data["runs"]}
    executable = [t for t in cases if t["amount"] is not None]
    checks = [
        [
            "Repeatable synthetic data",
            stable and len({r["account"] for r in first["rows"]}) == 100,
        ],
        ["Approved requirement coverage", bool(req) and req == covered],
        ["Case links resolve", bool(cases) and all(t["req"] in req for t in cases)],
        [
            "Run approval history",
            bool(latest)
            and all(
                r["case"]["approved"] and r["case"]["id"] in approved
                for r in data["runs"]
            ),
        ],
        [
            "Current browser versions passed",
            bool(executable)
            and all(
                t["id"] in latest
                and latest[t["id"]]["status"] == "Passed"
                and latest[t["id"]]["case"]["version"] == t["version"]
                for t in executable
            ),
        ],
        [
            "Local API scenarios",
            bool(data.get("api")) and all(s["ok"] for s in data["api"]),
        ],
    ]
    return dict(
        checks=checks,
        at=int(time.time()),
        median=round(statistics.median(durations), 3),
        maximum=round(max(durations), 3),
    )


def plan(goal):
    # Tool selection is local and restricted. No action below can approve or run a user script.
    terms = set(re.findall(r"[a-z0-9]+", goal.lower()))
    tools = {
        "design": {"case", "cases", "coverage", "design", "boundary", "requirements"},
        "data": {"data", "records", "customers", "synthetic", "rows", "dataset"},
        "api": {"api", "mock", "errors", "endpoint", "responses", "simulate"},
        "pilot": {"report", "risk", "readiness", "pilot", "gaps", "check", "audit"},
    }
    selected = [name for name, keys in tools.items() if terms & keys]
    if terms & {"full", "everything", "prepare", "suite"}:
        return list(tools)
    if not selected and encoder.load():
        intents = [
            "write functional test scenarios for requirements",
            "create fake sample banking transactions and identities",
            "simulate HTTP service outages and failure responses",
            "assess release readiness and regression risks",
        ]
        values = encoder.scores(goal, intents)
        if max(values) >= 0.35:
            selected = [list(tools)[values.index(max(values))]]
    return selected or ["pilot"]


def orchestrate(data, goal, design, answer):
    check(0 < len(goal.strip()) <= 500, "Describe a goal in up to 500 characters.")
    # Only named tools are reachable. Approval, execution and repair are separate API actions.
    from langgraph.graph import END, START, StateGraph
    from langsmith import tracing_context

    graph = StateGraph(dict)
    tasks = []
    steps = []
    initial = [(t["id"], t["approved"], t["expected"]) for t in data["cases"]]
    runs = len(data["runs"])

    def analyze(state):
        nonlocal tasks
        tasks = plan(goal)
        stated = re.sub(
            r"^(?:test|verify|validate|design tests for|create test cases for)\s+(?:that\s+)?",
            "",
            goal.strip(),
            flags=re.I,
        )
        if re.search(
            r"\b(must|shall|should|requires?)\b", stated, re.I
        ) and not goal.rstrip().endswith("?"):
            rows = data["requirements"]
            if not any(row["text"] == stated for row in rows):
                check(len(rows) < 200, "Project already contains 200 requirements.")
                rows.append(
                    dict(id=len(rows) + 1, text=stated, source="Agent goal", line=1)
                )
                steps.append(["Requirement", f"R{len(rows)} · {stated}", 1])
            if "design" not in tasks:
                tasks.insert(0, "design")
        if goal.rstrip().endswith("?"):
            tasks = ["pilot"]

        return {"tasks": tasks}

    def test_design(state):
        if "design" in tasks:
            existing = {c["req"] for c in data["cases"]}
            before = len(data["cases"])
            if any(r["id"] not in existing for r in data["requirements"]):
                design(data)
            steps.append(
                [
                    "Test design",
                    f"{len(data['cases']) - before} new drafts · {len(data['requirements'])} source records",
                    2,
                ]
            )
        return state

    def synthetic_data(state):
        if "data" in tasks:
            count = re.search(r"\b(\d+)\s+(?:rows|customers|records)", goal.lower())
            if not data.get("dataset") or count or len(tasks) == 1:
                data["dataset"] = dataset(17, int(count[1]) if count else 25)
            steps.append(
                [
                    "Synthetic data",
                    f"{len(data['dataset']['rows'])} records · seed {data['dataset']['seed']}",
                    7,
                ]
            )
        return state

    def simulate_api(state):
        if "api" in tasks:
            data["api"] = simulate(data.get("spec", ""))
            steps.append(
                [
                    "API simulation",
                    f"{sum(r['ok'] for r in data['api'])} of {len(data['api'])} local checks passed",
                    8,
                ]
            )
        return state

    def assess(state):
        data["pilot"] = pilot(data)
        checks = data["pilot"]["checks"]
        steps.append(
            [
                "Readiness",
                f"{sum(bool(v) for _, v in checks)} of {len(checks)} checks passed",
                11,
            ]
        )
        pending = sum(not t["approved"] for t in data["cases"])
        if not data["requirements"]:
            steps.append(["Next step", "Import a requirement to start design.", 1])
        elif pending:
            steps.append(["Human review", f"{pending} drafts need your approval.", 2])
        else:
            steps.append(["Next step", "Inspect approved scripts before execution.", 3])
        return state

    def recommend(state):
        advice = (
            answer(data, goal)
            if inference.enabled()
            or os.getenv("AEGIS_MODEL")
            or goal.rstrip().endswith("?")
            else None
        )
        if advice and not advice["answer"]:
            advice["answer"] = (
                " ".join(f"R{r['id']} · {r['text']}" for r in advice["refs"][:2])
                or "No matching project evidence."
            )
        return {**state, "advice": advice}

    def guard(state):
        unchanged = [
            (t["id"], t["approved"], t["expected"])
            for t in data["cases"][: len(initial)]
        ]
        check(
            initial == unchanged
            and len(data["runs"]) == runs
            and not any(t["approved"] for t in data["cases"][len(initial) :]),
            "Approval boundary violated.",
        )
        return state

    previous = START
    nodes = [
        analyze,
        test_design,
        synthetic_data,
        simulate_api,
        assess,
        recommend,
        guard,
    ]
    for node in nodes:
        graph.add_node(node.__name__, node)
        graph.add_edge(previous, node.__name__)
        previous = node.__name__
    graph.add_edge(previous, END)
    with tracing_context(enabled=False):
        result = graph.compile().invoke({"goal": goal})
    advice = result["advice"]
    mission = dict(
        nodes=[n.__name__ for n in nodes],
        goal=goal,
        at=int(time.time()),
        steps=steps,
        advice=advice,
    )
    data["missions"] = (data.get("missions", []) + [mission])[-12:]
