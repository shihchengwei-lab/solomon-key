# Changelog

Versions follow [Semantic Versioning](https://semver.org/). For trial budgets and reports, see the [trial index](docs/TRIALS.md). The [previous changelog](https://github.com/shihchengwei-lab/solomon-key/blob/2c723870c04af5665f57e4568acd44faf1acab84/CHANGELOG.md) preserves the original historical detail.

## Unreleased

- Added Python regression models of HBase's block cache and Kafka's index cache, including framed versions. These model the reported behavior and do not test the upstream Java code.
- Added the third and fourth stateful-generator benchmarks. Generator v2 improved Kafka public recall from 8/9 to 9/9, retained HBase 8/9 and improved combined held-out recall from 17/24 to 18/24 in the no-examples comparison.
- Archived historical runs under `records/runs/`, separated new run output from the archive, and consolidated the current documentation into one English edition.

## [1.1.0](https://github.com/shihchengwei-lab/solomon-key/tree/v1.1.0) — 2026-12-20

- Added stateful contracts: commands and queries over explicit state, sequence testing, step-by-step counterexamples and replay. Existing function-contract behavior remained compatible.
- Added framed stateful contracts: the human reviews the trusted frame, and the craftsman implements only the listed hooks. The judge still checks the whole assembled implementation.
- Added the Devotion cases and harder held-out variants, the first stateful generator, and batch scoring with `tools/score_bench.py`.
- Improved draft auditing of structured query results and added checks protecting framed contracts. See the frozen changelog for the detailed validation results.

## [1.0.0](https://github.com/shihchengwei-lab/solomon-key/tree/v1.0.0) — 2026-12-20

- First installable release: local CLI, MCP server, contract drafting and audit, human sealing, deterministic judge, counterexample replay and refinement.
- Included scripted, inbox and Claude CLI modes, optional Rust/Wasm evaluation, finite-state event planning, and incumbent-based improvement mode.
