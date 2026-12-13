"""Offline pilot release builder and verifier. Run this file from a trusted copy."""

import argparse
import base64
import hashlib
import json
import subprocess
import sys
from datetime import date
from pathlib import Path, PurePosixPath
from zipfile import ZIP_DEFLATED, ZipFile

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives.asymmetric.mldsa import (
    MLDSA65PrivateKey,
    MLDSA65PublicKey,
)


def canonical(payload):
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()


def sign(private, payload):
    raw = Path(private).read_bytes()
    key = Ed25519PrivateKey.from_private_bytes(raw[:32])
    pq = MLDSA65PrivateKey.from_seed_bytes(raw[32:])
    return {
        "payload": payload,
        "signature": base64.b64encode(key.sign(canonical(payload))).decode(),
        "ml_dsa_65": base64.b64encode(pq.sign(canonical(payload))).decode(),
    }


def verify(public, envelope):
    raw = Path(public).read_bytes()
    key = Ed25519PublicKey.from_public_bytes(raw[:32])
    pq = MLDSA65PublicKey.from_public_bytes(raw[32:])
    key.verify(
        base64.b64decode(envelope["signature"], validate=True),
        canonical(envelope["payload"]),
    )
    pq.verify(
        base64.b64decode(envelope["ml_dsa_65"], validate=True),
        canonical(envelope["payload"]),
    )
    return envelope["payload"]


def check_license(public, license_path):
    payload = verify(public, json.loads(Path(license_path).read_text()))
    if payload.get("product") != "AegisQA" or not payload.get("organization"):
        raise ValueError("Wrong entitlement")
    if date.fromisoformat(payload["expires"]) < date.today():
        raise ValueError("Expired entitlement")
    return payload


def keys(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    key = Ed25519PrivateKey.generate()
    pq = MLDSA65PrivateKey.generate()
    (directory / "private.key").write_bytes(
        key.private_bytes_raw() + pq.private_bytes_raw()
    )
    (directory / "public.key").write_bytes(
        key.public_key().public_bytes_raw() + pq.public_key().public_bytes_raw()
    )


def pack(private, destination):
    root = Path(__file__).resolve().parents[1]
    files = [
        root / "requirements.lock",
        root / "execution/approved.ts.in",
        root / "execution/TransferTest.java.in",
        root / "execution/package.json",
        root / "execution/pnpm-lock.yaml",
        root / "execution/transfer.html",
        root / "frontend/dist/index.html",
        root / "frontend/pnpm-lock.yaml",
    ]
    files.extend((root / "backend").glob("*.py"))
    files.extend((root / "frontend/dist/assets").glob("*.js"))
    files.extend((root / "frontend/dist/assets").glob("*.css"))
    files.extend((root / "frontend/dist/assets").glob("*.woff2"))
    wheels = list((root / ".pilot/wheels").glob("*.whl"))
    if not wheels:
        raise ValueError("Stage matching wheels first")
    entries = {p.relative_to(root).as_posix(): p for p in files}
    entries.update({"wheels/" + p.name: p for p in wheels})
    manifest = {
        n: hashlib.sha256(p.read_bytes()).hexdigest() for n, p in entries.items()
    }
    with ZipFile(destination, "x", compression=ZIP_DEFLATED) as bundle:
        for name, path in entries.items():
            bundle.write(path, name)
        bundle.writestr("manifest.json", canonical(sign(private, manifest)))


def install(public, bundle, target, license_path):
    check_license(public, license_path)
    target = Path(target)
    with ZipFile(bundle) as z:
        manifest = verify(public, json.loads(z.read("manifest.json")))
        if sorted(z.namelist()) != sorted([*manifest, "manifest.json"]):
            raise ValueError("Unexpected release contents")
        for name, digest in manifest.items():
            path = PurePosixPath(name)
            if path.is_absolute() or ".." in path.parts or ":" in name or "\\" in name:
                raise ValueError("Unsafe release path")
            if hashlib.sha256(z.read(name)).hexdigest() != digest:
                raise ValueError("Release verification failed")
        target.mkdir(parents=True, exist_ok=False)
        z.extractall(target)
    (target / "public.key").write_bytes(Path(public).read_bytes())
    (target / "pilot.lic").write_bytes(Path(license_path).read_bytes())
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "--isolated",
            "install",
            "--no-index",
            "--no-cache-dir",
            "--only-binary=:all:",
            "--find-links",
            "wheels",
            "--target",
            ".deps",
            "-r",
            "requirements.lock",
        ],
        cwd=target,
        check=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    subs = parser.add_subparsers(dest="command", required=True)
    for command, params in {
        "keys": ["directory"],
        "issue": ["private", "organization", "expires", "license"],
        "pack": ["private", "bundle"],
        "install": ["public", "bundle", "target", "license"],
    }.items():
        sub = subs.add_parser(command)
        for param in params:
            sub.add_argument(param)
    a = parser.parse_args()
    if a.command == "keys":
        keys(a.directory)
    elif a.command == "issue":
        payload = dict(
            product="AegisQA",
            organization=a.organization,
            expires=date.fromisoformat(a.expires).isoformat(),
        )
        with open(a.license, "x") as f:
            json.dump(sign(a.private, payload), f)
    elif a.command == "pack":
        pack(a.private, a.bundle)
    else:
        install(a.public, a.bundle, a.target, a.license)
