#!/usr/bin/env bash
# Use a clean instance of the resident code. No existing database or service mounts.
set -euo pipefail
cd "$(dirname "$0")/.."
image=$(docker image inspect --format '{{.Id}}' "${KEV_HYBRID_IMAGE:-kev-generation2-resident}")
mounts=()
for file in *.py nextlab/*.py hybrid/*.py hybrid/champion.json scenarios/catalog.csv scenarios/fixtures.tsv; do
    case "$file" in nextlab/qualification.py|nextlab/reserved.py) continue ;; esac
    mounts+=(-v "$PWD/$file:/lab/$file:ro")
done
case "${1:-}" in
    check) program=(-m unittest -v hybrid.spec) ;;
    report) mounts+=(-v "$PWD/results/hybrid:/lab/results/hybrid:ro"); program=(-m hybrid.report) ;;
    worlds|programs|panel) program=(-m "hybrid.$1" "${@:2}") ;;
    *) echo 'Use check, worlds, programs, panel or report' >&2; exit 2 ;;
esac
exec timeout -k 5 420 docker run --init --rm --pull never --network none --read-only \
    --memory 640m --memory-swap 640m --cpus 1 --pids-limit 12 --cap-drop ALL \
    --security-opt no-new-privileges --ulimit cpu=360:365 --ulimit fsize=16777216:16777216 \
    --tmpfs /tmp:rw,noexec,nosuid,size=8m -w /lab -e PYTHONHASHSEED=0 -e PYTHONPATH=/app \
    -e KEV_IMAGE_ID="$image" "${mounts[@]}" --entrypoint python "$image" -Bu "${program[@]}"
