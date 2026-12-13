"""Bounded, synthetic BFSI scenarios. No customer data or upstream API access."""

import json
import random
import re
import time
from typing import Literal
import sqlalchemy as sa
from fastapi import HTTPException, Request, Response
from pydantic import BaseModel, Field
from .db import projects, workspace, audit
from .studio import check


class Dataset(BaseModel, extra="forbid"):
    product: Literal["Transfers", "Cards", "KYC", "Loans", "Insurance", "FX"] = (
        "Transfers"
    )
    currency: Literal["INR", "EUR", "USD", "GBP"] = "INR"
    seed: int = Field(default=17, ge=0, le=999999)
    count: int = Field(default=25, ge=1, le=1000)
    lower: int = Field(default=1, ge=0, le=100000000)
    upper: int = Field(default=10000, ge=1, le=100000000)
    invalid: int = Field(default=20, ge=0, le=100)
    mode: Literal["Mixed", "Boundary", "Valid", "Exceptions"] = "Mixed"
    fields: dict[str, list[str]] = Field(default_factory=dict, max_length=8)


def generate(cfg):
    check(cfg.lower < cfg.upper, "Minimum must be below maximum.")
    rng = random.Random(cfg.seed)
    lo, hi = cfg.lower, cfg.upper
    records = []
    for i in range(cfg.count):
        invalid = cfg.mode == "Exceptions" or (
            cfg.mode == "Mixed" and rng.randrange(100) < cfg.invalid
        )
        amount = rng.randint(lo, hi)
        if cfg.mode == "Boundary":
            amount = [lo - 1, lo, lo + 1, hi - 1, hi, hi + 1, None][i % 7]
            invalid = amount is None or amount < lo or amount > hi
        issue = "Outside limits" if invalid else "Within limits"
        record = {
            "account": f"TEST-{cfg.seed:06}-{i + 1:04}",
            "customer": f"Test Customer {i + 1}",
            "amount": amount,
            "currency": cfg.currency,
        }
        if cfg.product == "Transfers":
            record.update(
                rail=rng.choice(["UPI", "NEFT", "RTGS"])
                if cfg.currency == "INR"
                else "Bank transfer",
                beneficiary=f"TEST-PAYEE-{rng.randint(1, 100)}",
                balance=hi,
            )
            if invalid and cfg.mode != "Boundary":
                issue = rng.choice(
                    ["Insufficient funds", "Missing beneficiary", "Above limit"]
                )
                if issue == "Insufficient funds":
                    record.update(balance=0, amount=max(1, amount))
                if issue == "Missing beneficiary":
                    record["beneficiary"] = None
                if issue == "Above limit":
                    record["amount"] = hi + 1
        elif cfg.product == "Cards":
            record.update(
                token=f"TEST-CARD-{i:06}",
                state="Active",
                channel=rng.choice(["POS", "Online", "ATM"]),
            )
            if invalid and cfg.mode != "Boundary":
                issue = record["state"] = rng.choice(
                    ["Blocked", "Expired", "Velocity limit"]
                )
        elif cfg.product == "KYC":
            record.update(
                identity=f"MOCK-ID-{i}", age=rng.randint(18, 85), document="Verified"
            )
            if invalid and cfg.mode != "Boundary":
                issue = rng.choice(
                    ["Age below 18", "Document expired", "Missing consent"]
                )
                if issue == "Age below 18":
                    record["age"] = 17
                else:
                    record["document"] = issue
        elif cfg.product == "Loans":
            record.update(
                termMonths=rng.choice([12, 24, 36, 60]),
                rateBps=rng.randint(300, 1600),
                income=hi,
            )
            if invalid and cfg.mode != "Boundary":
                issue = "Invalid term"
                record["termMonths"] = 0
        elif cfg.product == "Insurance":
            record.update(
                policy=f"TEST-POL-{i}",
                cover=hi,
                claim=rng.choice(["Health", "Motor", "Travel"]),
            )
            if invalid and cfg.mode != "Boundary":
                issue = "Exceeds cover"
                record["amount"] = hi + 1
        else:
            record.update(
                toCurrency="EUR" if cfg.currency != "EUR" else "USD",
                quote=f"TEST-FX-{i}",
                quoteValid=True,
            )
            if invalid and cfg.mode != "Boundary":
                issue = "Expired quote"
                record["quoteValid"] = False
        record.update(reason=issue, expected="Rejected" if invalid else "Accepted")
        for key, choices in cfg.fields.items():
            check(
                re.fullmatch("[A-Za-z][A-Za-z0-9_]{0,30}", key)
                and key not in record
                and 0 < len(choices) <= 30
                and all(0 < len(v) <= 64 for v in choices),
                "Extra fields require unique names and 1–30 short choices.",
            )
            record[key] = rng.choice(choices)
        records.append(record)
    return dict(
        config=cfg.model_dump(),
        seed=cfg.seed,
        rows=records,
        accepted=sum(r["expected"] == "Accepted" for r in records),
    )


