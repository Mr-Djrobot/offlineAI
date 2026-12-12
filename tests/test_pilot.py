import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import test_portal
from cryptography.exceptions import InvalidSignature
from fastapi import HTTPException

from backend import db, encoder, release, studio


class Tools(unittest.TestCase):
    def test_data_boundaries(self):
        data = studio.dataset(345, 1000)
        self.assertEqual(data, studio.dataset(345, 1000))
        self.assertEqual(1000, len({r["account"] for r in data["rows"]}))
        self.assertEqual(
            [r["expected"] for r in data["rows"][:7]],
            [
                "Rejected",
                "Accepted",
                "Accepted",
                "Accepted",
                "Rejected",
                "Rejected",
                "Rejected",
            ],
        )
        with self.assertRaises(HTTPException):
            studio.dataset(1, 1001)

    def test_mock(self):
        with patch(
            "socket.socket.connect", side_effect=AssertionError("external socket")
        ):
            rows = studio.simulate(
                '{"openapi":"3.0.0","paths":{"/a/{id}":{"get":{},"put":{}}}}'
            )
        self.assertEqual(20, len(rows))
        self.assertTrue(all(r["ok"] for r in rows))
        self.assertEqual("/a/test-id", rows[0]["mapping"]["request"]["urlPath"])
        with self.assertRaises(HTTPException):
            studio.simulate(
                '{"openapi":"3","paths":{"https://example.invalid":{"get":{}}}}'
            )

    def test_offline_exports(self):
        self.assertEqual(
            studio.convert("Confluence", "<h1>Limit</h1><p>Amount</p>"), "Limit\nAmount"
        )
        self.assertEqual(
            studio.convert("Xray", "Test key,Test summary\nABC,Verify"), "ABC | Verify"
        )
        with self.assertRaises(HTTPException):
            studio.convert("Jira", "bad\nrow")

    @unittest.skipUnless(os.getenv("AEGIS_ENCODER"), "encoder not provisioned")
    def test_semantics(self):
        with patch(
            "socket.socket.connect", side_effect=AssertionError("external socket")
        ):
            a, b = encoder.scores(
                "proof of payment",
                ["a receipt for a transaction", "account password policy"],
            )
            self.assertGreater(a, b)
            self.assertEqual(
                studio.plan("make me some fictional banking transactions"), ["data"]
            )

    def test_signatures_and_expiry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "keys"
            release.keys(root)
            public = root / "public.key"
            payload = {
                "product": "AegisQA",
                "organization": "Demo",
                "expires": "2001-01-01",
            }
            signed = release.sign(root / "private.key", payload)
            self.assertEqual(release.verify(public, signed), payload)
            path = root / "test.lic"
            path.write_text(json.dumps(signed))
            with self.assertRaises(ValueError):
                release.check_license(public, path)
            for key in ("ml_dsa_65", "signature"):
                with self.assertRaises(InvalidSignature):
                    release.verify(public, {**signed, key: "AAAA"})
            payload["organization"] = "Other"
            with self.assertRaises(InvalidSignature):
                release.verify(public, signed)


class Agent(test_portal.PortalBase):
    def test_flow(self):
        self.login()
        pid = self.project().json()["id"]
        url = f"/api/v1/projects/{pid}/work/"

        def post(action, rev, **kwargs):
            return self.client.post(url + action, json=dict(revision=rev, **kwargs))

        goal = "Prepare a full suite. Transfers above INR 10000 must be rejected."
        self.assertEqual(post("mission", 0, text=goal).status_code, 200)
        state = self.client.get(url + "state").json()
        self.assertEqual(len(state["requirements"]), 1)
        self.assertFalse(any(t["approved"] for t in state["cases"]))
        self.assertEqual(state["runs"], [])
        self.assertEqual(len(state["api"]), 10)
        self.assertEqual(len(state["dataset"]["rows"]), 25)
        self.assertEqual(
            post(
                "connect",
                1,
                source="Jira",
                text="Issue key,Summary\nQA-1,Verify limits",
            ).status_code,
            200,
        )
        self.assertEqual(post("dataset", 2, seed=44, count=10).status_code, 200)
        self.assertEqual(post("simulate", 3, text="{}").status_code, 422)
        self.assertEqual(post("pilot", 3).status_code, 200)
        self.assertEqual(post("mission", 4, text="What about limits?").status_code, 200)
        state = self.client.get(url + "state").json()
        self.assertIn("QA-1", state["missions"][-1]["advice"]["answer"])
        self.assertEqual(self.client.get(url + "audit").json()["invalid"], [])
        with self.engine.begin() as conn:
            conn.execute(
                db.events.update().where(db.events.c.id == 1).values(action="modified")
            )
        self.assertEqual(self.client.get(url + "audit").json()["invalid"], [1])
