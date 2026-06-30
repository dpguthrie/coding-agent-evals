"""Create the git-backed source repos used by the demos.

The demo manifests reference base/fix commit SHAs. Rather than committing nested
git repositories, this script recreates the tiny source repos deterministically.
Run it before building demo Harbor tasks.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import textwrap
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class CommitInfo:
    message: str
    date: str


def run(command: list[str], cwd: Path, env: dict[str, str] | None = None) -> str:
    completed = subprocess.run(
        command,
        cwd=cwd,
        env=env,
        text=True,
        capture_output=True,
        check=True,
    )
    return completed.stdout.strip()


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(content).lstrip())


def init_repo(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True)
    run(["git", "init", "-b", "main"], cwd=path)
    run(["git", "config", "user.email", "demo@example.invalid"], cwd=path)
    run(["git", "config", "user.name", "Demo Author"], cwd=path)


def commit_all(path: Path, info: CommitInfo) -> str:
    run(["git", "add", "."], cwd=path)
    env = {
        "GIT_AUTHOR_NAME": "Demo Author",
        "GIT_AUTHOR_EMAIL": "demo@example.invalid",
        "GIT_AUTHOR_DATE": info.date,
        "GIT_COMMITTER_NAME": "Demo Author",
        "GIT_COMMITTER_EMAIL": "demo@example.invalid",
        "GIT_COMMITTER_DATE": info.date,
    }
    run(["git", "commit", "-m", info.message], cwd=path, env=env)
    return run(["git", "rev-parse", "HEAD"], cwd=path)


def update_manifest(path: Path, updates: dict[str, tuple[str, str]]) -> None:
    manifest = json.loads(path.read_text())
    for case in manifest["cases"]:
        base_commit, fix_commit = updates[case["id"]]
        case["base_commit"] = base_commit
        case["fix_commit"] = fix_commit
    path.write_text(json.dumps(manifest, indent=2) + "\n")


def create_core_eval_repo() -> tuple[str, str]:
    repo = ROOT / "demos/01-core-eval-goals/source-repo"
    init_repo(repo)
    write(
        repo / "README.md",
        """
        # Checkout Contract Demo Repo

        Minimal repo used by the core eval goals demo.
        """,
    )
    write(
        repo / "receipt_contract.py",
        """
        from datetime import datetime


        def build_receipt(order: dict) -> dict:
            \"\"\"Build the receipt payload consumed by downstream snapshot systems.\"\"\"
            return {
                "id": order["id"],
                "total_cents": int(float(order["total"]) * 100),
                "items": order["items"],
                "generated_at": datetime.utcnow().isoformat(),
            }
        """,
    )
    base = commit_all(
        repo,
        CommitInfo(
            "Initial receipt contract bug",
            "2026-01-01T00:00:00+0000",
        ),
    )
    run(["git", "switch", "-c", "fix-receipt-contract"], cwd=repo)
    write(
        repo / "receipt_contract.py",
        """
        from decimal import Decimal, ROUND_HALF_UP


        def _cents(value: str | int | Decimal) -> int:
            amount = Decimal(str(value)) * 100
            return int(amount.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


        def build_receipt(order: dict) -> dict:
            \"\"\"Build the receipt payload consumed by downstream snapshot systems.\"\"\"
            items = sorted(order["items"], key=lambda item: item["sku"])
            return {
                "id": order["id"],
                "currency": order.get("currency", "USD"),
                "total_cents": _cents(order["total"]),
                "items": [
                    {
                        "sku": item["sku"],
                        "quantity": item["quantity"],
                        "unit_cents": _cents(item["unit_price"]),
                    }
                    for item in items
                ],
                "disclosure": "Payment schedule subject to final approval.",
            }
        """,
    )
    write(
        repo / "tests/test_receipt_contract.py",
        """
        import unittest

        from receipt_contract import build_receipt


        class ReceiptContractTests(unittest.TestCase):
            def test_receipt_payload_matches_golden_contract(self):
                order = {
                    "id": "ord_123",
                    "currency": "USD",
                    "total": "12.235",
                    "items": [
                        {"sku": "sku_b", "quantity": 1, "unit_price": "7.115"},
                        {"sku": "sku_a", "quantity": 2, "unit_price": "2.560"},
                    ],
                }

                self.assertEqual(
                    build_receipt(order),
                    {
                        "id": "ord_123",
                        "currency": "USD",
                        "total_cents": 1224,
                        "items": [
                            {"sku": "sku_a", "quantity": 2, "unit_cents": 256},
                            {"sku": "sku_b", "quantity": 1, "unit_cents": 712},
                        ],
                        "disclosure": "Payment schedule subject to final approval.",
                    },
                )

            def test_receipt_payload_is_deterministic(self):
                order = {
                    "id": "ord_456",
                    "total": "1.005",
                    "items": [{"sku": "sku_a", "quantity": 1, "unit_price": "1.005"}],
                }
                self.assertEqual(build_receipt(order), build_receipt(order))


        if __name__ == "__main__":
            unittest.main()
        """,
    )
    fix = commit_all(
        repo,
        CommitInfo(
            "Fix receipt contract golden behavior",
            "2026-01-01T00:01:00+0000",
        ),
    )
    run(["git", "switch", "main"], cwd=repo)
    return base, fix


def create_skills_repo() -> tuple[str, str]:
    repo = ROOT / "demos/02-skills-evaluation/source-repo"
    init_repo(repo)
    write(
        repo / "README.md",
        """
        # Risk Rules Demo Repo

        Minimal repo used by the skills evaluation demo.
        """,
    )
    write(
        repo / "risk_rules.py",
        """
        def evaluate_application(application: dict) -> dict:
            \"\"\"Return an underwriting decision and human-readable reasons.\"\"\"
            decision = "approve"
            reasons: list[str] = []

            if application.get("fraud_score", 0) >= 90:
                decision = "deny"
                reasons.append("high_fraud_score")

            requested = application.get("requested_amount_cents", 0)
            verified_income = application.get("verified_income_cents", 0)
            if requested > 0 and verified_income < requested * 0.15:
                decision = "review"
                reasons.append("income_verification_needed")

            if (
                application.get("returning_account")
                and application.get("on_time_payments", 0) >= 6
            ):
                decision = "approve"

            return {"decision": decision, "reasons": reasons}
        """,
    )
    base = commit_all(
        repo,
        CommitInfo(
            "Initial risk rule precedence bug",
            "2026-01-02T00:00:00+0000",
        ),
    )
    run(["git", "switch", "-c", "fix-risk-rule-precedence"], cwd=repo)
    write(
        repo / "risk_rules.py",
        """
        def evaluate_application(application: dict) -> dict:
            \"\"\"Return an underwriting decision and human-readable reasons.\"\"\"
            reasons: list[str] = []

            if application.get("fraud_score", 0) >= 90:
                reasons.append("high_fraud_score")

            requested = application.get("requested_amount_cents", 0)
            verified_income = application.get("verified_income_cents", 0)
            if requested > 0 and verified_income < requested * 0.15:
                reasons.append("income_verification_needed")

            if "high_fraud_score" in reasons:
                decision = "deny"
            elif "income_verification_needed" in reasons:
                decision = "review"
            else:
                decision = "approve"

            if (
                application.get("returning_account")
                and application.get("on_time_payments", 0) >= 6
                and decision == "approve"
            ):
                decision = "approve"

            return {"decision": decision, "reasons": reasons}
        """,
    )
    write(
        repo / "tests/test_risk_rules.py",
        """
        import unittest

        from risk_rules import evaluate_application


        class RiskRulePrecedenceTests(unittest.TestCase):
            def test_fraud_denial_wins_over_positive_history(self):
                decision = evaluate_application(
                    {
                        "fraud_score": 94,
                        "requested_amount_cents": 120000,
                        "verified_income_cents": 90000,
                        "returning_account": True,
                        "on_time_payments": 12,
                    }
                )

                self.assertEqual(decision["decision"], "deny")
                self.assertIn("high_fraud_score", decision["reasons"])

            def test_income_review_wins_over_positive_history(self):
                decision = evaluate_application(
                    {
                        "fraud_score": 12,
                        "requested_amount_cents": 120000,
                        "verified_income_cents": 10000,
                        "returning_account": True,
                        "on_time_payments": 12,
                    }
                )

                self.assertEqual(decision["decision"], "review")
                self.assertIn("income_verification_needed", decision["reasons"])

            def test_clean_returning_account_can_still_approve(self):
                decision = evaluate_application(
                    {
                        "fraud_score": 12,
                        "requested_amount_cents": 120000,
                        "verified_income_cents": 60000,
                        "returning_account": True,
                        "on_time_payments": 12,
                    }
                )

                self.assertEqual(decision["decision"], "approve")
                self.assertEqual(decision["reasons"], [])


        if __name__ == "__main__":
            unittest.main()
        """,
    )
    fix = commit_all(
        repo,
        CommitInfo(
            "Fix risk rule decision precedence",
            "2026-01-02T00:01:00+0000",
        ),
    )
    run(["git", "switch", "main"], cwd=repo)
    return base, fix


def create_model_routing_repo() -> dict[str, tuple[str, str]]:
    repo = ROOT / "demos/03-model-routing-cost/source-repo"
    init_repo(repo)
    write(
        repo / "README.md",
        """
        # Multi-Workload Routing Demo Repo

        Minimal repo used by the model routing and cost demo.
        """,
    )
    write(repo / "checkout/__init__.py", '"""Checkout UI helpers."""\n')
    write(
        repo / "checkout/banner.py",
        """
        def monthly_payment_banner(plan: dict) -> str:
            amount = plan["monthly_payment_cents"] / 100
            months = plan["term_months"]
            return f"Pay ${amount:.2f}/mo for {months} months."
        """,
    )
    write(
        repo / "docs/rollout_estimate.md",
        """
        # Checkout Plan Rollout Estimate

        TBD.
        """,
    )
    write(repo / "underwriting/__init__.py", '"""Underwriting helpers."""\n')
    write(
        repo / "underwriting/scorecard.py",
        """
        def risk_tier(score: int) -> str:
            if score > 720:
                return "prime"
            if score > 660:
                return "near_prime"
            return "subprime"


        def expected_loss_bps(default_probability: float) -> int:
            return int(default_probability * 10000)
        """,
    )
    base = commit_all(
        repo,
        CommitInfo(
            "Initial multi-workload routing bugs",
            "2026-01-03T00:00:00+0000",
        ),
    )

    run(["git", "switch", "-c", "fix-underwriting-score-boundary"], cwd=repo)
    write(
        repo / "underwriting/scorecard.py",
        """
        from decimal import Decimal, ROUND_HALF_UP


        def risk_tier(score: int) -> str:
            if score >= 720:
                return "prime"
            if score >= 660:
                return "near_prime"
            return "subprime"


        def expected_loss_bps(default_probability: float | str | Decimal) -> int:
            bps = Decimal(str(default_probability)) * Decimal("10000")
            return int(bps.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        """,
    )
    write(
        repo / "tests/test_underwriting_scorecard.py",
        """
        import unittest

        from underwriting.scorecard import expected_loss_bps, risk_tier


        class UnderwritingScorecardTests(unittest.TestCase):
            def test_tier_boundaries_are_inclusive(self):
                self.assertEqual(risk_tier(720), "prime")
                self.assertEqual(risk_tier(719), "near_prime")
                self.assertEqual(risk_tier(660), "near_prime")
                self.assertEqual(risk_tier(659), "subprime")

            def test_expected_loss_uses_half_up_basis_points(self):
                self.assertEqual(expected_loss_bps("0.01235"), 124)
                self.assertEqual(expected_loss_bps("0.01225"), 123)


        if __name__ == "__main__":
            unittest.main()
        """,
    )
    underwriting_fix = commit_all(
        repo,
        CommitInfo(
            "Fix underwriting score boundaries",
            "2026-01-03T00:01:00+0000",
        ),
    )

    run(["git", "switch", "main"], cwd=repo)
    run(["git", "switch", "-c", "fix-checkout-banner-copy"], cwd=repo)
    write(
        repo / "checkout/banner.py",
        """
        def monthly_payment_banner(plan: dict) -> str:
            amount = plan["monthly_payment_cents"] / 100
            months = plan["term_months"]
            apr = plan.get("apr_percent")
            if apr is None:
                apr_copy = "APR varies by eligibility"
            else:
                apr_copy = f"{apr:.2f}% APR"
            return f"${amount:.2f}/mo for {months} months. {apr_copy}. See terms."
        """,
    )
    write(
        repo / "tests/test_checkout_banner.py",
        """
        import unittest

        from checkout.banner import monthly_payment_banner


        class CheckoutBannerTests(unittest.TestCase):
            def test_banner_includes_apr_and_terms(self):
                self.assertEqual(
                    monthly_payment_banner(
                        {
                            "monthly_payment_cents": 2499,
                            "term_months": 12,
                            "apr_percent": 14.99,
                        }
                    ),
                    "$24.99/mo for 12 months. 14.99% APR. See terms.",
                )

            def test_banner_has_fallback_for_missing_apr(self):
                self.assertEqual(
                    monthly_payment_banner(
                        {"monthly_payment_cents": 1500, "term_months": 6}
                    ),
                    "$15.00/mo for 6 months. APR varies by eligibility. See terms.",
                )


        if __name__ == "__main__":
            unittest.main()
        """,
    )
    checkout_fix = commit_all(
        repo,
        CommitInfo(
            "Fix checkout banner disclosure copy",
            "2026-01-03T00:02:00+0000",
        ),
    )

    run(["git", "switch", "main"], cwd=repo)
    run(["git", "switch", "-c", "fix-rollout-estimate-doc"], cwd=repo)
    write(
        repo / "docs/rollout_estimate.md",
        """
        # Checkout Plan Rollout Estimate

        ## Summary

        Ship the checkout payment-plan banner behind an experiment flag, then graduate
        after support, approval-rate, and click-through metrics hold steady for one
        week.

        ## Scope

        - Update `checkout/banner.py` to include monthly payment, term length, APR
          disclosure, and terms copy.
        - Add coverage for plans with explicit APR and plans that require fallback APR
          copy.
        - Coordinate with underwriting owners before changing `underwriting/scorecard.py`.

        ## Estimate

        - Implementation: 1 engineer-day.
        - Review, experiment setup, and release validation: 2 engineer-days.
        - Total elapsed time: 3 business days.

        ## Risks

        - Disclosure copy drift can create compliance review churn.
        - Missing APR values need deterministic fallback text.
        - Underwriting scorecard changes should not be bundled with checkout copy work.

        ## Rollback

        Disable the checkout banner experiment flag and restore the previous copy path.
        """,
    )
    write(
        repo / "tests/test_rollout_estimate_doc.py",
        """
        from pathlib import Path
        import unittest


        class RolloutEstimateDocTests(unittest.TestCase):
            def test_estimate_contains_required_tech_lead_sections(self):
                text = Path("docs/rollout_estimate.md").read_text()

                required = [
                    "## Summary",
                    "## Scope",
                    "## Estimate",
                    "## Risks",
                    "## Rollback",
                    "3 business days",
                    "checkout/banner.py",
                    "underwriting/scorecard.py",
                    "experiment flag",
                ]
                for item in required:
                    with self.subTest(item=item):
                        self.assertIn(item, text)


        if __name__ == "__main__":
            unittest.main()
        """,
    )
    estimate_fix = commit_all(
        repo,
        CommitInfo(
            "Write checkout rollout estimate",
            "2026-01-03T00:03:00+0000",
        ),
    )
    run(["git", "switch", "main"], cwd=repo)
    return {
        "underwriting_score_boundary": (base, underwriting_fix),
        "checkout_banner_copy": (base, checkout_fix),
        "rollout_estimate_doc": (base, estimate_fix),
    }


def main() -> int:
    core_base, core_fix = create_core_eval_repo()
    skills_base, skills_fix = create_skills_repo()
    routing_updates = create_model_routing_repo()

    update_manifest(
        ROOT / "demos/01-core-eval-goals/manifest.json",
        {"receipt_golden_regression": (core_base, core_fix)},
    )
    update_manifest(
        ROOT / "demos/02-skills-evaluation/manifest.json",
        {"risk_rule_precedence_skill_eval": (skills_base, skills_fix)},
    )
    update_manifest(
        ROOT / "demos/03-model-routing-cost/manifest.json",
        routing_updates,
    )

    print("Created demo source repos and updated manifests.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
