"""Generate Harbor tasks from a coding-agent eval manifest."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import textwrap
from pathlib import Path
from typing import Any

from cases import (
    case_slug,
    hidden_test_paths,
    load_manifest,
    prompt_text,
    resolve_source_repo,
    selected_cases,
    task_case_payload,
)


ROOT = Path(__file__).resolve().parent
REPO_DIR_IN_CONTAINER = "/workspace/repo"


def run(command: list[str], cwd: Path | None = None, capture: bool = True) -> str:
    completed = subprocess.run(
        command,
        cwd=cwd,
        text=True,
        capture_output=capture,
        check=True,
    )
    return completed.stdout.strip() if capture else ""


def git_diff(source_repo: Path, case: dict[str, Any], paths: list[str]) -> bytes:
    completed = subprocess.run(
        [
            "git",
            "-C",
            str(source_repo),
            "diff",
            "--binary",
            f"{case['base_commit']}..{case['fix_commit']}",
            "--",
            *paths,
        ],
        check=True,
        capture_output=True,
    )
    if not completed.stdout:
        raise SystemExit(f"empty diff for {case['id']} paths: {paths}")
    return completed.stdout


def solution_diff(source_repo: Path, case: dict[str, Any]) -> bytes:
    pathspecs = ["."]
    pathspecs.extend(f":(exclude){path}" for path in hidden_test_paths(case))
    return git_diff(source_repo, case, pathspecs)


def hidden_patch(manifest_root: Path, source_repo: Path, case: dict[str, Any]) -> tuple[str, bytes]:
    spec = case["test_patch"]
    patch_name = f"{case['id']}_hidden.patch"
    if spec["type"] == "git_diff_paths":
        return patch_name, git_diff(source_repo, case, list(spec["paths"]))
    if spec["type"] == "patch_file":
        return patch_name, (manifest_root / spec["path"]).read_bytes()
    raise SystemExit(f"unsupported test_patch type for {case['id']}: {spec['type']}")


def copy_repo_at_ref(source_repo: Path | str, ref: str, destination: Path) -> None:
    if destination.exists():
        shutil.rmtree(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)

    worktree = destination.parent / "_worktree"
    if worktree.exists():
        shutil.rmtree(worktree)
    run(["git", "clone", "--quiet", str(source_repo), str(worktree)])
    run(["git", "checkout", "--quiet", ref], cwd=worktree)
    shutil.copytree(
        worktree,
        destination,
        ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", ".venv"),
    )
    shutil.rmtree(worktree)


def shell_commands(commands: list[str]) -> str:
    if not commands:
        return ""
    return "\n".join(f"RUN {command}" for command in commands) + "\n"


def dockerfile(manifest: dict[str, Any]) -> str:
    environment = manifest.get("environment") or {}
    base_image = environment.get("base_image", "python:3.12-slim")
    setup_commands = environment.get("setup_commands", [])
    return (
        f"FROM {base_image}\n\n"
        "RUN apt-get update \\\n"
        "    && apt-get install -y --no-install-recommends git \\\n"
        "    && rm -rf /var/lib/apt/lists/*\n\n"
        f"{shell_commands(setup_commands)}"
        f"WORKDIR {REPO_DIR_IN_CONTAINER}\n"
        f"COPY repo/ {REPO_DIR_IN_CONTAINER}/\n"
        "RUN git init -b main \\\n"
        '    && git config user.email "agent@example.invalid" \\\n'
        '    && git config user.name "Agent" \\\n'
        "    && git add . \\\n"
        '    && git commit -m "benchmark base"\n'
    )


def test_script(patch_name: str) -> str:
    return textwrap.dedent(
        f"""\
        #!/bin/bash
        set -uo pipefail

        mkdir -p /logs/verifier
        cd {REPO_DIR_IN_CONTAINER}
        git config --global --add safe.directory {REPO_DIR_IN_CONTAINER} || true

        patch_file="/tests/{patch_name}"
        if git apply --binary --check "$patch_file" >/tmp/hidden-patch-check.log 2>&1; then
          if ! git apply --binary "$patch_file" >/tmp/hidden-patch-apply.log 2>&1; then
            echo "hidden_patch_apply_failed" > /logs/verifier/failure_kind.txt
            cat > /logs/verifier/reward.json <<'JSON'
        {{"aggregate": 0, "tests_pass": 0, "hidden_patch_applied": 0}}
        JSON
            exit 0
          fi
        elif git apply --binary --reverse --check "$patch_file" >/tmp/hidden-patch-reverse-check.log 2>&1; then
          echo "hidden patch already present; continuing"
        elif git apply --binary --3way --check "$patch_file" >/tmp/hidden-patch-3way-check.log 2>&1; then
          if ! git apply --binary --3way "$patch_file" >/tmp/hidden-patch-3way-apply.log 2>&1; then
            echo "hidden_patch_apply_failed" > /logs/verifier/failure_kind.txt
            cat > /logs/verifier/reward.json <<'JSON'
        {{"aggregate": 0, "tests_pass": 0, "hidden_patch_applied": 0}}
        JSON
            exit 0
          fi
        else
          echo "hidden_patch_apply_failed" > /logs/verifier/failure_kind.txt
          cat /tmp/hidden-patch-check.log
          cat > /logs/verifier/reward.json <<'JSON'
        {{"aggregate": 0, "tests_pass": 0, "hidden_patch_applied": 0}}
        JSON
          exit 0
        fi

        export CODING_EVAL_CASE_JSON=/tests/case.json
        export CODING_EVAL_REPO_DIR={REPO_DIR_IN_CONTAINER}
        export HARBOR_REWARD_DIR=/logs/verifier
        export HIDDEN_PATCH_APPLIED=1
        python3 /tests/scorers.py
        exit 0
        """
    )


def task_toml(manifest: dict[str, Any], case: dict[str, Any], manifest_path: Path) -> str:
    slug = case_slug(case["id"])
    keywords = [
        "coding-agent",
        case.get("persona", "developer"),
        case.get("workflow", "coding"),
        case.get("kind", "bug_fix"),
    ]
    keywords.extend(case.get("tags", []))
    description = case["title"].replace('"', '\\"')
    return textwrap.dedent(
        f"""\
        schema_version = "1.3"

        [task]
        name = "coding-agent/{slug}"
        description = "{description}"
        authors = []
        keywords = {json.dumps(keywords)}

        [metadata]
        case_id = "{case['id']}"
        kind = "{case.get('kind', '')}"
        persona = "{case.get('persona', '')}"
        workflow = "{case.get('workflow', '')}"
        base_commit = "{case['base_commit']}"
        fix_commit = "{case.get('fix_commit', '')}"
        source_manifest = "{manifest_path}"
        upstream_repo = "{manifest['repository']['url']}"

        [agent]
        timeout_sec = 1800.0

        [verifier]
        timeout_sec = 1800.0

        [environment]
        network_mode = "public"
        build_timeout_sec = 1200.0
        os = "linux"
        cpus = 2
        memory_mb = 4096
        storage_mb = 16384
        mcp_servers = []
        """
    )


def write_task(
    *,
    manifest: dict[str, Any],
    manifest_path: Path,
    source_repo: Path | str,
    case: dict[str, Any],
    output_dir: Path,
    overwrite: bool,
) -> Path:
    if not isinstance(source_repo, Path):
        raise SystemExit(
            "This generator needs a local source repo so it can derive hidden tests "
            "and oracle patches from git history. Pass --source-repo."
        )

    slug = case_slug(case["id"])
    task_dir = output_dir / slug
    if task_dir.exists() and overwrite:
        shutil.rmtree(task_dir)
    task_dir.mkdir(parents=True, exist_ok=True)

    env_dir = task_dir / "environment"
    tests_dir = task_dir / "tests"
    solution_dir = task_dir / "solution"
    env_dir.mkdir(parents=True, exist_ok=True)
    tests_dir.mkdir(parents=True, exist_ok=True)
    solution_dir.mkdir(parents=True, exist_ok=True)

    copy_repo_at_ref(source_repo, case["base_commit"], env_dir / "repo")
    patch_name, patch = hidden_patch(manifest_path.parent, source_repo, case)

    (task_dir / "instruction.md").write_text(
        textwrap.dedent(
            f"""\
            # {case['title']}

            You are working in `{REPO_DIR_IN_CONTAINER}`.

            {prompt_text(manifest_path.parent, case)}
            Constraints:
            - Keep the change focused on the requested behavior.
            - Do not edit verifier files, hidden tests, fixtures, or golden data unless the prompt explicitly asks you to.
            - Before finishing, run the relevant local tests if the repo provides them.
            """
        )
    )
    (task_dir / "task.toml").write_text(task_toml(manifest, case, manifest_path))
    (env_dir / "Dockerfile").write_text(dockerfile(manifest))
    (tests_dir / "case.json").write_text(json.dumps(task_case_payload(case), indent=2) + "\n")
    (tests_dir / "scorers.py").write_text((ROOT / "scorers.py").read_text())
    (tests_dir / patch_name).write_bytes(patch)
    (tests_dir / "test.sh").write_text(test_script(patch_name))
    (solution_dir / "solution.patch").write_bytes(solution_diff(source_repo, case))
    (solution_dir / "solve.sh").write_text(
        textwrap.dedent(
            """\
            #!/bin/bash
            set -euo pipefail
            cd /workspace/repo
            git apply --binary /solution/solution.patch
            """
        )
    )
    for path in [tests_dir / "test.sh", solution_dir / "solve.sh"]:
        path.chmod(path.stat().st_mode | 0o111)
    return task_dir


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--source-repo")
    parser.add_argument("--cases", default="all")
    parser.add_argument("--out", type=Path, default=Path("build/harbor_tasks"))
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    manifest_path = args.manifest.expanduser().resolve()
    if not manifest_path.exists():
        raise SystemExit(f"manifest not found: {manifest_path}")

    manifest = load_manifest(manifest_path)
    source_repo = resolve_source_repo(manifest, args.source_repo)
    output_dir = args.out.expanduser().resolve()

    generated = [
        write_task(
            manifest=manifest,
            manifest_path=manifest_path,
            source_repo=source_repo,
            case=case,
            output_dir=output_dir,
            overwrite=args.overwrite,
        )
        for case in selected_cases(manifest, args.cases)
    ]
    print(f"Wrote {len(generated)} Harbor task(s) under {output_dir}")
    for task_dir in generated:
        print(f"- {task_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
