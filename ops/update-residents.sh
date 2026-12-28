#!/usr/bin/env bash
# Operator only. Keep each learner on its own existing named volume.
set -euo pipefail
cd "$(dirname "$0")/.."
export COMPOSE_PROFILES=resident
export KEV_MIXTURE="$1"
case "$KEV_MIXTURE" in
    active|shadow|off) ;;
    *) echo "Usage: bash ops/update-residents.sh active|shadow|off" >&2; exit 2 ;;
esac
stamp=$(date -u +%Y%m%d%H%M%S)
projects=(kev-zero kev-zero-farm)
for project in "${projects[@]}"; do
    docker compose -p "$project" stop --timeout 120 resident
done
for project in "${projects[@]}"; do
    archive="pre-$project-$stamp"
    python3 -B ops/lineage.py capture "$archive" --project "$project"
    echo "Saved $project in data/childhood/checkpoints/$archive"
done
for project in "${projects[@]}"; do
    docker compose -p "$project" build resident
done
for project in "${projects[@]}"; do
    docker compose -p "$project" up -d --no-build --force-recreate --no-deps resident
done
docker compose -p kev -f docker-compose.yml -f docker-compose.farm.yml \
    -f docker-compose.shared.yml -f docker-compose.zero.yml up -d --build --no-deps observer
