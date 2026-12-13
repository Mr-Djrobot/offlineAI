import os
import time
from unittest import skipUnless
from unittest.mock import patch
from fastapi import HTTPException
from backend import pipelines as wf, banking
from test_portal import PortalBase


def graph(roles):
    nodes = [
        dict(id=str(i), role=r, x=0, y=i * 100) for i, r in enumerate(roles.split())
    ]
    return dict(
        name="Transfer",
        nodes=nodes,
        edges=[[str(i - 1), str(i)] for i in range(1, len(nodes))],
    )


class Workflow(PortalBase):
    def setUp(self):
        super().setUp()
        self.login()
        self.project()
        self.url = "/api/v1/projects/1/pipelines/"

    def post(self, action, **kwargs):
        r = self.client.post(self.url + action, json=kwargs)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def wait_for(self, status, timeout=10):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            history = self.client.get(self.url + "list").json()["runs"]
            if history and history[0]["status"] in (status, "Failed"):
                self.assertEqual(history[0]["status"], status)
                return self.client.get(
                    self.url + "detail?id=" + history[0]["id"]
                ).json()
            time.sleep(0.1)
        self.fail("Expected " + status)

    def test_schedule_and_expiry(self):
        f = self.post("save", graph=graph("trigger gate end"))["id"]
        self.post("publish", flow=f, revision=1)
        self.post("schedule", flow=f, revision=2, every=5)
        wf.tick(self.engine)
        self.assertFalse(self.client.get(self.url + "list").json()["runs"])
        with patch.object(wf, "now", return_value=int(time.time()) + 301):
            wf.tick(self.engine)
            r = self.wait_for("Waiting for approval")
        self.post("schedule", flow=f, revision=3, every=0)
        with patch.object(wf, "now", return_value=r["expires"]):
            wf.tick(self.engine)
        self.assertEqual(
            self.client.get(self.url + "detail?id=" + r["id"]).json()["status"],
            "Expired",
        )

    @skipUnless(os.getenv("TEST_LLM"), "Requires local llama.cpp")
    def test_local_risk_advice(self):
        g = graph("trigger risk end")
        g["nodes"][1].update(policy="local", focus="Identify missing transfer evidence")
        with patch.dict(os.environ, AEGIS_LLM="llama"):
            f = self.post("save", graph=g)["id"]
            self.post("publish", flow=f, revision=1)
            self.post("run", flow=f, key="risk", version=1)
            result = self.wait_for("Succeeded", 110)["steps"][1]["output"]
            self.assertEqual(result["evidence"]["recommendation"], "Hold")
            self.assertTrue(result["advice"].strip())

    def test_gate_and_cycles(self):
        for chain in [
            "trigger execute end",
            "trigger automation gate execute end",
            "trigger security automation execute end",
        ]:
            with self.assertRaises(HTTPException):
                wf.validate(wf.Definition(**graph(chain)))
        g = graph("trigger data risk end")
        g["edges"].append(["2", "1"])
        with self.assertRaises(HTTPException):
            wf.validate(wf.Definition(**g))

    def test_version_replay_and_gate(self):
        f = self.post("save", graph=graph("trigger data gate end"))["id"]
        self.post("publish", flow=f, revision=1)
        self.post("save", flow=f, revision=2, graph=graph("trigger end"))

        def launch():
            return self.post("run", flow=f, key="once", version=1)["id"]

        rid = launch()
        self.assertEqual(launch(), rid)
        for _ in range(100):
            r = self.client.get(self.url + "detail?id=" + rid).json()
            if r["status"] == "Waiting for approval":
                break
            time.sleep(0.03)
        self.assertEqual(r["status"], "Waiting for approval")
        self.assertEqual(len(r["steps"]), 2)
        self.assertEqual(
            self.client.post(
                self.url + "approve", json=dict(run=rid, key="stale", comment="review")
            ).status_code,
            409,
        )
        self.post("reject", run=rid, key="2", comment="needs revision")
        self.assertEqual(
            self.client.get(self.url + "detail?id=" + rid).json()["status"], "Rejected"
        )

    def test_synthetic_boundaries(self):
        for product in ("Transfers", "Cards", "KYC", "Loans", "Insurance", "FX"):
            cfg = banking.Dataset(
                product=product,
                mode="Boundary",
                count=7,
                fields={"region": ["East", "West"]},
            )
            batch = banking.generate(cfg)
            self.assertEqual(batch, banking.generate(cfg))
            self.assertEqual(batch["accepted"], 4)
            self.assertEqual(batch["rows"][-1]["amount"], None)
        with self.assertRaises(HTTPException):
            banking.generate(banking.Dataset(fields={"amount": ["override"]}))

    def test_mock_match_and_stop(self):
        base = "/api/v1/projects/1/"

        def action(name, rev, **kwargs):
            r = self.client.post(
                base + "work/" + name, json=dict(revision=rev, **kwargs)
            )
            self.assertEqual(r.status_code, 200, r.text)

        action(
            "stub",
            0,
            stub=dict(scenario="Duplicate payment", match={"reference": "TEST"}),
        )
        action("start-mock", 1)
        url = base + "mock/transfers"
        self.assertEqual(self.client.post(url, json={}).status_code, 404)
        self.assertEqual(
            self.client.post(url, json={"reference": "TEST"}).status_code, 409
        )
        action("stop-mock", 2)
        self.assertEqual(
            self.client.post(url, json={"reference": "TEST"}).status_code, 404
        )
