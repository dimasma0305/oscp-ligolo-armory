#!/usr/bin/env python3
"""Build and sign a private Sliver Armory package and index for Ligolo."""

import argparse
import base64
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import tarfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT.parents[2]


def run(*args, cwd=None):
    subprocess.run(args, cwd=cwd, check=True, stdout=subprocess.DEVNULL)


def add_file(archive, name, data):
    entry = tarfile.TarInfo(name)
    entry.size = len(data)
    entry.mode = 0o644
    entry.mtime = 0
    archive.addfile(entry, io.BytesIO(data))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=18376)
    parser.add_argument("--github-repo", help="private GitHub OWNER/REPO for release-based installs")
    parser.add_argument("--agent", type=Path, default=WORKSPACE / "tools/ligolo-ng-0.9.2/agent.exe",
                        help="path to the Windows x64 Ligolo agent.exe")
    parser.add_argument("--key-dir", type=Path, default=Path.home() / ".config/oscp-ligolo-armory")
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("port must be between 1024 and 65535")
    if args.github_repo and not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", args.github_repo):
        parser.error("--github-repo must be OWNER/REPO")
    base = f"http://127.0.0.1:{args.port}"
    package_url = (f"https://api.github.com/repos/{args.github_repo}/releases"
                   if args.github_repo else f"{base}/package.json")
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    agent = args.agent.expanduser().resolve()
    if not agent.is_file():
        parser.error(f"Ligolo agent missing: {agent}")

    staged_agent = dist / "agent.exe"
    resource = dist / "agent.res.o"
    dll = dist / "ligolo.dll"
    shutil.copyfile(agent, staged_agent)
    try:
        run("x86_64-w64-mingw32-windres", str(ROOT / "src/agent.rc"), "-O", "coff", "-o", str(resource), cwd=dist)
        run("x86_64-w64-mingw32-gcc", "-std=c11", "-O2", "-shared", "-s", "-o", str(dll),
            str(ROOT / "src/ligolo.c"), str(resource), cwd=dist)
    finally:
        staged_agent.unlink(missing_ok=True)
        resource.unlink(missing_ok=True)

    dll_bytes = dll.read_bytes()
    if dll_bytes[:2] != b"MZ":
        raise RuntimeError("compiler did not produce a Windows DLL")
    manifest = json.loads((ROOT / "extension.json").read_text(encoding="utf-8"))
    for command in manifest["commands"]:
        command["files"][0]["sha256"] = hashlib.sha256(dll_bytes).hexdigest()
    manifest_bytes = (json.dumps(manifest, indent=2) + "\n").encode()
    (dist / "extension.json").write_bytes(manifest_bytes)

    archive_path = dist / "ligolo-start.tar.gz"
    with archive_path.open("wb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as archive:
                add_file(archive, "extension.json", manifest_bytes)
                add_file(archive, "ligolo.dll", dll_bytes)

    key_dir = args.key_dir.expanduser().resolve()
    key_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    secret_key = key_dir / "minisign.key"
    public_key = key_dir / "minisign.pub"
    if not secret_key.exists():
        run("minisign", "-G", "-W", "-p", str(public_key), "-s", str(secret_key))
    if not public_key.exists():
        raise RuntimeError("Minisign public key missing")
    public = public_key.read_text().splitlines()[-1].strip()
    (dist / "minisign.pub").write_text(public_key.read_text())

    archive_sig = dist / "ligolo-start.minisig"
    run("minisign", "-S", "-W", "-s", str(secret_key), "-m", str(archive_path),
        "-x", str(archive_sig), "-t", base64.b64encode(manifest_bytes).decode(), "-q")
    run("minisign", "-V", "-m", str(archive_path), "-x", str(archive_sig), "-P", public, "-q")

    index = {
        "aliases": [],
        "extensions": [{
            "name": "Ligolo-ng",
            "command_name": "ligolo-start",
            "repo_url": package_url,
            "public_key": public,
        }],
        "bundles": [],
    }
    index_bytes = (json.dumps(index, indent=2) + "\n").encode()
    index_path = dist / "armory.json"
    index_path.write_bytes(index_bytes)
    index_sig = dist / "armory.minisig"
    run("minisign", "-S", "-W", "-s", str(secret_key), "-m", str(index_path),
        "-x", str(index_sig), "-t", "Ligolo private Armory index", "-q")
    run("minisign", "-V", "-m", str(index_path), "-x", str(index_sig), "-P", public, "-q")

    (dist / "index.json").write_text(json.dumps({
        "armory_index": base64.b64encode(index_bytes).decode(),
        "minisig": base64.b64encode(index_sig.read_bytes()).decode(),
    }) + "\n")
    (dist / "package.json").write_text(json.dumps({
        "tar_gz_url": f"{base}/ligolo-start.tar.gz",
        "minisig": base64.b64encode(archive_sig.read_bytes()).decode(),
    }) + "\n")
    print(f"Armory built at {dist}")
    print(f"Public key: {public}")
    print(f"Index URL: {package_url if args.github_repo else base + '/index.json'}")


if __name__ == "__main__":
    main()
