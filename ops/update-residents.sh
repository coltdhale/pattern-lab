#!/usr/bin/env bash
# Operator only. Keep each learner on its own existing named volume.
set -euo pipefail
cd "$(dirname "$0")/.."
export COMPOSE_PROFILES=resident
export KEV_MIXTURE="${1:-}"
case "$KEV_MIXTURE" in
    active|shadow|off) ;;
    *) echo "Usage: bash ops/update-residents.sh active|shadow|off" >&2; exit 2 ;;
esac
stamp=$(date -u +%Y%m%d%H%M%S)
pair="${KEV_PAIR:-}"
if [[ -z "$pair" ]]; then
    if docker volume inspect kev-unified_lifetime >/dev/null 2>&1; then
        pair=unified
    elif docker volume inspect kev-agents_lifetime >/dev/null 2>&1; then
        pair=agents
    else
        pair=zero
    fi
fi
case "$pair" in
    unified) projects=(kev-unified) ;;
    agents|zero) projects=("kev-$pair" "kev-$pair-farm") ;;
    *) echo "Unknown KEV_PAIR" >&2; exit 2 ;;
esac
for project in "${projects[@]}"; do
    if [[ -z "$(docker compose -p "$project" ps --all --quiet resident)" ]]; then
        echo "Missing resident for $project. No containers stopped." >&2
        exit 1
    fi
done
for project in "${projects[@]}"; do
    docker compose -p "$project" stop --timeout 150 resident
done
for project in "${projects[@]}"; do
    archive="pre-$project-$stamp"
    python3 -B ops/lineage.py capture "$archive" --project "$project"
    echo "Saved $project in ${KEV_VAULT:-data/childhood/checkpoints}/$archive"
done
for project in "${projects[@]}"; do
    docker compose -p "$project" build resident
done
for project in "${projects[@]}"; do
    docker compose -p "$project" up -d --no-build --force-recreate --no-deps resident
done
if [[ $pair == unified ]]; then
    docker compose -p kev -f docker-compose.yml -f docker-compose.unified.yml up -d --build --no-deps observer
else
docker compose -p kev -f docker-compose.yml -f docker-compose.farm.yml \
    -f docker-compose.shared.yml -f "docker-compose.$pair.yml" up -d --build --no-deps observer
fi
