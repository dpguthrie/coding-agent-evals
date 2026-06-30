# Skills Evaluation Demo

Maps to a common skill-review priority: determine whether a Claude skill
improves agent output or makes it worse.

The task is a rule-precedence bug. The agent prompt is
deliberately normal and does not contain all internal rule-review heuristics.
The skill supplies those heuristics. Run the same generated Harbor tasks twice:
skill off and skill on.

## What This Demo Can Prove

This demo shows a PR-time skill evaluation pattern. The only intended change
between the two runs is whether the agent receives the skill.

It can answer:

- Does the skill improve correctness on a realistic repo task?
- Does the skill reduce wandering or forbidden file edits?
- Does the skill increase cost or tokens enough to offset the quality gain?
- Does the trace show the agent using the intended review heuristic?

The demo skill lives in `skills/rule-precedence-review/SKILL.md`. It describes
decision precedence rules that are useful for this task but are not leaked into
the task prompt.

## Build Tasks

```bash
uv run python setup_demo_repos.py

uv run python build_harbor_tasks.py \
  --manifest demos/02-skills-evaluation/manifest.json \
  --source-repo demos/02-skills-evaluation/source-repo \
  --out demos/02-skills-evaluation/build/harbor_tasks \
  --overwrite
```

## Compare Skill Off vs. Skill On

```bash
PYTHONPATH=$PWD uv run harbor run -c demos/02-skills-evaluation/harbor-skill-off.yaml
PYTHONPATH=$PWD uv run harbor run -c demos/02-skills-evaluation/harbor-skill-on.yaml
```

Compare aggregate score, changed paths, cost, and trace shape in Braintrust.

## Good Braintrust Comparison

Compare `skill-eval-rule-precedence-skill-off` against `skill-eval-rule-precedence-skill-on` on:

- score lift: `aggregate`, `resolved`, and `tests_pass`
- regressions: forbidden path edits and hidden-patch failures
- cost and token deltas
- trace shape: fewer irrelevant reads, fewer failed edits, clearer reasoning path
- per-task metadata: `workflow=skill_delta`, `persona=ic`, and `tags=skills`

## How This Maps To Real Skill Review

For a real skill PR, keep the generated task set fixed and change only the skill
version. This gives a clean before/after comparison for the skill review
process. The same pattern works for adding a skill, editing a skill, removing a
skill, or comparing team-specific skill variants.
