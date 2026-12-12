import os
from unittest.mock import patch
from types import SimpleNamespace

import test_portal
from backend import db, quality


class Workflow(test_portal.PortalBase):
    def setUp(self):
        super().setUp()
        self.login()
        self.pid = self.project().json()["id"]
        self.url = f"/api/v1/projects/{self.pid}/work/"

    def post(self, action, revision=0, **args):
        return self.client.post(self.url+action, json=dict(revision=revision, **args))

    def test_scope_and_approval(self):
        self.assertEqual(self.post("import", source="Transfer sandbox").status_code, 200)
        self.assertEqual(self.post("design", 1).status_code, 200)
        self.assertEqual(self.post("run", 2, target=1).status_code, 409)
        self.assertEqual(self.post("approve", 1, target=1).status_code, 409)
        state = self.client.get(self.url+"state").json()
        self.assertEqual(len(state["cases"]), 8)
        self.assertFalse(any(c["approved"] for c in state["cases"]))
        db.create_user(self.engine, "bob", "editor", self.password)
        self.login("bob")
        self.assertEqual(self.client.get(self.url+"state").status_code, 404)
        self.assertEqual(self.post("ask", text="Transfers").status_code, 404)

    def test_local_adapters(self):
        self.post("import", text="Refunds require approval.\nTransfer limit is 100.")
        with patch.dict(os.environ, AEGIS_MODEL="local", AEGIS_DEVICE_OWNER="alice", AEGIS_APPIUM_SESSION="abc"):
            reply = SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"response":"R2","value":"abcd"})
            with patch.object(quality.httpx, "post", return_value=reply) as model:
                result = self.post("ask", 1, text="transfer").json()
                self.assertEqual(result["refs"][0]["line"], 2)
                self.assertEqual(result["answer"], "R2")
                self.assertEqual(model.call_args.args[0], "http://127.0.0.1:11434/api/generate")
            with patch.object(quality.httpx, "get", return_value=reply) as device:
                self.assertEqual(self.post("frame", 1).json()["image"], "abcd")
                self.assertEqual(device.call_args.args[0], "http://127.0.0.1:4723/session/abc/screenshot")

    def test_migration(self):
        with self.engine.begin() as conn:
            db.workspace.drop(conn)
            conn.execute(db.version.update().values(revision=1))
        db.migrate(self.engine)
        db.migrate(self.engine)
        self.assertEqual(self.client.get(self.url+"state").json()["revision"], 0)
        self.assertEqual(self.dashboard().json()["projects"][0]["id"], self.pid)
