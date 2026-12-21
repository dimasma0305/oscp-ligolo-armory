# Ligolo Armory

This public, signed Sliver Armory release contains a Windows x64 Ligolo agent. Sliver verifies the Minisign signatures before installing it. The private signing key stays outside this repository.

## Install in Sliver

```text
armory add oscp-ligolo --url https://api.github.com/repos/dimasma0305/oscp-ligolo-armory/releases --pubkey RWT2KOLEdDvTpXUQ4R3mAFL3G0tReNsKaSe+9hHenutxqtl+0aGZNbrc
armory install ligolo-start --armory oscp-ligolo
```

The package provides `ligolo-start`, `ligolo-status`, and `ligolo-stop`. Select a Windows x64 session, then start the agent with your current Kali VPN address:

```text
use <SESSION_ID>
ligolo-start <KALI_VPN_IP>:11601
ligolo-status
ligolo-stop
```

Run the Ligolo proxy and manage tunnels separately on Kali. Installing this Armory needs no local HTTP server, authentication helper, or local `agent.exe`.

## Build a new signed release

On Kali, with MinGW and Minisign installed:

```sh
python3 build_armory.py --github-repo dimasma0305/oscp-ligolo-armory --agent /path/to/windows/agent.exe
```

The build embeds the supplied agent in `ligolo.dll`. Upload `dist/armory.json`, `dist/armory.minisig`, `dist/ligolo-start.tar.gz`, and `dist/ligolo-start.minisig` as release assets. The signing key is kept at `~/.config/oscp-ligolo-armory/minisign.key` and is never included in the release. The release URL and public key are the two fixed identifiers used to find and verify this Armory; lab IPs and credentials are supplied at runtime.
