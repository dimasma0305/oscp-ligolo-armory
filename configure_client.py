#!/usr/bin/env python3
"""Configure the signed private Ligolo Armory in an existing Sliver client."""

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


REPO = "dimasma0305/oscp-ligolo-armory"
PUBLIC_KEY = "RWT2KOLEdDvTpXUQ4R3mAFL3G0tReNsKaSe+9hHenutxqtl+0aGZNbrc"
NAME = "oscp-ligolo"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=REPO, help="GitHub OWNER/REPO")
    parser.add_argument("--pubkey", default=PUBLIC_KEY, help="trusted Minisign public key")
    parser.add_argument("--config", type=Path, default=Path.home() / ".sliver-client/armories.json")
    args = parser.parse_args()

    config = args.config.expanduser().resolve()
    if not config.is_file():
        parser.error(f"Sliver Armory config missing: {config}; run 'armory save' in Sliver once")
    entries = json.loads(config.read_text(encoding="utf-8"))
    if not isinstance(entries, list):
        parser.error("Sliver Armory config must be a JSON array")

    helper = Path.home() / ".local/bin/oscp-armory-auth"
    helper.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(__file__).with_name("auth_github.sh"), helper)
    helper.chmod(0o700)
    result = subprocess.run([str(helper)], capture_output=True, check=False)
    if result.returncode or not result.stdout.startswith(b"Bearer ") or b"\n" in result.stdout:
        parser.error("GitHub CLI authentication failed; run 'gh auth login' first")

    entry = {
        "public_key": args.pubkey,
        "repo_url": f"https://api.github.com/repos/{args.repo}/releases",
        "authorization": "",
        "authorization_cmd": str(helper),
        "name": NAME,
        "enabled": True,
    }
    entries = [item for item in entries if item.get("name") != NAME]
    entries.insert(0, entry)
    fd, temp_name = tempfile.mkstemp(prefix="armories-", suffix=".json", dir=config.parent)
    try:
        os.chmod(temp_name, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            json.dump(entries, output, indent=2)
            output.write("\n")
        os.replace(temp_name, config)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
    print(f"Configured {NAME} in {config}; restart Sliver client, then run:")
    print(f"armory install ligolo-start --armory {NAME} --force")


if __name__ == "__main__":
    main()
