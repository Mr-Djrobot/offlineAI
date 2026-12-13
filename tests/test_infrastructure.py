import json
import os
import unittest
from unittest.mock import patch

import httpx
import test_portal
import yaml

from backend import devices, quality, studio


class Infra(test_portal.PortalBase):
    def test_android_and_ios(self):
        for platform in ("Android", "iOS"):
            self.exercise_device(platform)

    def exercise_device(self, platform):
        config = {
            "owner": "alice",
            "platform": platform,
            "endpoint": "http://127.0.0.1:4723",
            "app": "aegis.fixture",
            "udid": "synthetic",
            "activity": "Main",
            "locator": "receipt",
            "expected": "Complete",
        }
        requests = []

        def mock(req):
            requests.append(req)
            values = {
                "/session": {"sessionId": "abc"},
                "/session/abc/screenshot": "image",
                "/session/abc/element": {
                    "element-6066-11e4-a52e-4f735466cecf": "found"
                },
                "/session/abc/element/found/text": "Complete",
                "/session/abc": None,
            }
            return httpx.Response(200, json={"value": values[req.url.path]})

        real = httpx.Client

        def client(**kwargs):
            return real(transport=httpx.MockTransport(mock), **kwargs)

        def call(action, actor="alice", pid=1):
            return devices.command(self.engine, actor, pid, action, "demo")

        with (
            patch.dict(os.environ, AEGIS_DEVICES=json.dumps({"demo": config})),
            patch.object(devices.httpx, "Client", client),
        ):
            self.assertTrue(call("reserve")["active"])
            caps = json.loads(requests[0].content)["capabilities"]["alwaysMatch"]
            self.assertEqual(
                caps["appium:automationName"],
                "UiAutomator2" if platform == "Android" else "XCUITest",
            )
            for actor, pid in (("bob", 1), ("alice", 2)):
                with self.assertRaises(devices.HTTPException):
                    call("screen", actor, pid)
            self.assertEqual(call("screen")["image"], "image")
            self.assertTrue(call("inspect")["passed"])
            self.assertFalse(call("release")["active"])


class Deployment(unittest.TestCase):
    def test_private_topology(self):
        with open("deploy/compose.yaml") as f:
            compose = yaml.safe_load(f)
        for name in ("db", "broker", "llm", "api", "worker", "prometheus"):
            service = compose["services"][name]
            self.assertNotIn("ports", service)
            self.assertTrue(
                all(compose["networks"][n]["internal"] for n in service["networks"])
            )
        for service in compose["services"].values():
            self.assertEqual(service["pull_policy"], "never")
            self.assertTrue(
                all(p.startswith("127.0.0.1:") for p in service.get("ports", []))
            )

    def test_exports(self):
        self.assertEqual(
            studio.convert("GitLab", '[{"iid":1,"title":"Review"}]'),
            "GitLab-1 | Review",
        )
        self.assertEqual(
            studio.convert("Bitbucket", '{"values":[{"id":2,"title":"Fix"}]}'),
            "Bitbucket-2 | Fix",
        )
        self.assertEqual(
            studio.convert(
                "Jenkins",
                '<testsuite><testcase classname="A" name="limit"><failure/></testcase></testsuite>',
            ),
            "A | limit",
        )

    @unittest.skipUnless(os.getenv("TEST_LLM"), "Requires local llama.cpp")
    def test_model_graph(self):
        with patch.dict(os.environ, AEGIS_LLM="llama"):
            d = {"requirements": [], "cases": [], "runs": [], "repairs": []}
            studio.orchestrate(
                d,
                "Transfers require a six digit authorization code.",
                quality.design,
                quality.answer,
            )
            self.assertTrue(any(t["origin"] == "Local LLM" for t in d["cases"]))
            self.assertTrue(all(not t["approved"] for t in d["cases"]))
            self.assertEqual(d["missions"][0]["nodes"][-1], "guard")
            response = quality.answer(
                d, "How many digits are required for the authorization code?"
            )
            self.assertIn("llama.cpp", response["mode"])
            self.assertRegex(response["answer"].lower(), "six|6")

    @unittest.skipUnless(
        os.getenv("AEGIS_SELENIUM_JAR"), "Requires Java and EdgeDriver"
    )
    def test_java(self):
        data = {"runs": []}
        quality.execute(
            data,
            dict(
                id=1,
                amount=10001,
                expected="Rejected",
                selector="#submit-transfer",
                approved=True,
                language="Selenium",
            ),
            "fixture",
        )
        self.assertEqual(data["runs"][0]["status"], "Passed")
