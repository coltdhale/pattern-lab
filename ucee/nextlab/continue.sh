#!/usr/bin/env bash
# Optional manual loop. Each iteration uses a fresh, time-limited container.
set -euo pipefail
cd "$(dirname "$0")"
if [[ $# != 1 || ! "$1" =~ ^[a-zA-Z0-9_-]{1,48}$ ]]; then
    echo 'Pass the name of a staged experiment' >&2
    exit 2
fi
while true; do
    ./offline.sh search "$1" --rounds 1
    sleep 12
done
