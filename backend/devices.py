"""Administrator-assigned Appium inventory. No arbitrary remote URLs or device commands."""

import json
import os
import re
import threading
import time
from urllib.parse import quote

import httpx
from fastapi import HTTPException

from .db import audit

lock = threading.Lock()
leases = {}


def inventory(actor):
    devices = json.loads(os.getenv("AEGIS_DEVICES") or "{}")
    from .db import database, workspace, projects
    import sqlalchemy as sa
    engine=database()
    try:
        with engine.connect() as c:
            for data in c.scalars(sa.select(workspace.c.data).join(projects,workspace.c.project==projects.c.id).where(projects.c.owner==actor)):
                devices.update(data.get("devices",{}))
    except sa.exc.SQLAlchemyError:
        pass
    finally:
        engine.dispose()
    return {name: d for name, d in devices.items() if d["owner"] == actor}


def status(actor):
    with lock:
        return [
            {"name": name, "platform": d["platform"], "active": name in leases}
            for name, d in inventory(actor).items()
        ]


def command(engine, actor, pid, action, name):
    item = inventory(actor).get(name)
    if not item:
        raise HTTPException(403, "Device not assigned.")
    platform = item["platform"]
    if platform not in ("Android", "iOS"):
        raise HTTPException(422, "Unsupported platform.")
    base = item["endpoint"].rstrip("/")
    if not re.fullmatch(
        r"http://127\.0\.0\.1:\d{2,5}|https://[a-z0-9.-]+\.internal(:\d+)?", base
    ):
        raise HTTPException(422, "Use a loopback or private TLS Appium gateway.")
    with lock, httpx.Client(base_url=base, trust_env=False, timeout=60) as client:

        def call(method, path, **kwargs):
            res = client.request(method, path, **kwargs)
            res.raise_for_status()
            return res.json()["value"]

        try:
            if action == "reserve":
                if name in leases:
                    raise HTTPException(409, "Already reserved.")
                caps = {
                    "platformName": platform,
                    "appium:automationName": "UiAutomator2"
                    if platform == "Android"
                    else "XCUITest",
                    "appium:udid": item["udid"],
                    "appium:deviceName": name,
                    "appium:noReset": True,
                    "appium:newCommandTimeout": 180,
                }
                caps[
                    "appium:appPackage" if platform == "Android" else "appium:bundleId"
                ] = item["app"]
                if platform == "Android":
                    caps["appium:appActivity"] = item["activity"]
                session = call(
                    "POST", "/session", json={"capabilities": {"alwaysMatch": caps}}
                )["sessionId"]
                if not re.fullmatch("[a-zA-Z0-9-]+", session):
                    raise HTTPException(502, "Invalid session.")
                leases[name] = (pid, session)
                result = {"active": True}
            else:
                if name not in leases or leases[name][0] != pid:
                    raise HTTPException(
                        409, "Reserve this device for this project first."
                    )
                prefix = "/session/" + leases[name][1]
                if action == "screen":
                    return {"image": call("GET", prefix + "/screenshot")}
                if action == "inspect":
                    element = call(
                        "POST",
                        prefix + "/element",
                        json={"using": "accessibility id", "value": item["locator"]},
                    )
                    key = quote(element["element-6066-11e4-a52e-4f735466cecf"], safe="")
                    text = call("GET", prefix + "/element/" + key + "/text")
                    result = {
                        "passed": text == item["expected"],
                        "at": int(time.time()),
                    }
                elif action == "release":
                    call("DELETE", prefix)
                    leases.pop(name)
                    result = {"active": False}
                else:
                    raise HTTPException(404, "Unknown device action.")
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            if (
                isinstance(exc, httpx.HTTPStatusError)
                and exc.response.status_code == 404
                and action == "release"
            ):
                leases.pop(name, None)
                return {"active": False}
            raise HTTPException(
                502, "Appium request failed. Check the assigned device and app."
            )
    with engine.begin() as conn:
        audit(
            conn,
            actor,
            f"project.{pid}.device.{name}.{action}.{result.get('passed', '')}",
        )
    return result
