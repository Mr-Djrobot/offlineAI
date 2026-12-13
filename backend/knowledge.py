"""Project-scoped vector storage. Keep source rows and vectors in the same transaction."""

import sqlalchemy as sa

from . import encoder


def initialize(conn):
    if conn.dialect.name != "postgresql":
        return
    conn.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS vector")
    conn.exec_driver_sql("""CREATE TABLE IF NOT EXISTS requirement_vectors(
        project INTEGER REFERENCES projects(id) ON DELETE CASCADE,
        requirement INTEGER NOT NULL, embedding vector(384) NOT NULL,
        PRIMARY KEY(project,requirement))""")


def index(conn, pid, rows):
    if conn.dialect.name != "postgresql" or not rows:
        return
    if not encoder.load():
        raise RuntimeError("PostgreSQL ingestion requires AEGIS_ENCODER")
    vectors = encoder.embed([r["text"] for r in rows])
    conn.execute(
        sa.text("""INSERT INTO requirement_vectors(project,requirement,embedding)
               VALUES (:project,:req,CAST(:vec AS vector)) ON CONFLICT(project,requirement)
               DO UPDATE SET embedding=EXCLUDED.embedding"""),
        [
            {"project": pid, "req": r["id"], "vec": str(v.tolist())}
            for r, v in zip(rows, vectors)
        ],
    )


def ranked(engine, pid, data, question):
    if engine.dialect.name != "postgresql" or not encoder.load():
        return None
    vec = encoder.embed([question])[0]
    with engine.connect() as conn:
        ids = (
            conn.execute(
                sa.text("""SELECT requirement FROM requirement_vectors
          WHERE project=:project AND (embedding <=> CAST(:vec AS vector)) <= 0.68
          ORDER BY embedding <=> CAST(:vec AS vector), requirement LIMIT 5"""),
                {"project": pid, "vec": str(vec.tolist())},
            )
            .scalars()
            .all()
        )
    rows = {r["id"]: r for r in data["requirements"]}
    return [rows[i] for i in ids if i in rows] or None
