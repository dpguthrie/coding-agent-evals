# Harbor, Braintrust, and Eval Tasks

This document explains how to think about this scaffold if you are turning the
demos into real coding-agent evals.

## Short Version

Use Harbor to execute coding agents against reproducible repo tasks. Use
Braintrust to record, compare, trace, and review the results.

In this scaffold:

```text
case manifest
  -> generated Harbor task directories
  -> Harbor runs agent in an isolated environment
  -> Harbor applies hidden tests and computes verifier rewards
  -> harbor-braintrust logs a Braintrust experiment
  -> optional agent tracer attaches child spans under Harbor's agent span
```

The case manifest and generated Harbor tasks are the execution source of truth.
Braintrust receives a synced dataset row and experiment row for comparison and
observability.

## What Harbor Is Doing

Harbor is the eval runner and sandbox layer.

For each task, Harbor can:

- build or start an isolated environment for the repo
- put the repo at the exact base state the agent should see
- run a configured agent, such as Claude Code, Codex, or another adapter
- keep hidden verifier tests out of the agent prompt
- run verification after the agent finishes
- collect logs, artifacts, changed files, scores, and trajectory information
- run task/model/skill/platform variants consistently

That matters because coding-agent evals are not just function calls. They need a
real filesystem, real git state, a command-line agent, hidden tests, cleanup,
timeouts, concurrency limits, and reproducible verifier behavior.

## What Braintrust Is Doing

Braintrust is the experiment, tracing, scoring, and comparison layer.

For each Harbor run, the Braintrust plugin can:

- create or update a Braintrust dataset from the Harbor tasks
- create a Braintrust experiment for the Harbor job
- log one eval row per Harbor trial
- log Harbor verifier rewards as Braintrust scores or metrics
- log token and cost metrics when available
- record Harbor lifecycle spans, such as trial, environment, agent, and
  verification phases
- expose parent span context so an agent-specific tracer can attach richer child
  spans

Braintrust is not replacing Harbor's sandbox. It is where the results become
queryable, comparable, reviewable, and traceable.

## What Is A Harbor Task?

A Harbor task is an executable benchmark artifact. In this scaffold, generated
tasks look like:

```text
task-dir/
  instruction.md
  task.toml
  environment/
    Dockerfile
    repo/
  tests/
    test.sh
    case.json
    *_hidden.patch
    scorers.py
  solution/
    solution.patch
    solve.sh
```

The important pieces are:

- `instruction.md`: what the agent sees.
- `environment/repo`: the repo snapshot at `base_commit`.
- `tests/test.sh`: the hidden verifier Harbor runs after the agent finishes.
- `tests/*_hidden.patch`: hidden test material applied only during
  verification.
- `solution/solution.patch`: the known-good patch derived from `fix_commit`.
- `task.toml`: Harbor metadata, resource limits, and task identity.

The agent should see the repo and prompt, not the hidden tests.

## Harbor Dataset vs. Braintrust Dataset

The word "dataset" appears in both systems, but it does not mean exactly the
same thing.

In Harbor:

- a dataset is the collection of tasks Harbor should run
- in these demos, that is a local directory like
  `demos/02-skills-evaluation/build/harbor_tasks`
- Harbor uses those task directories to build environments, run agents, and run
  verifiers

In Braintrust:

- a dataset is a collection of rows used for experiment comparison
- the Harbor Braintrust plugin can sync one Braintrust dataset row per Harbor
  task
- those rows include the task name, instruction, task id, and metadata

In this scaffold, you should think of the manifest and Harbor tasks as the
source of truth. The Braintrust dataset is the reporting/comparison projection
created from those tasks.

## What The Integration Looks Like

The Harbor Braintrust plugin runs inside the Harbor process.

At job start, it:

1. validates the Braintrust API key and org
2. optionally syncs a Braintrust dataset from the Harbor task configs
3. creates a Braintrust experiment
4. optionally injects generic parent-span context into each agent environment

During the job, it logs Harbor lifecycle spans:

- trial start
- environment start
- agent start
- verification start
- trial end

At trial end, it logs:

- verifier rewards
- bounded numeric rewards as Braintrust scores
- other numeric rewards as Braintrust metrics
- task metadata and outputs
- cost and token metrics when Harbor has them

