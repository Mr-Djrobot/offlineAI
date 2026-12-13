"""Authenticate gateway-provided ID tokens against a provisioned offline trust anchor."""

import json
import os
from pathlib import Path

import jwt
import sqlalchemy as sa
from fastapi import HTTPException

from .db import users


def enabled():
    return os.getenv("AEGIS_IDENTITY", "local") == "oidc"


def validate():
    if os.getenv("AEGIS_IDENTITY", "local") not in ("local", "oidc"):
        raise RuntimeError("Unknown identity mode")
    if os.getenv("AEGIS_NETWORK") == "compose" and not enabled():
        raise RuntimeError("Network deployment requires OIDC")
    if enabled():
        for key in (
            "AEGIS_ISSUER",
            "AEGIS_AUDIENCE",
            "AEGIS_PUBLIC_HOST",
            "AEGIS_IDP_KEY",
            "AEGIS_SUBJECTS",
        ):
            if not os.getenv(key):
                raise RuntimeError("Missing identity configuration: " + key)
        if not os.environ["AEGIS_ISSUER"].startswith("https://"):
            raise RuntimeError("HTTPS issuer required")
        Path(os.environ["AEGIS_IDP_KEY"]).read_bytes()
        json.loads(Path(os.environ["AEGIS_SUBJECTS"]).read_text())


def current(conn, request):
    header = request.headers.get("authorization", "")
    if not header.startswith("Bearer "):
        raise HTTPException(401, "SSO required.")
    try:
        claims = jwt.decode(
            header[7:],
            Path(os.environ["AEGIS_IDP_KEY"]).read_bytes(),
            algorithms=["RS256"],
            audience=os.environ["AEGIS_AUDIENCE"],
            issuer=os.environ["AEGIS_ISSUER"],
            options={"require": ["exp", "iat", "sub", "iss", "aud"]},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Invalid identity token.")
    if "mfa" not in (claims.get("amr") if isinstance(claims.get("amr"), list) else []):
        raise HTTPException(403, "MFA required.")
    mapping = json.loads(Path(os.environ["AEGIS_SUBJECTS"]).read_text())
    user = conn.execute(
        sa.select(users.c.name, users.c.role).where(
            users.c.name == mapping.get(claims["sub"])
        )
    ).first()
    if not user:
        raise HTTPException(403, "User not provisioned.")
    return user