class Stub(BaseModel, extra="forbid"):
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE"] = "POST"
    path: str = Field(
        default="/transfers", max_length=130, pattern=r"^/[a-zA-Z0-9/_-]+$"
    )
    status: int = Field(default=200, ge=200, le=599)
    delay: int = Field(default=0, ge=0, le=5000)
    match: dict = Field(default_factory=dict)
    response: dict = Field(
        default_factory=lambda: {"status": "ACCEPTED", "reference": "TEST-001"}
    )
    required: list[str] = Field(default_factory=list, max_length=30)
    scenario: Literal[
        "Custom",
        "Insufficient funds",
        "Invalid OTP",
        "Limit exceeded",
        "Duplicate payment",
        "KYC pending",
        "Fraud hold",
        "Policy expired",
        "Rate limited",
        "Service outage",
        "Timeout",
        "Malformed JSON",
    ] = "Custom"


errors = {
    "Insufficient funds": 422,
    "Invalid OTP": 401,
    "Limit exceeded": 422,
    "Duplicate payment": 409,
    "KYC pending": 403,
    "Fraud hold": 403,
    "Policy expired": 410,
    "Rate limited": 429,
    "Service outage": 503,
}


def compile_stub(cfg):
    check(
        len(cfg.model_dump_json()) < 16000 and "//" not in cfg.path,
        "Invalid path or oversized mock.",
    )
    response = {
        "status": errors.get(cfg.scenario, cfg.status),
        "fixedDelayMilliseconds": 3000 if cfg.scenario == "Timeout" else cfg.delay,
        "headers": {"Content-Type": "application/json"},
    }
    if cfg.scenario == "Malformed JSON":
        response["body"] = "{"
    elif cfg.scenario in errors:
        response["jsonBody"] = {
            "code": cfg.scenario.upper().replace(" ", "_"),
            "reference": "TEST-001",
        }
    else:
        response["jsonBody"] = cfg.response
    missing = [key for key in cfg.required if key not in response.get("jsonBody", {})]
    return {
        "config": cfg.model_dump(),
        "mapping": {
            "request": {
                "method": cfg.method,
                "urlPath": cfg.path,
                "bodyPatterns": [
                    {"equalToJson": json.dumps(cfg.match), "ignoreExtraElements": True}
                ]
                if cfg.match
                else [],
            },
            "response": response,
        },
        "missing": missing,
        "active": False,
    }


def register(app, current, get_engine):
    @app.api_route(
        "/api/v1/projects/{pid}/mock/{path:path}",
        methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    )
    def local_mock(pid: int, path: str, request: Request, body: dict | None = None):
        if request.method != "GET" and request.headers.get("x-aegis") != "portal":
            raise HTTPException(403, "Portal header required.")
        with get_engine().begin() as conn:
            user = current(conn, request)
            data = conn.scalar(
                sa.select(workspace.c.data)
                .join(projects, projects.c.id == workspace.c.project)
                .where(projects.c.owner == user.name, projects.c.id == pid)
            )
            stub = (data or {}).get("stub", {})
            cfg = stub.get("config", {})
            if (
                not stub.get("active")
                or cfg["path"] != "/" + path
                or cfg["method"] != request.method
            ):
                raise HTTPException(404, "No active mapping.")
            if any(
                k not in (body or {}) or body[k] != v for k, v in cfg["match"].items()
            ):
                raise HTTPException(404, "Request did not match the configured fields.")
            result = stub["mapping"]["response"]
            audit(
                conn,
                user.name,
                f"project.{pid}.mock.{stub['version']}.{result['status']}",
            )
        time.sleep(result["fixedDelayMilliseconds"] / 1000)
        return Response(
            result.get("body", json.dumps(result.get("jsonBody"))),
            status_code=result["status"],
            media_type="application/json",
        )
