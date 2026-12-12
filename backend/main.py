import hashlib
import os
import secrets
import time
from contextlib import asynccontextmanager
from pathlib import Path

import sqlalchemy as sa
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, SecretStr
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .db import audit, database, migrate, password_hash, projects, sessions, users

engine = database()
ttl = 8 * 3600


@asynccontextmanager
async def lifespan(app):
    root = Path(__file__).resolve().parents[1]
    if (root/"manifest.json").exists() or os.getenv("AEGIS_LICENSE"):
        from .release import check_license
        app.state.license = check_license(os.getenv("AEGIS_PUBLIC_KEY",root/"public.key"),
                                          os.getenv("AEGIS_LICENSE",root/"pilot.lic"))
    if len(os.getenv("AEGIS_AUDIT_KEY", "")) < 32:
        raise RuntimeError("Set AEGIS_AUDIT_KEY before starting the portal")
    migrate(engine)
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])


@app.middleware("http")
async def protect(request: Request, call_next):
    from datetime import date
    license_info = getattr(app.state, "license", None)
    if license_info and license_info["expires"] < date.today().isoformat():
        return JSONResponse({"detail":"Offline license expired."}, 403)
    if request.method == "POST" and request.headers.get("x-aegis") != "portal":
        return JSONResponse({"detail": "Missing portal header"}, 403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({"detail": "Check the supplied fields."}, 422)


class Credentials(BaseModel):
    name: str = Field(pattern=r"^[a-z0-9_.-]{1,64}$")
    password: SecretStr = Field(max_length=256)


class Project(BaseModel):
    name: str = Field(min_length=1, max_length=100)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def current(conn, request):
    statement = sa.select(users.c.name, users.c.role).join(
        sessions, users.c.name == sessions.c.owner).where(
        sessions.c.token_hash == digest(request.cookies.get("sid", "")),
        sessions.c.expires > int(time.time()))
    user = conn.execute(statement).first()
    if not user:
        raise HTTPException(401, "Sign in to continue.")
    return user


@app.post("/api/v1/login")
def login(body: Credentials, request: Request, response: Response):
    now = int(time.time())
    with engine.begin() as conn:
        match = users.c.name == body.name
        user = conn.execute(sa.select(users).where(match).with_for_update()).first()
        actual = password_hash(body.password.get_secret_value(), user.salt if user else "00"*16)
        valid = user and secrets.compare_digest(actual, user.digest) and now >= user.blocked_until
        if valid:
            conn.execute(users.update().where(match).values(attempts=0, blocked_until=0))
            token = secrets.token_urlsafe(32)
            conn.execute(sessions.delete().where(sa.or_(sessions.c.expires <= now,
                sessions.c.token_hash == digest(request.cookies.get("sid", "")))))
            conn.execute(sessions.insert().values(owner=user.name, token_hash=digest(token), expires=now+ttl))
            audit(conn, user.name, "login.success")
        else:
            if user and now >= user.blocked_until:
                lock = user.attempts >= 4
                conn.execute(users.update().where(match).values(
                    attempts=0 if lock else user.attempts+1, blocked_until=now+300 if lock else 0))
            audit(conn, body.name, "login.denied")
    if not valid:
        raise HTTPException(401, "Sign-in failed. Check your credentials or try again later.")
    response.set_cookie("sid", token, max_age=ttl, httponly=True, samesite="strict",
                        secure=request.url.scheme == "https")
    return {"name": user.name}


@app.post("/api/v1/logout", status_code=204)
def logout(request: Request, response: Response):
    with engine.begin() as conn:
        owner = conn.scalar(sessions.delete().where(
            sessions.c.token_hash == digest(request.cookies.get("sid", ""))).returning(sessions.c.owner))
        if owner:
            audit(conn, owner, "logout")
    response.delete_cookie("sid")


@app.get("/api/v1/dashboard")
def dashboard(request: Request):
    with engine.connect() as conn:
        user = current(conn, request)
        rows = conn.execute(sa.select(projects.c.id, projects.c.name, projects.c.created)
            .where(projects.c.owner == user.name).order_by(projects.c.id.desc())).mappings()
        return {"name": user.name, "role": user.role, "projects": [dict(row) for row in rows]}


@app.post("/api/v1/projects", status_code=201)
def create(body: Project, request: Request):
    with engine.begin() as conn:
        user = current(conn, request)
        if user.role != "editor":
            raise HTTPException(403, "Editor access required.")
        name = body.name.strip()
        if not name or not name.isprintable():
            raise HTTPException(422, "Enter a project name.")
        try:
            result = conn.execute(projects.insert().values(
                name=name, owner=user.name, created=int(time.time())))
        except sa.exc.IntegrityError:
            raise HTTPException(409, "That project already exists.")
        project_id = result.inserted_primary_key[0]
        audit(conn, user.name, f"project.created.{project_id}")
        return {"id": project_id}


from .quality import register
register(app, current, lambda: engine)

app.mount("/", StaticFiles(directory=Path(__file__).resolve().parents[1] / "frontend/dist",
                           html=True, check_dir=False))
