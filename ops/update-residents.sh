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
    if [[ -n "$(docker compose -p kev-generation2 ps --all --quiet resident)" ]]; then
        pair=generation2
    elif docker volume inspect kev-unified_lifetime >/dev/null 2>&1; then
        pair=unified
    elif docker volume inspect kev-agents_lifetime >/dev/null 2>&1; then
        pair=agents
    else
        pair=zero
    fi
fi
files=(-f docker-compose.yml)
export KEV_BUILD="${KEV_BUILD:-$(git rev-parse HEAD)}"
case "$pair" in
    generation2)
        projects=(kev-generation2)
        files+=(-f docker-compose.generation2.yml)
        # Keep an existing body attached across future rebuilds, including
        # installations that use a custom host path for the private socket.
        current=$(docker compose -p kev-generation2 ps --all --quiet resident)
        if [[ -n "$current" ]]; then
            bridge=$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/bridge"}}{{.Source}}{{end}}{{end}}' "$current")
            if [[ -n "$bridge" ]]; then
                export KEV_VILLAGE_RUN="$bridge"
                files+=(-f docker-compose.village.yml)
            fi
        fi
        ;;
    unified) projects=(kev-unified) ;;
    agents|zero) projects=("kev-$pair" "kev-$pair-farm") ;;
    *) echo "Unknown KEV_PAIR" >&2; exit 2 ;;
esac
for project in "${projects[@]}"; do
    if [[ -z "$(docker compose "${files[@]}" -p "$project" ps --all --quiet resident)" ]]; then
        echo "Missing resident for $project. No containers stopped." >&2
        exit 1
    fi
done
for project in "${projects[@]}"; do
    docker compose "${files[@]}" -p "$project" stop --timeout 150 resident
done
for project in "${projects[@]}"; do
    archive="pre-$project-$stamp"
    python3 -B ops/lineage.py capture "$archive" --project "$project"
    echo "Saved $project in ${KEV_VAULT:-data/childhood/checkpoints}/$archive"
done
for project in "${projects[@]}"; do
    docker compose "${files[@]}" -p "$project" build resident
done
for project in "${projects[@]}"; do
    docker compose "${files[@]}" -p "$project" up -d --no-build --force-recreate --no-deps resident
done
if [[ $pair == unified || $pair == generation2 ]]; then
    export KEV_LIVE_PROJECT="${projects[0]}"
    docker compose -p kev -f docker-compose.yml -f docker-compose.unified.yml up -d --build --no-deps observer
else
docker compose -p kev -f docker-compose.yml -f docker-compose.farm.yml \
    -f docker-compose.shared.yml -f "docker-compose.$pair.yml" up -d --build --no-deps observer
fi
