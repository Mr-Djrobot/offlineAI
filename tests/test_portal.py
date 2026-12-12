import os
import secrets
import socket
import tempfile
import unittest
from unittest.mock import patch

import sqlalchemy as sa
from fastapi.testclient import TestClient

from backend import main
from backend.db import create_user, events, migrate, sessions, users


class PortalBase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.engine = sa.create_engine("sqlite:///" + tmp.name + "/test.db")
        self.addCleanup(self.engine.dispose)
        self.enterContext(patch.object(main, "engine", self.engine))
        self.enterContext(patch.dict(os.environ, AEGIS_AUDIT_KEY=secrets.token_hex(32)))
        self.client = self.enterContext(TestClient(main.app, base_url="https://localhost"))
        self.client.headers["X-Aegis"] = "portal"
        self.password = secrets.token_urlsafe(20)
        create_user(self.engine, "alice", "editor", self.password)

    def login(self, name="alice", password=None):
        return self.client.post("/api/v1/login", json=dict(name=name, password=password or self.password))

    def dashboard(self):
        return self.client.get("/api/v1/dashboard")

    def project(self, name="Savings"):
        return self.client.post("/api/v1/projects", json={"name": name})


class Portal(PortalBase):
    def test_session(self):
        self.assertEqual(self.dashboard().status_code, 401)
        self.assertEqual(self.project().status_code, 401)
        cookie = self.login().headers["set-cookie"].lower()
        for flag in ("httponly", "secure", "samesite=strict"):
            self.assertIn(flag, cookie)
        token = self.client.cookies["sid"]
        self.assertEqual(self.client.post("/api/v1/logout").status_code, 204)
        self.client.cookies.set("sid", token)
        self.assertEqual(self.dashboard().status_code, 401)

    def test_expired(self):
        self.login()
        with self.engine.begin() as conn:
            conn.execute(sessions.update().values(expires=1))
        self.assertEqual(self.dashboard().status_code, 401)

    def test_lockout(self):
        for _ in range(5):
            self.assertEqual(self.login(password="invalid").status_code, 401)
        self.assertEqual(self.login().status_code, 401)
        self.assertEqual(self.dashboard().status_code, 401)

    def test_isolation(self):
        self.login()
        self.assertEqual(self.project().status_code, 201)
        self.assertEqual(self.project(" Savings ").status_code, 409)
        self.assertEqual(self.project("  ").status_code, 422)
        for role in ("editor", "viewer"):
            create_user(self.engine, role, role, self.password)
            self.login(role)
            self.assertEqual(self.dashboard().json()["projects"], [])
        self.assertEqual(self.project().status_code, 403)

    def test_persistence_and_audit(self):
        self.login()
        self.project()
        self.engine.dispose()
        migrate(self.engine)
        self.assertEqual(self.dashboard().json()["projects"][0]["name"], "Savings")
        with self.engine.connect() as conn:
            self.assertNotEqual(conn.scalar(sa.select(users.c.digest)), self.password)
            self.assertNotEqual(conn.scalar(sa.select(sessions.c.token_hash)), self.client.cookies["sid"])
            self.assertEqual(conn.scalar(sa.select(sa.func.count()).select_from(events)), 3)

    def test_offline(self):
        with patch.object(socket.socket, "connect", side_effect=AssertionError("outbound connection")):
            self.assertEqual(self.login().status_code, 200)
            self.assertEqual(self.project().status_code, 201)
            self.assertEqual(self.dashboard().status_code, 200)

    def test_request_boundaries(self):
        self.assertEqual(self.client.get("/api/v1/dashboard", headers={"Host":"other"}).status_code, 400)
        del self.client.headers["X-Aegis"]
        self.assertEqual(self.login().status_code, 403)
        self.assertEqual(self.dashboard().status_code, 401)
