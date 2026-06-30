#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

TASKS="demos/02-skills-evaluation/build/harbor_tasks"
ENV_FILE_ARGS=()

if [[ -f "$ROOT/.env" ]]; then
  ENV_FILE_ARGS=(--env-file "$ROOT/.env")
fi

uv run python setup_demo_repos.py

uv run python build_harbor_tasks.py \
  --manifest demos/02-skills-evaluation/manifest.json \
  --source-repo demos/02-skills-evaluation/source-repo \
  --out "$TASKS" \
  --overwrite

echo
echo "Skill-off command:"
echo "PYTHONPATH=$ROOT uv run harbor run ${ENV_FILE_ARGS[*]} -c demos/02-skills-evaluation/harbor-skill-off.yaml"
echo
echo "Skill-on command:"
echo "PYTHONPATH=$ROOT uv run harbor run ${ENV_FILE_ARGS[*]} -c demos/02-skills-evaluation/harbor-skill-on.yaml"

if [[ "${RUN_EVALS:-0}" == "1" ]]; then
  PYTHONPATH="$ROOT" uv run harbor run "${ENV_FILE_ARGS[@]}" -c demos/02-skills-evaluation/harbor-skill-off.yaml
  PYTHONPATH="$ROOT" uv run harbor run "${ENV_FILE_ARGS[@]}" -c demos/02-skills-evaluation/harbor-skill-on.yaml
fi
