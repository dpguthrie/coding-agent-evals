# Model Routing and Cost Demo

Maps to model-selection and cost-optimization work, including budget-aware model
routing.

The demo contains one synthetic multi-workload repo with three independent fix
commits from the same base commit:

- `underwriting_score_boundary`: IC coding task for an ML/underwriting-style
  repo. This is the high-reasoning candidate where Opus-like models may be
  worth benchmarking.
- `checkout_banner_copy`: IC coding task for a UX/frontend-style repo. This is
  the likely Sonnet-sufficient candidate.
- `rollout_estimate_doc`: tech-lead task that reads repo context and writes an
  implementation estimate. This benchmarks non-code productivity tasks.

Run the same tasks under different model configs, then compare quality, cost,
tokens, changed paths, and trace behavior in Braintrust. The `persona`,
`workflow`, and `tags` fields in the manifest are the routing dimensions.

## What This Demo Can Prove

This demo shows how to build the first routing table before doing automatic
model routing. It intentionally mixes workload and persona:

- underwriting-style code where a stronger model may be justified
- frontend/copy code where a cheaper model may be enough
- tech-lead documentation and estimate work where the output is not primarily
  code

It can answer:

- Which model clears quality bars for each workflow?
- Which model is cheapest among the models that clear the bar?
- Do IC coding tasks and tech-lead planning tasks need different defaults?
- Do certain repos or workloads need Opus-like reasoning while others can use
  Sonnet or an open-source candidate?
- Are cost increases accompanied by actual quality improvements?

## Build Tasks

```bash
uv run python setup_demo_repos.py

uv run python build_harbor_tasks.py \
  --manifest demos/03-model-routing-cost/manifest.json \
  --source-repo demos/03-model-routing-cost/source-repo \
  --out demos/03-model-routing-cost/build/harbor_tasks \
  --overwrite
```

## Run Model Candidates

```bash
PYTHONPATH=$PWD uv run harbor run -c demos/03-model-routing-cost/harbor-sonnet.yaml
PYTHONPATH=$PWD uv run harbor run -c demos/03-model-routing-cost/harbor-opus-candidate.yaml
```

Update `harbor-opus-candidate.yaml` to the exact Opus or open-source candidate
model name being benchmarked.

## Good Braintrust Comparison

Compare `model-routing-sonnet` against `model-routing-opus-candidate` on:

- pass/fail and aggregate score per task
- cost and token metrics per task
- slices by `workflow`: `ml_underwriting_code`, `ux_frontend_code`,
  `documentation_estimate`
- slices by `persona`: `ic` vs. `tech_lead`
- whether higher-cost models only improve the expected high-complexity slices
- trace behavior, especially unnecessary file reads or repeated failed edits

## How This Maps To Real Model Routing

For real model routing, replace the synthetic repo with 4-5 real repos and keep
the manifest metadata disciplined. Useful routing dimensions are:

- repo family, such as underwriting, frontend, platform, or data
- persona, such as `ic` or `tech_lead`
- workflow, such as coding, doc review, estimate, test repair, or migration
- risk level, such as production-critical or low-risk internal tooling
- candidate model, platform, and thinking budget

The output of this demo is not an automatic router yet. It is the benchmark data
needed to justify routing rules.
