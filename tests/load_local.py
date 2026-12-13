"""Small in-process workload using disposable synthetic accounts. No external targets."""

import concurrent.futures
import os
import secrets
import statistics
import tempfile
import time
from pathlib import Path

import sqlalchemy as sa
from fastapi.testclient import TestClient

from backend import db, main


def benchmark():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["AEGIS_AUDIT_KEY"] = secrets.token_hex(32)
        main.engine = sa.create_engine("sqlite:///" + str(Path(tmp) / "pilot.db"))
        try:
            with TestClient(main.app, base_url="https://localhost") as client:
                password = secrets.token_hex(20)
                db.create_user(main.engine, "pilot", "editor", password)
                client.headers["X-Aegis"] = "portal"
                client.post(
                    "/api/v1/login", json=dict(name="pilot", password=password)
                ).raise_for_status()
                for i in range(10):
                    client.post(
                        "/api/v1/projects", json=dict(name=f"Synthetic {i}")
                    ).raise_for_status()

                def read(i):
                    start = time.perf_counter()
                    response = client.get("/api/v1/dashboard")
                    response.raise_for_status()
                    assert len(response.json()["projects"]) == 10
                    return 1000 * (time.perf_counter() - start)

                for n in [1, 4, 8]:
                    start = time.perf_counter()
                    with concurrent.futures.ThreadPoolExecutor(n) as pool:
                        samples = sorted(pool.map(read, range(100)))
                    print(
                        f"{n} threads, 100 successes, median {statistics.median(samples):.1f} ms, p95 {samples[94]:.1f} ms, {100 / (time.perf_counter() - start):.1f} requests/s"
                    )
        finally:
            main.engine.dispose()


if __name__ == "__main__":
    benchmark()
