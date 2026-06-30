# Core Eval Goals Demo

Maps to three broad repo-level eval motivations:

- Baseline establishment: run the task once to measure current agent quality,
  cost, and trace behavior.
- Intentional delta testing: rerun the exact task after changing model, prompt,
  platform, thinking budget, or skills.
- Regression guard: compare against golden receipt-contract behavior so a
  platform migration cannot silently change output quality.

The source repo is a small checkout receipt serializer. The base commit has a
non-deterministic serializer that uses float math and omits required contract
fields. The hidden verifier applies golden-contract tests from the fix commit.

## What This Demo Can Prove

This demo is the simplest story to show a team that wants a regression guard
before changing agent platform, model, prompt, or thinking budget.

It can answer:

- Does the current agent fix the known checkout receipt bug?
- Does a platform migration preserve quality against the same golden behavior?
- Did a prompt/model/settings change alter cost or token use without improving
  quality?
- Did the agent touch only the expected application file and avoid hidden tests?

The expected shape is one task, one prompt, and one hidden golden-contract test
suite. You can run the baseline once, then copy or edit the Harbor config to run
an intentional delta against the exact same generated task.

## Build Tasks

```bash
uv run python setup_demo_repos.py

uv run python build_harbor_tasks.py \
  --manifest demos/01-core-eval-goals/manifest.json \
  --source-repo demos/01-core-eval-goals/source-repo \
  --out demos/01-core-eval-goals/build/harbor_tasks \
  --overwrite
```

## Run

```bash
PYTHONPATH=$PWD uv run harbor run -c demos/01-core-eval-goals/harbor-baseline.yaml
```

Use the same generated tasks with a second config or edited `model_name` to
represent the intentional delta, then compare the two Braintrust experiments.

## Good Braintrust Comparison

Compare the baseline experiment against the delta experiment on:

- `aggregate`, `resolved`, and `tests_pass`
- hidden-patch application success
- expected path score for `receipt_contract.py`
- forbidden path score for `tests/`
- cost and token metrics
- trace evidence that the agent inspected the serializer rather than guessing

## How This Maps To Real Repos

Replace the demo receipt serializer with a real repo area that has a stable
expected output contract, such as generated API responses, config output, UI copy
snapshots, or policy payloads. The fix commit supplies the hidden verifier
material; the prompt stays at the user-facing symptom level.
