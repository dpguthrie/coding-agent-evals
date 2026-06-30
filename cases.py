"""Manifest helpers for coding-agent evals.

Cases live in a versioned manifest, prompts are symptom-level, hidden verifier
material is applied only after the agent finishes, and positive/negative
controls can be derived from the same manifest.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent

USE_CASES: list[dict[str, str]] = [
    {
        "name": "repo_model_routing",
        "question": "Which model should an engineer use for this repo and workflow?",
        "design": "Run the same Harbor task set across approved Claude Code model variants.",
    },
    {
        "name": "skill_delta",
        "question": "Does a skill improve quality enough to justify its cost or maintenance?",
        "design": "Run paired experiments with the same task, agent, and model, changing only --skill.",
    },
    {
        "name": "production_replay",
        "question": "Can historical developer prompts become offline coding-agent eval rows?",
        "design": "Capture repo, base commit, prompt, and verifier commands from the production trace.",
    },
]


def case_slug(case_id: str) -> str:
    return case_id.replace("_", "-").lower()


def load_manifest(path: Path) -> dict[str, Any]:
    return json.loads(path.expanduser().read_text())


def selected_cases(manifest: dict[str, Any], raw_cases: str) -> list[dict[str, Any]]:
    if raw_cases == "all":
        return list(manifest["cases"])
    wanted = {item.strip() for item in raw_cases.split(",") if item.strip()}
    cases = [
        case
        for case in manifest["cases"]
        if case["id"] in wanted or case_slug(case["id"]) in wanted
    ]
    found = {case["id"] for case in cases} | {case_slug(case["id"]) for case in cases}
    missing = wanted - found
    if missing:
        raise SystemExit(f"unknown case ids: {', '.join(sorted(missing))}")
    return cases


def resolve_source_repo(manifest: dict[str, Any], source_repo: str | None = None) -> Path | str:
    repo = manifest["repository"]
    raw = source_repo or repo.get("local_hint") or repo["url"]
    if "://" in raw or raw.startswith("git@"):
        return raw
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = (ROOT / path).resolve()
    return path


def hidden_test_paths(case: dict[str, Any]) -> list[str]:
    spec = case["test_patch"]
    if spec["type"] == "git_diff_paths":
        return list(spec["paths"])
    return []


def prompt_text(manifest_root: Path, case: dict[str, Any]) -> str:
    if case.get("prompt"):
        return str(case["prompt"]).strip() + "\n"
    if case.get("prompt_file"):
        return (manifest_root / case["prompt_file"]).read_text().strip() + "\n"
    raise SystemExit(f"case {case['id']} must define prompt or prompt_file")


def command_to_shell(command: dict[str, Any]) -> str:
    return " ".join(str(part) for part in command["argv"])


def task_case_payload(case: dict[str, Any]) -> dict[str, Any]:
    commands = case.get("test_commands") or []
    return {
        "case_id": case["id"],
        "title": case["title"],
        "kind": case.get("kind"),
        "persona": case.get("persona"),
        "workflow": case.get("workflow"),
        "base_commit": case["base_commit"],
        "fix_commit": case.get("fix_commit"),
        "test_commands": commands,
        "verify_commands": [command_to_shell(command) for command in commands],
        "expected_changed_paths": case.get("expected_changed_paths", []),
        "forbidden_changed_paths": case.get("forbidden_changed_paths", []),
        "tags": case.get("tags", []),
    }
