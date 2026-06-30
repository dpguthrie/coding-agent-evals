"""Run manifest positive/negative controls outside Harbor.

This validates the control discipline for each case:

- negative: base commit + hidden tests should fail
- positive: base commit + solution patch + hidden tests should pass

Use this before spending agent/model budget.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path
from typing import Any

from build_harbor_tasks import git_diff, hidden_patch, solution_diff
from cases import load_manifest, resolve_source_repo, selected_cases


def run(command: list[str], *, cwd: Path | None = None, input_bytes: bytes | None = None, expect_success: bool = True) -> bool:
    print("+ " + " ".join(command), flush=True)
    result = subprocess.run(command, cwd=cwd, input=input_bytes)
    success = result.returncode == 0
    if expect_success and not success:
        raise SystemExit(f"command failed with exit code {result.returncode}: {' '.join(command)}")
    if not expect_success and success:
        raise SystemExit(f"command unexpectedly passed: {' '.join(command)}")
    return success


def prepare_checkout(source_repo: Path | str, base_commit: str, checkout: Path, *, force: bool) -> None:
    if checkout.exists():
        if not force:
            raise SystemExit(f"checkout exists; pass --force to replace it: {checkout}")
        shutil.rmtree(checkout)
    checkout.parent.mkdir(parents=True, exist_ok=True)
    run(["git", "clone", "--quiet", str(source_repo), str(checkout)])
    run(["git", "checkout", "--quiet", base_commit], cwd=checkout)


def apply_patch(repo: Path, patch: bytes) -> None:
    run(["git", "apply", "--binary"], cwd=repo, input_bytes=patch)


def run_case_commands(case: dict[str, Any], checkout: Path, *, expect_success: bool) -> None:
    for command in case["test_commands"]:
        cwd = checkout / command["cwd"]
        run([str(part) for part in command["argv"]], cwd=cwd, expect_success=expect_success)


def run_controls(manifest_path: Path, source_repo: Path, case: dict[str, Any], work_root: Path, *, force: bool) -> None:
    hidden_name, hidden = hidden_patch(manifest_path.parent, source_repo, case)
    del hidden_name

    negative = work_root / f"{case['id']}-negative"
    print(f"\n== negative control: {case['id']} ==")
    prepare_checkout(source_repo, case["base_commit"], negative, force=force)
    apply_patch(negative, hidden)
    run_case_commands(case, negative, expect_success=False)

    positive = work_root / f"{case['id']}-positive"
    print(f"\n== positive control: {case['id']} ==")
    prepare_checkout(source_repo, case["base_commit"], positive, force=force)
    apply_patch(positive, solution_diff(source_repo, case))
    apply_patch(positive, hidden)
    run_case_commands(case, positive, expect_success=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--source-repo")
    parser.add_argument("--cases", default="all")
    parser.add_argument("--work-root", type=Path, default=Path("/private/tmp/coding-agent-eval-controls"))
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    manifest_path = args.manifest.expanduser().resolve()
    manifest = load_manifest(manifest_path)
    source_repo = resolve_source_repo(manifest, args.source_repo)
    if not isinstance(source_repo, Path):
        raise SystemExit("control_check.py requires a local --source-repo")

    for case in selected_cases(manifest, args.cases):
        run_controls(manifest_path, source_repo, case, args.work_root.expanduser().resolve(), force=args.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
