# Coding-Agent Eval Demos

These demos map the current Harbor plus Braintrust integration to the main
coding-agent eval use cases. They intentionally focus on repo-execution evals,
not black-box output-directory comparison harnesses.

Each demo owns its source repo, manifest, generated task output location, and
Harbor config templates.

If you are new to the Harbor/Braintrust split, read
`../docs/harbor-braintrust-concepts.md` first. It explains what a Harbor task
is, how it differs from a Braintrust dataset row, why Harbor owns execution, and
what information is needed to turn a real repo change into an eval.

## What These Demos Show

The demos are meant to show that a team can take a real repo state, a realistic
developer prompt, hidden verifier material, and a comparison dimension such as
skill, model, persona, or platform, then run it through Harbor while logging
scores, cost, and traces to Braintrust.

They are intentionally small, but each one follows the same shape expected for a
real repo:

- a local git-backed source repo with a known bad base commit and known good fix
- a manifest that records the prompt, base/fix commits, hidden test source,
  expected changed paths, forbidden paths, persona, workflow, kind, and tags
- generated Harbor tasks that keep hidden tests out of the agent prompt
- Harbor configs that run one or more experiment variants
- Braintrust experiments that can be compared by score, cost, tokens, and trace

## Demo Map

- `01-core-eval-goals`: baseline establishment, intentional delta testing, and
  regression guard against golden behavior.
- `02-skills-evaluation`: skill-off vs. skill-on comparison for a Claude skill
  review process.
- `03-model-routing-cost`: model/persona/workload matrix for routing
  and cost optimization.
- `04-ci-pr-time`: PR-time wiring pattern for task build, eval execution, and
  score comparison gates.

## Install Harbor With Braintrust

Install Harbor with the Braintrust plugin:

```bash
uv sync
uv run harbor plugins list
```

`uv run harbor plugins list` should include `braintrust`.

The Claude Code trace demos mount your local Braintrust Claude plugin into the
task container. Use `trace-claude-code` `1.4.4` or newer:

```bash
claude plugin update trace-claude-code@braintrust-claude-plugin
claude plugin list
```

## Common Flow

From the repository root:

```bash
uv run python setup_demo_repos.py
```

This creates the tiny git-backed demo source repos and updates the manifest
commit SHAs. The generated `source-repo/` directories are ignored on purpose so
the handoff repo does not commit nested git repositories.

```bash
uv run python build_harbor_tasks.py \
  --manifest demos/<demo>/manifest.json \
  --source-repo demos/<demo>/source-repo \
  --out demos/<demo>/build/harbor_tasks \
  --overwrite
```

Then run the demo-specific Harbor config:

```bash
PYTHONPATH=$PWD uv run harbor run -c demos/<demo>/<config>.yaml
```

Set these first for real agent runs:

```bash
# Either export these or put them in .env and pass --env-file .env.
# ANTHROPIC_API_KEY=...
# BRAINTRUST_API_KEY=...
```

If you are using the Harbor checkout rather than an installed `harbor` command:

```bash
cd /path/to/harbor
PYTHONPATH=/path/to/coding-agent-evals \
  uv run --extra braintrust harbor run \
  -c /path/to/coding-agent-evals/demos/<demo>/<config>.yaml
```

## Sanity Checks

Before spending agent budget, validate the eval case itself:

```bash
uv run python control_check.py \
  --manifest demos/<demo>/manifest.json \
  --source-repo demos/<demo>/source-repo \
  --cases all \
  --force
```

The negative control should fail and the positive control should pass. If that
is not true, the task is not ready for agent comparison.

## What To Compare In Braintrust

For each demo, compare:

- `aggregate`, `resolved`, `tests_pass`, and hidden-patch scores
- cost and token metrics
- changed-path scores, especially expected vs. forbidden paths
- trace shape, including whether the agent spent time in the expected files
- slices by manifest metadata: `persona`, `workflow`, `kind`, and `tags`

## Mapping To Real Repos

To convert a demo into a real eval:

1. Replace `source-repo` with an approved local clone of the target repo.
2. Pick base and fix commits from real historical changes.
3. Move hidden verifier material into either a fix-commit diff path or a patch
   file.
4. Keep prompts symptom-level and avoid leaking hidden tests.
5. Add metadata for the comparison you care about, such as repo family, persona,
   workflow, skill, model, or platform.
6. Run controls before running any agent.
