#!/usr/bin/env bash
# Manual, isolated jobs. The two modes never share a writable directory.
set -euo pipefail
cd "$(dirname "$0")/.."
image=$(docker image inspect --format '{{.Id}}' "${UCEE_IMAGE:-kev-pattern-lab}")
mounts=()
for file in *.py scenarios/fixtures.tsv scenarios/catalog.csv nextlab/*.py; do
    case "$file" in
        nextlab/qualification.py|nextlab/reserved.py)
            if [[ ${1:-} != qualify ]]; then continue; fi ;;
    esac
    mounts+=(-v "$PWD/$file:/lab/$file:ro")
done
if [[ ${1:-} == qualify ]]; then
    if [[ $# != 2 || ! -f "$2" ]]; then
        echo 'Supply one frozen equation export' >&2
        exit 2
    fi
    submission=$(realpath -- "$2")
    mkdir -p results/next-assessment
    mounts+=(-v "$submission:/submission.json:ro" -v "$PWD/results/next-assessment:/assessment:rw")
    set -- qualify
else
    mkdir -p results/nextlab results/next-input
    mounts+=(-v "$PWD/results/nextlab:/lab/results/nextlab:rw" -v "$PWD/results/next-input:/input:ro")
fi
program=(-m nextlab)
if [[ ${1:-} == checks ]]; then
    program=(-m unittest -v nextlab.spec)
    shift
fi
exec timeout -k 5 420 docker run --init --rm --pull never --network none --read-only \
    --cap-drop ALL --security-opt no-new-privileges --cpus 1 --memory 512m --memory-swap 512m \
    --pids-limit 12 --ulimit cpu=360:365 --ulimit fsize=16777216:16777216 \
    --tmpfs /tmp:rw,noexec,nosuid,size=8m -u "$(id -u):$(id -g)" \
    "${mounts[@]}" -w /lab -e PYTHONHASHSEED=0 --entrypoint python "$image" \
    -B "${program[@]}" "$@"
