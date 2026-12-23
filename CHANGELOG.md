# Changelog

Versions follow [Semantic Versioning](https://semver.org/). For trial budgets and reports, see the [trial index](docs/TRIALS.md). The [previous changelog](https://github.com/shihchengwei-lab/solomon-key/blob/2c723870c04af5665f57e4568acd44faf1acab84/CHANGELOG.md) preserves the original historical detail.

## Unreleased

- The Chinese name shown for #72 Andromalius is now 安杜馬利烏士. It was 安德雷斐斯, which is the usual Chinese name of a different spirit, #65 Andrealphus. `solomon grimoire` and the message printed when the Rust planner fails its build check use the new name; nothing else in the output changes. The six bundled `examples/andromalius*` contracts carried the old name in their descriptions and were re-sealed with it corrected, so their fingerprints are new; their rules, examples and benchmarks are unchanged.

## [1.7.0](https://github.com/shihchengwei-lab/solomon-key/releases/tag/v1.7.0) — 2026-12-23

- MCP's `judge` now runs 1000 trials per rule by default, the same as the CLI; it used to run 200. A candidate that passed through MCP before can now be rejected, and a call on a correct candidate takes longer (measured on two bundled examples: about 2–5 seconds at 200, 4–20 seconds at 1000). Clients can still pass `trials`.

- On Windows a trial now has the same 3 GB memory ceiling it already had elsewhere. A candidate that asks for more fails inside its own trial with `MemoryError` and is rejected; before, Windows set no ceiling and such a candidate could pass or exhaust the machine. The ceiling covers the trial process and anything it starts. If the ceiling cannot be set the trial does not run.

## [1.6.0](https://github.com/shihchengwei-lab/solomon-key/releases/tag/v1.6.0) — 2026-12-22

- The same contract and candidate now meet the same inputs whether the tool runs from an installed copy or from a source checkout. Hypothesis draws some inputs from numbers and strings found in loaded local source files; from a checkout that included this tool's own source, so three bundled faulty programs got opposite verdicts in the two layouts. The collection is now switched off in the trial runner and in the contract-reading comparison. An installed copy collected nothing before, so this alone does not change its inputs; a checkout now matches it. The [measurement](experiments/feedback_explorer/REPORT.md) has the details.

- Benchmark scores taken from a checkout before this version included those local constants. Gate and held-out counts on the four generator benchmarks that were re-scored did not move; which seed catches a case can differ.

- The boundary-input generator for function contracts now runs for any contract whose `INPUTS` it can read, and from an installed copy. It used to look the input shape up by function name in a benchmark file that the wheel does not ship, so it ran only from a source checkout and only for the bundled benchmark's functions. A function candidate that passed before can now be rejected. Contracts built from `st.integers`, `st.lists`, `st.tuples`, `st.text` with an explicit alphabet, `st.none() | ...` and `.filter` are read directly; others can declare `INPUT_SCHEMA` and `INPUT_VALID`, described in the [guide](docs/GUIDE.md).

- The JSON report's `trial.generator` says how many boundary inputs were tried, or which input prevented it; run reports print the same. It replaces `trial.v2_inputs`.

- From a source checkout, the bundled `rituals`, `poem` and `hours` examples no longer get boundary inputs, because their `INPUTS` use `st.builds`, `.map` and a general `st.one_of`. Installed copies never gave them any.

## [1.5.0](https://github.com/shihchengwei-lab/solomon-key/releases/tag/v1.5.0) — 2026-12-22

- Improve mode can tell the provider what a missed public benchmark case tests. A benchmark contract may attach an `about` sentence to a public case; `summon --base` relays it with the case name. Held-out cases are never described. Existing sealed benchmarks attach nothing, so their feedback is unchanged.

- The default sequence generator for stateful contracts is now `vassago_machine_v3.py`. On the fifth stateful-generator benchmark it catches 27 of 28 public faults (previously 26) with held-out unchanged at 18 of 24 and no false alarms. A stateful candidate that passed before can now be rejected. `vassago_machine_v2.py` remains for the frozen experiments.

- Seal files and run logs record contract paths with forward slashes on every platform; sealing on Windows used to write backslashes.

## [1.4.1](https://github.com/shihchengwei-lab/solomon-key/releases/tag/v1.4.1) — 2026-12-22

- Use plain-English terms in the onboarding guide, CLI help, verdicts, run reports, and MCP. Command names and structured fields stay the same.

- Added a CI onboarding walkthrough and verified ordinary judgment, deep counterexamples, replay, and nonzero exit codes against the installed wheel.

- Inbox runs use separate folders so a previous answer cannot be mistaken for a new reply. Scripted refinement is selected by the workflow, not by prompt wording.

- Exit code `1` now comes only from a completed judgment. A missing flag or file, an inbox that times out, and any unexpected error exit with `2` and a one-line reason (the `error` field with `--json`) instead of a traceback and `1`. `measure` on a contract without a state-machine benchmark also exits `2`. Set `SOLOMON_DEBUG=1` to see the traceback.

- Static-check, Rust build, and Wasm runtime reasons are in English, and the second-generation check prefix is `(extended)`. What each check rejects is unchanged.

- Fixed on Windows: sealed example contracts and benchmark fixtures keep their fingerprints because every text file is now checked out with LF line endings, and CLI reports stay readable on terminals with a legacy code page. An existing Windows checkout needs a fresh checkout to pick this up.

- Replayed counterexamples are validated against the contract's inputs, and a shrunk stateful counterexample must fail the same rule in the same way as the original. A verdict is still written when a counterexample cannot be serialized or shrinking times out.

- `audit` and `seal` stop a rule check after one second on every platform. Checks now run in a separate process, so a rule that never returns no longer hangs the audit on Windows. A check that is too slow or crashes still counts as rejecting that proposal; audit results for the bundled contracts are unchanged.

- A verdict now has one status: passed, rejected, or inconclusive. `verdict.passed`, `baseline_passed`, and `exit_code` in the JSON report all derive from it, so a deep trial that did not finish cannot be reported as a pass. The report for an unsealed contract now includes `baseline_passed: false` like every other report.

- Judging takes a contract only after its bytes have matched its seal, and judges those bytes. The CLI, MCP, and `summon` share that one check. A contract edited on disk while a candidate runs still rejects that candidate.

- The trial subprocess reads its settings from a job file. The `SOLOMON_REPLAY`, `SOLOMON_DEEP_TRIAL`, and `SOLOMON_REPORT` environment variables are no longer read; `SOLOMON_HOME` is still set for contracts that locate their benchmark files with it.

- The default input generator for function contracts is now `vassago_v5.py`. It adds inputs where several weights receive exactly the same fractional share of a total, which exposes tie-breaking and floating-point faults. On the third generator benchmark it catches 23 of 23 public faults (previously 21) and 15 of 16 held-out faults (previously 14), with no false alarms and no change on the earlier benchmarks. A candidate that passed before can now be rejected if it has such a fault.

- `audit` now also proposes cutting one range into two that touch, which exposes a missing "ranges must not touch" rule. The gap proposer is `caim_v6.py`: 19 of 19 public cases on the sixth proposer benchmark (previously 18) with held-out unchanged at 13 of 15. Audit results for the bundled contracts are unchanged.

- Fixed on Windows: `--medium claude-cli` no longer fails after the answer arrives when the empty working folder is still in use and cannot be removed. `tools/score_file.py` waits as long as the contract's `TRIAL_TIMEOUT` allows, as judging does, instead of a fixed 120 seconds.

- CI now runs the tests on Windows, checks that documented install commands name the current release, and requires a changelog entry when shipped code changes.

## [1.4.0](https://github.com/shihchengwei-lab/solomon-key/releases/tag/v1.4.0) — 2026-12-21

- Added `judge` for existing Python candidates and [`judge --deep`](docs/GUIDE.md#optional-deep-trial) for explicit, budgeted routes beyond a stateful contract's normal horizon. `deep-trial` remains an alias.
- Explicit finite machine input domains no longer depend on ordinary samples. Existing Hypothesis contracts keep their normal behavior.
- Shared the evaluator across CLI, MCP, and summon without changing their existing verdicts or replay persistence policies.

## [1.3.0](https://github.com/shihchengwei-lab/solomon-key/tree/v1.3.0) — 2026-12-21

- Added the [sixty-record portfolio ledger](experiments/portfolio_corpus/README.md): 35 new local models, 15 prior regression replays, one normal-only control, and nine documented exclusions. These are reduced behavioral models, not upstream integration tests.
- Added [Orias](experiments/portfolio_corpus/ORIAS.md) to the experimental harness. It builds contrasts across a declared representation change. The fixed-budget core deck caught 1,024/1,024 seed-by-fault observations on the frozen local boards, preserving incumbent hits and accepting the correct controls.
- Recorded a separate optimizer trial (256/256) and executable verification for experimental planner validity, determinism, and legacy-deck compatibility. The default CLI, MCP API, and judge behavior are unchanged.

## [1.2.0](https://github.com/shihchengwei-lab/solomon-key/tree/v1.2.0) — 2026-12-20

- Added Python regression models of HBase's block cache and Kafka's index cache, including framed versions. These model the reported behavior and do not test the upstream Java code.
- Added the third and fourth stateful-generator benchmarks. Generator v2 improved Kafka public recall from 8/9 to 9/9, retained HBase 8/9 and improved combined held-out recall from 17/24 to 18/24 in the no-examples comparison.
- Added the [six-round portfolio trial](experiments/portfolio_rsi/README.md) and Purson, the experimental Witness Keeper. Its replay check preserves previously observed failures when routes are reorganized. Workflow guidance found 14 of 15 card faults; 15 of 15 required replay with judge feedback. These are reduced regression models, not upstream integration tests.
- Archived historical runs under `records/runs/`, separated new run output from the archive, and consolidated the current documentation into one English edition.

## [1.1.0](https://github.com/shihchengwei-lab/solomon-key/tree/v1.1.0) — 2026-12-20

- Added stateful contracts: commands and queries over explicit state, sequence testing, step-by-step counterexamples and replay. Existing function-contract behavior remained compatible.
- Added framed stateful contracts: the human reviews the trusted frame, and the craftsman implements only the listed hooks. The judge still checks the whole assembled implementation.
- Added the Devotion cases and harder held-out variants, the first stateful generator, and batch scoring with `tools/score_bench.py`.
- Improved draft auditing of structured query results and added checks protecting framed contracts. See the frozen changelog for the detailed validation results.

## [1.0.0](https://github.com/shihchengwei-lab/solomon-key/tree/v1.0.0) — 2026-12-20

- First installable release: local CLI, MCP server, contract drafting and audit, human sealing, deterministic judge, counterexample replay and refinement.
- Included scripted, inbox and Claude CLI modes, optional Rust/Wasm evaluation, finite-state event planning, and incumbent-based improvement mode.
