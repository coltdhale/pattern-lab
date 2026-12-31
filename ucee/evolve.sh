#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
run=${1:-pilot}
rounds=${2:-6}
shards=${3:-2}
size=${4:-48}
seed=${5:-731}
./run.sh evolve.py init "$run" --rounds "$rounds" --shards "$shards" --size "$size" --seed "$seed"
for ((g=0;g<rounds;g++)); do
    workers=()
    for ((s=0;s<shards;s++)); do
        ./run.sh evolve.py work "$run" --step "$g" --index "$s" &
        workers+=("$!")
    done
    failed=0
    for worker in "${workers[@]}"; do
        wait "$worker" || failed=1
    done
    if ((failed)); then exit 1; fi
    ./run.sh evolve.py merge "$run" --step "$g"
done
for action in audit validate test; do
    ./run.sh evolve.py "$action" "$run" --step "$((rounds-1))"
done
