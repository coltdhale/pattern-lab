#!/usr/bin/env bash
# One-time operator cutover. Never delete a source or reuse a destination.
set -euo pipefail
cd "$(dirname "$0")/.."
export COMPOSE_PROFILES=resident
export KEV_MIXTURE=active
case "${1:-}" in
    --stage|--activate) ;;
    *) echo 'Usage: bash ops/unify.sh --stage|--activate [--inherit-skills]' >&2; exit 2 ;;
esac
[[ $# -le 2 && ( -z "${2:-}" || "$2" == --inherit-skills ) ]] || exit 2
volumes=$(docker volume ls --format '{{.Name}}')
if grep -Fxq kev-unified_lifetime <<<"$volumes"; then
    echo 'Destination already exists. Leaving all residents alone.' >&2
    exit 1
fi
projects=(kev-agents kev-agents-farm)
for project in "${projects[@]}"; do
    [[ -n "$(docker compose -p "$project" ps --all --quiet resident)" ]] || exit 1
done
stamp=$(date -u +%Y%m%d%H%M%S)
docker compose -p kev-unified build resident
for project in "${projects[@]}"; do
    docker compose -p "$project" stop --timeout 150 resident
    container=$(docker compose -p "$project" ps --all --quiet resident)
    [[ $(docker inspect -f '{{.State.Status}}-{{.State.ExitCode}}' "$container") == exited-0 ]] || exit 1
    archive="$project-$stamp"
    python3 -B ops/lineage.py capture "$archive" --project "$project"
    python3 -B ops/lineage.py verify "$archive"
done
teachers=()
if [[ ${2:-} == --inherit-skills ]]; then
    teachers=(--teacher "kev-agents-farm-$stamp")
fi
python3 -B ops/lineage.py fork "kev-agents-$stamp" unified --farm-world "${teachers[@]}"
if [[ $1 == --activate ]]; then
    docker compose -p kev-unified up -d --no-build --no-deps resident
    docker compose -p kev -f docker-compose.yml -f docker-compose.unified.yml up -d --build --no-deps observer
fi