If `expose_span_context=true`, the plugin writes parent context into environment
variables. The default prefix is `HARBOR_BRAINTRUST`, so the generic variables
look like:

```text
HARBOR_BRAINTRUST_PROJECT_NAME
HARBOR_BRAINTRUST_EXPERIMENT_ID
HARBOR_BRAINTRUST_PARENT_SPAN_ID
HARBOR_BRAINTRUST_ROOT_SPAN_ID
```

An agent-specific tracer can consume those values and attach its own spans under
Harbor's `agent-start` span. For Claude Code, the demo configs set
`span_context_env_prefix=CC`, which changes the exported variables to
`CC_PROJECT_NAME`, `CC_EXPERIMENT_ID`, `CC_PARENT_SPAN_ID`,
`CC_ROOT_SPAN_ID`, and related values. The Braintrust Claude plugin consumes
that `CC_*` context.

## Why Not Just Run Claude Code Inside A Braintrust Eval?

Braintrust Eval is a strong fit when the thing being evaluated is a function or
service you can call directly from the eval process.

Coding agents are different. A Claude Code or Codex run is an external process
that needs a working repo, filesystem mutations, installation steps, test
isolation, logs, cleanup, and hidden verification. You can try to put all of
that inside a Braintrust Eval task, but then you are rebuilding much of Harbor:

- creating clean repo sandboxes
- installing and configuring the agent runtime
- hiding verifier files from the agent
- applying hidden tests only after the run
- collecting changed paths and artifacts
- enforcing timeouts and resource limits
- running local or containerized verification commands
- passing parent trace context into an external CLI process
- organizing retries and concurrency

The harder part is tracing. If the agent runs as a subprocess, Braintrust spans
from the parent eval process do not automatically appear inside the agent's own
instrumentation. The Harbor plugin solves the generic side by exposing parent
span context at the right lifecycle point. The agent-specific tracer then uses
that context to attach detailed spans under the Harbor eval row.

The division of labor is:

```text
Harbor: execute the coding task correctly
Braintrust: record and compare the result
Agent tracer: capture rich agent internals under the right parent span
```

## How To Create A Real Eval Case

The easiest path is to have an agent create the manifest and task from a real
repo change. Give the agent this information:

- local path to the approved repo clone
- the base commit the coding agent should start from
- the fix commit that represents known-good behavior
- the prompt a developer would realistically give the agent
- which files contain hidden tests or verifier material
- the verifier commands to run after hidden tests are applied
- expected changed paths
- forbidden changed paths
- metadata: persona, workflow, repo family, task kind, skill/model/platform
  dimensions, and any tags

The scaffold then generates Harbor tasks:

```bash
uv run python setup_demo_repos.py  # Only needed for the synthetic demos.

uv run python build_harbor_tasks.py \
  --manifest cases/coding_agent_cases.json \
  --source-repo /path/to/repo \
  --out build/harbor_tasks \
  --overwrite
```

Before running an agent, validate the case:

```bash
uv run python control_check.py \
  --manifest cases/coding_agent_cases.json \
  --source-repo /path/to/repo \
  --cases all \
  --force
```

The negative control should fail and the positive control should pass.

## What Makes A Good Task?

A good coding-agent task has:

- a realistic prompt that does not leak the hidden verifier
- a base commit that actually exhibits the problem
- a fix commit that actually resolves the problem
- focused hidden tests that fail on base and pass on fix
- verifier commands that are deterministic and reasonably fast
- expected and forbidden changed paths
- enough metadata to compare meaningful slices later

Avoid tasks where:

- the prompt tells the agent exactly what hidden tests assert
- the verifier depends on a flaky external service
- the fix requires huge unrelated refactors
- the positive control does not pass cleanly
- the negative control already passes

## How To Read The Demos

The demos are small examples of the same pattern:

- `01-core-eval-goals`: one task for baseline, delta testing, and regression
  guard.
- `02-skills-evaluation`: the same task run with and without a skill.
- `03-model-routing-cost`: the same task set run across model
  candidates and sliced by persona/workflow.
- `04-ci-pr-time`: the shape of a PR-time build, run, and comparison gate.

The demo repos are intentionally tiny. The structure is the point: replace the
source repo, commits, prompts, verifier patches, and metadata with real cases.
