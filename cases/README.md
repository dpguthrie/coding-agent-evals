# Case Manifests

`coding_agent_cases.json` should be the source of truth for real cases. The
shape is:

- `base_commit`: the repo state given to the agent
- `fix_commit`: known-good upstream fix used only for provenance, oracle
  controls, hidden-test extraction, and solution patch generation
- `prompt`: symptom-level request shown to the agent
- `test_patch`: hidden repro material applied after the agent finishes
- `test_commands`: focused verifier commands run after hidden tests are applied

Keep prompts realistic and avoid putting the hidden verifier details in them.

The manifest is not itself a Harbor task and is not itself a Braintrust dataset.
It is the compact source-of-truth input used by this scaffold to generate Harbor
task directories. The Harbor Braintrust plugin can then sync those generated
tasks into a Braintrust dataset for experiment comparison.

See `../docs/harbor-braintrust-concepts.md` for the full conceptual split.
