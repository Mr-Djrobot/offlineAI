"""Bounded offline extraction. Run in a short-lived process, without opening links."""

import csv
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path
from textwrap import wrap

MAX_BYTES = 4 * 1024 * 1024


def entries(name, raw):
    ext = Path(name).suffix.lower()
    if ext in (".docx", ".xlsx"):
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if (
                len(z.infolist()) > 1500
                or sum(i.file_size for i in z.infolist()) > 24 * 1024 * 1024
            ):
                raise ValueError("Archive exceeds limits")
    if ext == ".docx":
        from docx import Document
        from docx.table import Table

        doc = Document(io.BytesIO(raw))
        for i, block in enumerate(doc.iter_inner_content(), 1):
            if isinstance(block, Table):
                for j, row in enumerate(block.rows, 1):
                    yield f"table {i}, row {j}", " | ".join(c.text for c in row.cells)
            else:
                yield f"paragraph {i}", block.text
    elif ext == ".xlsx":
        from openpyxl import load_workbook

        book = load_workbook(
            io.BytesIO(raw), read_only=True, data_only=True, keep_links=False
        )
        for sheet in book.worksheets:
            if (sheet.max_column or 0) > 128 or (sheet.max_row or 0) > 10000:
                raise ValueError("Worksheet too large")
            for i, row in enumerate(sheet.values, 1):
                yield (
                    f"{sheet.title}, row {i}",
                    " | ".join(str(v) for v in row if v is not None),
                )
        book.close()
    elif ext == ".pdf":
        from pypdf import PdfReader

        pdf = PdfReader(io.BytesIO(raw))
        if pdf.is_encrypted or len(pdf.pages) > 100:
            raise ValueError("Encrypted or large PDF")
        for i, page in enumerate(pdf.pages, 1):
            for line in (page.extract_text() or "").splitlines():
                yield f"page {i}", line
    elif ext == ".csv":
        for i, row in enumerate(csv.reader(io.StringIO(raw.decode("utf-8-sig"))), 1):
            yield f"row {i}", " | ".join(row)
    elif ext in (".json", ".yaml", ".yml"):
        import yaml

        text = raw.decode("utf-8-sig")
        if ext == ".json":
            obj = json.loads(text)
        else:
            if any(isinstance(t, yaml.tokens.AliasToken) for t in yaml.scan(text)):
                raise ValueError("Aliases not permitted")
            obj = yaml.safe_load(text)

        def visit(value, path):
            if isinstance(value, (list, dict)):
                for k, v in (
                    value.items() if isinstance(value, dict) else enumerate(value)
                ):
                    yield from visit(v, f"{path}/{k}")
            elif value is not None:
                yield path, str(value)

        yield from visit(obj, "$")
    elif ext in (".md", ".txt"):
        for n, line in enumerate(raw.decode("utf-8-sig").splitlines(), 1):
            yield f"line {n}", line
    else:
        raise ValueError("Unsupported format")


def parse(name, raw):
    if not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("File size")
    digest = hashlib.sha256(raw).hexdigest()
    rows = []
    for i, (loc, text) in enumerate(entries(name, raw), 1):
        if i > 10000 or len(loc) > 300 or chr(0) in text:
            raise ValueError("Invalid source")
        for part in wrap(" ".join(text.split()), 800):
            rows.append(
                dict(source=name, line=i, location=loc, text=part, sha256=digest)
            )
            if len(rows) > 200:
                raise ValueError("More than 200 chunks")
    if not rows:
        raise ValueError("No readable text")
    return rows


if __name__ == "__main__":
    print(json.dumps(parse(sys.argv[1], sys.stdin.buffer.read(MAX_BYTES + 1))))
