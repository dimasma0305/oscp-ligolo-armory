#!/bin/sh
set -eu
if command -v gh >/dev/null 2>&1; then
    token=$(gh auth token)
elif command -v gh.exe >/dev/null 2>&1; then
    token=$(gh.exe auth token | tr -d '\r')
else
    echo 'GitHub CLI not found' >&2
    exit 1
fi
test -n "$token"
printf 'Bearer %s' "$token"
