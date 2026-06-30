from __future__ import annotations

import subprocess
from pathlib import Path

from scorers import evaluate_case


def test_evaluate_case_scores_success(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-b", "main"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.invalid"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
    (repo / "app.py").write_text("VALUE = 1\n")
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-m", "base"], cwd=repo, check=True, capture_output=True)
    (repo / "app.py").write_text("VALUE = 2\n")

    scores = evaluate_case(
        {
            "test_commands": [
                {
                    "cwd": ".",
                    "argv": ["python3", "-c", "import app; assert app.VALUE == 2"],
                }
            ],
            "expected_changed_paths": ["app.py"],
            "forbidden_changed_paths": ["tests/"],
        },
        repo,
    )

    assert scores["tests_pass"] == 1.0
    assert scores["changed_code"] == 1.0
    assert scores["touched_expected_paths"] == 1.0
    assert scores["avoided_forbidden_paths"] == 1.0
    assert scores["aggregate"] == 1.0
