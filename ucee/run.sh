#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results
# Results are small text records. Limit file size, scratch space and process lifetime.
image=${UCEE_IMAGE:-kev-pattern-lab}
image=$(docker image inspect --format '{{.Id}}' "$image")
exec timeout -k 5 420 docker run --init --rm --pull never --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges --memory 512m --memory-swap 512m \
  --cpus 1 --pids-limit 12 --ulimit cpu=360:365 --ulimit fsize=16777216:16777216 \
  --tmpfs /tmp:rw,noexec,nosuid,size=8m -u "$(id -u):$(id -g)" \
  -v "$PWD:/lab:ro" -v "$PWD/results:/lab/results:rw" -w /lab -e PYTHONHASHSEED=0 \
  -e UCEE_IMAGE="$image" --entrypoint python "$image" -B "$@"
