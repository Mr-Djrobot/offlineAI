"""Read only administrator-assigned offline exports. No remote URLs from clients."""

import json
import os
from pathlib import Path

from defusedxml.ElementTree import fromstring
from fastapi import HTTPException


def snapshots(actor, pid):
    root = os.getenv("AEGIS_EXPORTS")
    if not root:
        return {}
    base = Path(root).resolve() / actor / str(pid)
    return {
        k: base / name
        for k, name in {
            "GitLab": "gitlab.json",
            "Bitbucket": "bitbucket.json",
            "Jenkins": "junit.xml",
            "Jira": "jira.csv",
            "Xray": "xray.csv",
            "Confluence": "page.html",
        }.items()
        if (base / name).is_file() and (base / name).resolve().is_relative_to(base)
    }


def read(actor, pid, provider):
    path = snapshots(actor, pid).get(provider)
    if not path:
        raise HTTPException(404, "No assigned export.")
    with path.open("rb") as f:
        raw = f.read(64001)
    if len(raw) > 64000:
        raise HTTPException(422, "Export too large.")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeError:
        raise HTTPException(422, "Expected UTF-8.")


def parse(source, text):
    try:
        if source == "Jenkins":
            root = fromstring(text)
            return [
                " ".join(f"{c.attrib['classname']} | {c.attrib['name']}".split())
                for c in root.iter("testcase")
                if c.find("failure") is not None or c.find("error") is not None
            ]
        data = json.loads(text)
        if source == "Bitbucket":
            data = data["values"]
        return [
            " ".join(
                f"{source}-{item.get('iid') or item['id']} | {item['title']}".split()
            )
            for item in data
        ]
    except (ValueError, KeyError, TypeError, AttributeError, SyntaxError):
        raise HTTPException(422, "Invalid issue export or JUnit XML.")
