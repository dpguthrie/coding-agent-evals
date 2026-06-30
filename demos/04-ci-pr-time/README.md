# CI and PR-Time Demo

Maps to the cross-team requirement to run evals in CI and compare score/cost
against a baseline.

This directory does not own a separate source repo because it intentionally
reuses the skills-evaluation demo as the PR-time change. That overlap is the
point: the same skill PR can build Harbor tasks, run skill-off and skill-on
experiments, and gate on aggregate score/cost deltas.

## What This Demo Can Prove

This demo shows how the same eval setup can become a PR check for skill,
prompt, model, or platform changes.

It can answer:

- Can CI build the Harbor tasks from the manifest?
- Can CI run a baseline and candidate experiment with the same task set?
- Can a PR be gated on score and cost deltas rather than just raw test pass/fail?
- Can the comparison dimensions be stable enough for automated reporting?

The included gate file is intentionally simple. A production gate would usually
pull current and baseline Braintrust experiment summaries, compare score/cost
thresholds, and post a PR comment.

## Local Smoke

```bash
bash demos/04-ci-pr-time/ci_smoke.sh
```

The script builds the skills demo tasks and prints the two Harbor commands
that a CI job would run. Set `RUN_EVALS=1` to execute them.

## GitHub Actions Template

See `sample-github-action.yml`. It is intentionally stored here rather than
`.github/workflows` so it can be reviewed as a demo artifact before being wired
into a real repository.

## What To Wire In Later

The next production pieces are:

- a stable baseline experiment selector, usually last passing run on `main`
- a `bt sql` or Braintrust API comparison script
- PR comment output with score, cost, and trace links
- threshold policy from `ci_gate.example.json`
- optional required status check when score drops or cost increases too much

## How This Maps To CI

For a skill workflow, this becomes a skill PR check. For model-routing work, the
same structure can run scheduled or PR-triggered model candidate comparisons.
For platform migration, it can run the old platform and new platform configs
against the same generated Harbor tasks.
