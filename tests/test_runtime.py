import base64
import io
import os
import secrets
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import jwt
import test_portal
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from docx import Document
from fastapi import HTTPException
from openpyxl import Workbook

from backend import db, documents, jobs, knowledge, quality


class Documents(unittest.TestCase):
    def test_formats(self):
        def stream(doc):
            buf = io.BytesIO()
            doc.save(buf)
            return buf.getvalue()

        document = Document()
        document.add_paragraph("Synthetic amount")
        book = Workbook()
        book.active.append(["Synthetic amount"])
        for name, raw in {
            "sample.docx": stream(document),
            "sample.xlsx": stream(book),
            "sample.txt": b"Synthetic amount",
            "sample.md": b"Synthetic amount",
            "sample.csv": b"Synthetic amount,1",
            "sample.json": b'{"value":"Synthetic amount"}',
            "sample.yaml": b"value: Synthetic amount",
        }.items():
            row = documents.parse(name, raw)[0]
            self.assertIn("Synthetic amount", row["text"])
            self.assertTrue(row["location"])
        with self.assertRaises(ValueError):
            documents.parse("bad.yml", b"data: &x [1,2]\ncopy: *x")

    def test_pdf(self):
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

        writer = PdfWriter()
        page = writer.add_blank_page(200, 200)
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
        )
        content = DecodedStreamObject()
        content.set_data(b"BT /F1 12 Tf 10 100 Td (Transfer receipt) Tj ET")
        page[NameObject("/Contents")] = writer._add_object(content)
        buf = io.BytesIO()
        writer.write(buf)
        self.assertEqual(
            documents.parse("demo.pdf", buf.getvalue())[0]["text"], "Transfer receipt"
        )

    @unittest.skipUnless(os.getenv("TEST_PG_URL"), "Requires disposable postgres")
    def test_pgvector(self):
        engine = db.sa.create_engine(
            os.environ["TEST_PG_URL"], connect_args={"prepare_threshold": None}
        )
        self.addCleanup(engine.dispose)
        db.migrate(engine)
        owner = secrets.token_hex(6)
        with patch.dict(os.environ, AEGIS_AUDIT_KEY=secrets.token_hex(32)):
            db.create_user(engine, owner, "editor", secrets.token_hex(12))
        rows = [
            dict(id=1, text="Customer payment receipt"),
            dict(id=2, text="Password policy"),
        ]
        with engine.begin() as c:
            ids = [
                c.execute(
                    db.projects.insert().values(owner=owner, name=n, created=1)
                ).inserted_primary_key[0]
                for n in ("a", "b")
            ]
            knowledge.index(c, ids[0], rows)
        self.assertEqual(
            knowledge.ranked(engine, ids[0], {"requirements": rows}, "payment receipt")[
                0
            ]["id"],
            1,
        )
        self.assertIsNone(
            knowledge.ranked(engine, ids[1], {"requirements": rows}, "payment receipt")
        )


class Controls(test_portal.PortalBase):
    def test_oidc(self):
        import tempfile

        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        (directory / "pub").write_bytes(
            key.public_key().public_bytes(
                serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
        )
        (directory / "map").write_text('{"user-id":"alice"}')
        with patch.dict(
            os.environ,
            AEGIS_IDENTITY="oidc",
            AEGIS_ISSUER="https://login.internal",
            AEGIS_AUDIENCE="portal",
            AEGIS_IDP_KEY=str(directory / "pub"),
            AEGIS_SUBJECTS=str(directory / "map"),
        ):
            self.assertEqual(self.login().status_code, 403)
            self.assertEqual(self.dashboard().status_code, 401)
            claims = dict(
                sub="user-id",
                iss="https://login.internal",
                aud="portal",
                iat=int(time.time()),
                exp=int(time.time()) + 120,
            )
            for amr, aud, status in [
                (["pwd"], "portal", 403),
                (["mfa"], "other", 401),
                (["mfa"], "portal", 200),
            ]:
                signed = jwt.encode(
                    {**claims, "amr": amr, "aud": aud}, key, algorithm="RS256"
                )
                self.client.headers["Authorization"] = "Bearer " + signed
                self.assertEqual(self.dashboard().status_code, status)

    def test_ingestion_metrics(self):
        self.login()
        pid = self.project().json()["id"]
        url = f"/api/v1/projects/{pid}/work/"
        payload = dict(
            revision=0,
            document=base64.b64encode(b'{"policy":"review required"}').decode(),
            source="synthetic.json",
        )
        self.assertEqual(
            self.client.post(url + "document", json=payload).status_code, 200
        )
        self.assertEqual(
            self.client.get(url + "state").json()["requirements"][0]["location"],
            "$/policy",
        )
        self.assertEqual(
            self.client.post(
                url + "document", json={**payload, "revision": 1}
            ).status_code,
            409,
        )
        self.assertEqual(self.client.get("/internal/metrics").status_code, 403)
        with patch.dict(os.environ, AEGIS_METRICS_TOKEN=secrets.token_hex(20)):
            self.assertIn(
                "aegis_http_requests",
                self.client.get(
                    "/internal/metrics",
                    headers={
                        "authorization": "Bearer " + os.environ["AEGIS_METRICS_TOKEN"]
                    },
                ).text,
            )

    def test_reservation(self):
        self.login()
        pid = self.project().json()["id"]
        url = f"/api/v1/projects/{pid}/work/"
        for i, action in enumerate(["import", "design", "approve"]):
            r = self.client.post(
                url + action, json=dict(revision=i, source="Transfer sandbox", target=1)
            )
            self.assertEqual(r.status_code, 200)
        params = dict(target=1, revision=3, digest="wrong")
        self.assertEqual(self.client.post(url + "run", json=params).status_code, 409)
        case = self.client.get(url + "state").json()["cases"][0]
        params["digest"] = jobs.sha(case["scripts"]["Playwright"])
        with (
            patch.dict(os.environ, AEGIS_BROKER="memory://"),
            patch.object(jobs.run, "delay") as dispatch,
        ):
            self.assertEqual(
                self.client.post(url + "run", json=params).status_code, 200
            )
            self.assertEqual(
                self.client.post(url + "run", json=params).status_code, 409
            )
            self.assertEqual(dispatch.call_count, 1)
        with self.assertRaises(HTTPException):
            quality.scripts({**case, "selector": "other"})
