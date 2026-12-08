"""Validate a book-owned viewing declaration against a pinned Sabiqah checkout.

This offline command prints a proposed checksum binding for a future release
closure. It never writes to the declaration, canonical book, or release.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "profiles/sabiqah-view-v1.json"


def verify_identity(profile, manifest):
    if not re.fullmatch("[0-9a-f]{40}", profile["revision"]):
        raise ValueError("Expected a full Sabiqah commit")
    for key in ("book", "view", "formatVersion"):
        if manifest.get(key) != profile[key]:
            raise ValueError(f"Declaration disagrees with book profile: {key}")
    if (manifest.get("origin") != "book-declaration"
            or manifest.get("source", {}).get("repository") != profile["bookRepository"]):
        raise ValueError("Expected a declaration owned by this book")


def validate(checkout, directory):
    profile = json.loads(PROFILE.read_bytes())
    data = (directory / "manifest.json").read_bytes()
    manifest = json.loads(data)
    verify_identity(profile, manifest)
    head = subprocess.check_output(["git", "-C", checkout, "rev-parse", "HEAD"], text=True).strip()
    if head != profile["revision"]:
        raise ValueError("Sabiqah checkout does not match the reviewed revision")
    subprocess.run(["git", "-C", checkout, "diff", "--quiet", "HEAD", "--"], check=True)
    subprocess.run(["node", "tools/book-view/cli.mjs", "validate", str(directory.resolve())],
                   cwd=checkout, check=True, stdout=subprocess.DEVNULL)
    if (directory / "manifest.json").read_bytes() != data:
        raise ValueError("Declaration changed during validation")
    return {"book": manifest["book"], "edition": manifest["edition"], "view": manifest["view"],
            "formatVersion": manifest["formatVersion"], "specificationCommit": head,
            "manifestSha256": hashlib.sha256(data).hexdigest(),
            "sourceManifestSha256": manifest["source"]["manifestSha256"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sabiqah", required=True, type=Path)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(validate(args.sabiqah.resolve(), args.directory.resolve()), indent=2))
