"""Deterministic verifier helpers for Harbor coding-agent tasks.

These functions run inside the Harbor verifier phase. Braintrust sees their
outputs because the Harbor Braintrust plugin logs each reward field in
``/logs/verifier/reward.json`` as a Braintrust score when the value is in 0..1.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class CommandResult:
    command: str
    returncode: int
    stdout: str
    stderr: str

    @property
    def passed(self) -> bool:
        return self.returncode == 0

    def to_jsonable(self) -> dict[str, Any]:
        return {
            "command": self.command,
            "returncode": self.returncode,
            "stdout_tail": self.stdout[-4000:],
            "stderr_tail": self.stderr[-4000:],
        }


def command_display(command: str | dict[str, Any]) -> str:
    if isinstance(command, str):
        return command
    return " ".join(shlex.quote(str(part)) for part in command["argv"])


def run_commands(commands: list[str | dict[str, Any]], cwd: Path, timeout_sec: int = 300) -> list[CommandResult]:
    results: list[CommandResult] = []
    for command in commands:
        command_cwd = cwd
        if isinstance(command, dict):
            command_cwd = cwd / str(command.get("cwd", "."))
            argv = [str(part) for part in command["argv"]]
            completed = subprocess.run(
                argv,
                cwd=command_cwd,
                text=True,
                capture_output=True,
                timeout=timeout_sec,
                check=False,
            )
            results.append(
                CommandResult(
                    command=command_display(command),
                    returncode=completed.returncode,
                    stdout=completed.stdout,
                    stderr=completed.stderr,
                )
            )
            continue

        completed = subprocess.run(
            command,
            cwd=command_cwd,
            shell=True,
            text=True,
            capture_output=True,
            timeout=timeout_sec,
            check=False,
        )
        results.append(
            CommandResult(
                command=command,
                returncode=completed.returncode,
                stdout=completed.stdout,
                stderr=completed.stderr,
            )
        )
    return results


def changed_paths(cwd: Path) -> list[str]:
    completed = subprocess.run(
        ["git", "diff", "--name-only"],
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
    )
    if completed.returncode != 0:
        return []
    return [line.strip() for line in completed.stdout.splitlines() if line.strip()]


def any_path_matches(paths: list[str], prefixes: list[str]) -> bool:
    if not prefixes:
        return True
    normalized = [
        prefix.rstrip("/") + "/" if prefix.endswith("/") else prefix
        for prefix in prefixes
    ]
    for path in paths:
        for prefix in normalized:
            if path == prefix.rstrip("/") or path.startswith(prefix):
                return True
    return False


def no_path_matches(paths: list[str], prefixes: list[str]) -> bool:
    if not prefixes:
        return True
    return not any_path_matches(paths, prefixes)


def evaluate_case(case: dict[str, Any], repo_dir: Path) -> dict[str, Any]:
    commands = case.get("test_commands") or case["verify_commands"]
    command_results = run_commands(commands, repo_dir)
    paths = changed_paths(repo_dir)

    tests_pass = 1.0 if all(result.passed for result in command_results) else 0.0
    hidden_patch_applied = 1.0 if os.environ.get("HIDDEN_PATCH_APPLIED") == "1" else 0.0
    changed_code = 1.0 if paths else 0.0
    touched_expected = (
        1.0 if any_path_matches(paths, case.get("expected_changed_paths", [])) else 0.0
    )
    avoided_forbidden = (
        1.0 if no_path_matches(paths, case.get("forbidden_changed_paths", [])) else 0.0
    )

    aggregate = (
        0.75 * tests_pass
        + 0.15 * changed_code
        + 0.05 * touched_expected
        + 0.05 * avoided_forbidden
    )

    return {
        "aggregate": round(aggregate, 4),
        "resolved": tests_pass,
        "tests_pass": tests_pass,
        "hidden_patch_applied": hidden_patch_applied,
        "changed_code": changed_code,
        "touched_expected_paths": touched_expected,
        "avoided_forbidden_paths": avoided_forbidden,
        "changed_path_count": float(len(paths)),
        "details": {
            "changed_paths": paths,
            "commands": [result.to_jsonable() for result in command_results],
        },
    }


def write_harbor_rewards(scores: dict[str, Any], reward_dir: Path) -> None:
    reward_dir.mkdir(parents=True, exist_ok=True)
    numeric_scores = {
        key: value
        for key, value in scores.items()
        if isinstance(value, (int, float)) and not isinstance(value, bool)
    }
    (reward_dir / "reward.json").write_text(json.dumps(numeric_scores, indent=2) + "\n")
    (reward_dir / "scores.json").write_text(json.dumps(scores, indent=2) + "\n")


def main() -> int:
    case_path = Path(
        os.environ.get(
            "CODING_EVAL_CASE_JSON",
            os.environ.get("AFFIRM_CASE_JSON", "/tests/case.json"),
        )
    )
    repo_dir = Path(
        os.environ.get(
            "CODING_EVAL_REPO_DIR",
            os.environ.get("AFFIRM_REPO_DIR", "/workspace/repo"),
        )
    )
    reward_dir = Path(os.environ.get("HARBOR_REWARD_DIR", "/logs/verifier"))
    case = json.loads(case_path.read_text())
    scores = evaluate_case(case, repo_dir)
    write_harbor_rewards(scores, reward_dir)
    return 0 if scores["tests_pass"] == 1.0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
