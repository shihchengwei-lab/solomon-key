# Solomon's Key user guide

[Home and quick start](../README.md) · [Examples](../examples/README.md) · [Changelog](../CHANGELOG.md)

## What each tool does

| What you want to do | Where to start |
| --- | --- |
| Check a draft contract for missing rules | `solomon.py audit` (Caim) |
| Approve the checks and record the contract's fingerprint | `solomon.py seal` |
| Judge an existing Python implementation | `solomon.py judge <contract> <candidate>`. Add `--deep` only when needed. |
| Generate, check and refine attempts while saving their counterexamples | `solomon.py summon` |
| Use any coding assistant or a human to supply candidate code | `solomon.py summon --medium inbox`; the CLI writes prompt files and reads answer files |
| Let Claude Code write the candidate code | `solomon.py summon --medium claude-cli`; see below |
| Let Claude Code check its own code against a sealed contract while it works | [MCP setup](#check-code-from-inside-claude-code-mcp) |
| Generate event sequences from a known finite-state model | `solomon.py plan`; takes a JSON transition table, separately from function acceptance testing |
| Test an optional Rust implementation compiled to WebAssembly | [Rust/Wasm walkthrough](RUST.md) |

This is an acceptance-testing prototype for small, specifiable functions and bounded state-machine exercises. Passing a finite test suite does not prove an implementation correct, and the Python static checks are not a security sandbox.

## What a contract looks like

A contract is one Python file. See [`examples/offering/contract.py`](../examples/offering/contract.py):

```python
NAME = "split_offering"
SIGNATURE = "def split_offering(total: int, temples: int) -> list[int]"
DESCRIPTION = "Split total incense points across temples standing in a row..."
INPUTS = {"total": st.integers(0, 100_000), "temples": st.integers(1, 60)}   # random input ranges
RULES = [
    {"id": "R2", "text": "The shares add up to the original total",          # for people
     "check": lambda i, o: sum(o) == i["total"]},                            # for the judge
    ...
]
EXAMPLES = [({"total": 10, "temples": 3}, [4, 3, 3]), ...]
```

A person only needs to read each rule's `text` and the `EXAMPLES`. If a `check` disagrees with an example, Caim reports the conflict and the contract cannot be sealed.

After the random inputs, the judge tries a second batch aimed at boundaries: the ends of each range, empty and full lists, ties. It reads the ranges from `INPUTS`, and can do so when every input is built from `st.integers` with both bounds, `st.lists` with a `max_size`, `st.tuples`, `st.text` with an explicit alphabet and a `max_size`, `st.none() | ...`, and `.filter(...)` on any of these. With anything else, such as `st.sampled_from`, `.map` or `st.builds`, the second batch is skipped; the JSON report's `trial.generator` and the run report say which input stopped it. To get the second batch for such a contract, declare the shape yourself next to `INPUTS`:

```python
INPUT_SCHEMA = {"fields": {"sessions": {"type": "list", "min_size": 0, "max_size": 25, "of": {"type": "tuple", "items": [
    {"type": "int", "min": 0, "max": 360}, {"type": "int", "min": 0, "max": 360}]}}}}
INPUT_VALID = lambda i: all(start < end for start, end in i["sessions"])   # optional; drops records the contract does not allow
```

The types are `int` (`min`, `max`), `str` (`alphabet`, `min_size`, `max_size`), `list` (`of`, `min_size`, `max_size`), `tuple` (`items`) and `optional` (`of`). A declared schema is a second description of the inputs, so keep it inside what `INPUTS` allows.

These contracts are acceptance criteria, not Design by Contract. They are checked from the outside before code is accepted, not as runtime pre- and post-conditions. Since v1.1.0, a stateful contract (`KIND = "machine"`) can test a sequence of operations and the state observed after each step. See the [stateful examples](../examples/README.md).

## Stateful contracts and frames

A contract with `KIND = "machine"` exercises a sequence rather than one input/output call. `INIT` defines starting state, `COMMANDS` declare updates and their permitted errors, and `QUERIES` describe values that can be observed. The implementation returns new state and a result from each command. Rules check each step and its observable state. Generated sequences are bounded by `MAX_STEPS`; the judge minimizes a failing sequence for replay. The built-in checks cover allowed errors, repeatability, and declared return types. Start with the [incense-stage illustration](../examples/incense_stage/contract.py) or the [sealed Devotion model](../examples/devotion/contract.py).

A framed contract can also supply `FRAME`, `HOOKS`, and `FRAME_TEXT`. The frame is sealed with the contract and handles agreed state-management rules. The candidate supplies just the declared hooks, which the runner checks and combines with the frame before judging it. A trusted frame can exclude classes of mistakes from the candidate interface, but the frame itself still needs review. Compare the [two-hook example](../examples/devotion_framed/contract.py) with the [single-hook example](../examples/devotion_reached/contract.py).

Stateful contracts currently use Python implementations. The judge's stateful sequence generator is part of contract testing; the `plan` command instead takes a separate transition table.

### Declared input domains

In `INIT` and each command's argument map, use a Python `range` for a finite integer interval or a tuple for explicit choices. Both ordinary generation and deep-input validation use that declaration. For example:

```python
COMMANDS = {
    "offer": {"amount": range(-5, 121)},
}
```

Here `0` is a legal *test input* even if the behavior contract requires rejecting it. `1` remains legal whether or not the ordinary generator sampled it; `121` is outside the declared test domain. Booleans are not integers for finite-domain membership. An example outside an explicit domain is a contract error. Stale replays outside explicit domains are left on disk but not run.

Existing Hypothesis strategies still work unchanged. For a legacy field in a deep model, Solomon's Key does not attempt to infer membership from an arbitrary strategy: it retains the sampled-value restriction for that field. When several legacy fields belong to one command, they must match one sampled combination together. You may migrate finite fields one at a time.

### Reading replay results

The trial reports how many inputs were eligible (`replayed`). Each rule stops at its first failure. Check `skipped` and `replay_errors` for invalid literals, argument shapes or stale finite-domain values (zero-based index and error type). A file-level error appears in `replay_error`. A bare value can supply a single argument. Dictionaries always name arguments.

Two optional settings belong in the contract before sealing. Both default to false.

- Set `REPLAY_IGNORE_KEY_ORDER = True` only if dictionary insertion order cannot affect the behavior under test. New archive entries then ignore key order recursively for JSON values. List and operation order always matter.
- Set `SHRINK_REPLAY = True` to shorten failing machine replays. Generated machine plans already use this search. The judge saves the full verdict first, then tries up to 200 shorter sequences per failure, removing single steps or pairs separated by zero or one step. It keeps the same rule violation or matching crash. If the search times out, the report retains the original evidence and sets `shrink_error`. The search never edits the saved sequence.

When JSON loses a Python type such as a tuple, `input_literal` carries the replay value. If no literal can restore it, the archive writer warns and skips that entry. The writer replaces the archive only after the new file has been written and closed. The runner delivers verdicts separately from any text printed by the candidate.

## Optional deep trial

Use `solomon judge` for an **existing Python implementation** of a sealed contract. The default runs the ordinary trial only. With `--deep`, a passing ordinary trial can add up to two routes against the *same sealed rules* of a machine contract. Use it when a decision may only become reachable beyond the contract's regular `MAX_STEPS`. `deep-trial` remains a compatibility alias for `judge --deep`.

```sh
# Copy these files to a scratch folder before sealing.
solomon seal contract.py
solomon judge contract.py answer_1.py
solomon judge contract.py answer_1.py --deep --max-steps 40 --extra-ops 64 --json
```

The [nursery example](../examples/deep_trial/contract.py) has a fifth-donation boundary that takes 25 steps to reach. Add `DEEP_MODEL` **inside the contract** before sealing it. Version 1 accepts:

- `init`: initial arguments accepted by the contract input policy, and `start`: the corresponding immutable, hashable model state.
- `actions`: finite `(command, args)` pairs admitted by the contract input policy above. The model does not need to repeat the input domain.
- `guards(state, action)`: a dictionary of stable, named Boolean conditions. All must be true to permit an action. An empty dictionary marks an action without guard targets.
- `step(state, action)`: a pure transition function. A denied action must return the unchanged model state.

The planner computes the shortest reach of isolated allow/deny boundaries in this finite model. It targets up to one late denial and one late acceptance; with remaining budget the latter can receive up to two state-changing follow-up steps. The model proposes inputs; it does not override a verdict or expand the standard generator. For short workflows, keep the ordinary contract simple and omit `DEEP_MODEL`. When deeper checks are justified, share transition helpers rather than writing the same behavior twice, and keep independently written expected examples.

The report lists route lengths, declared step cost and any counterexample. Use `--json` to capture the exact routes. File-based `judge` (both profiles) reads existing witnesses but never writes to the ordinary replay file.

Exit codes: **0** when the requested checks pass, **1** when the candidate or seal is rejected, and **2** when deep planning cannot complete (including too little budget or no late targets inside the chosen horizon) or CLI configuration is invalid. The default limit is 40 steps per supplemental route and 64 extra operations overall. This counts planned operation calls, not wall-clock time or repeated checks by the judge. Existing contracts, `summon`, and MCP do not require migration. Only use trusted executable contracts and candidates.

## Command reference

Run `solomon --help` or `solomon <command> --help` for exact flags. In a source checkout, use `python3 solomon.py` instead of `solomon`. To add a check to a trusted project, follow the [CI walkthrough and troubleshooting guide](CI.md).

| Command | Purpose |
| --- | --- |
| `grimoire` | List project roles. |
| `interview <request> --out <contract>` and `choose <contract> A` | Draft a contract and answer an optional A/B question. |
| `audit <contract>`, `seal <contract>`, `unseal <contract>` | Audit, approve, or reopen the contract for editing. |
| `summon <contract> --medium scripted --script <folder>` | Judge prewritten attempts; no model calls. |
| `summon <contract> --medium inbox --inbox <folder>` | Write `prompt_N.md` and wait for `answer_N.md` in a fresh run folder. |
| `summon ... --past <run-directory>` | Give the provider prior failed candidates from a run with a `log.json`. |
| `summon ... --base <incumbent>` | Compare an improvement candidate to the incumbent. |
| `judge <contract> <candidate>` | Check an existing Python implementation; add `--deep` for routes beyond the regular limit. |
| `deep-trial <contract> <candidate>` | Compatibility alias for `judge --deep`. |
| `plan <state-table.json> --seed 7` | Generate test sequences from a transition table. Without the Rust toolchain it uses a weaker Python planner and says so; see [the measured gap](RUST.md#execution-and-limits). Add `--strategy furcas` for the Python variant that looks for faults visible a step later. |
| `measure <contract> --current` | Measure how many operations make each benchmark fault visible and label planner misses. |

Exit codes `0` and `1` are judgments: the contract or candidate was checked and either passed or was rejected. Exit code `2` means the command could not reach a judgment, for example a missing file or flag, a provider that did not answer, or an incomplete deep check. The reason is one line on standard error, or the `error` field with `--json`. Set `SOLOMON_DEBUG=1` to add the traceback.

For both `interview` and `summon`, `--inbox` is the parent directory. Each invocation prints the exact prompt and answer paths inside its own `run-*` folder. Read and write files there; files at the parent or in earlier runs are ignored.

In inbox mode the tool provides rule text, examples, and failure feedback. Use a separate workspace or agent with only the prompt available if you need to preserve that visibility boundary; an agent with independent access to your checkout can read files itself.

## The pipeline, step by step

1. **Draft:** write a contract or use `solomon interview` to turn a written requirement into one. If it asks an A/B question, answer with `solomon choose`.
2. **Audit:** run `solomon audit` to check for inconsistent examples or possible missing rules.
3. **Seal:** review the rules and examples, then run `solomon seal`. Only a person seals the contract.
4. **Provide a candidate:** run `solomon judge` for an existing implementation. For a generation-and-retry workflow, use `solomon summon`. In that workflow the tool sends rule text, examples, and feedback to the chosen provider, not the contract source or benchmark cases.
5. **Judge:** the tool verifies the seal, runs static checks, replays saved counterexamples, and runs examples and property tests. The judge does not call an AI model.
6. **Refine (optional):** `summon` saves the passing candidate before trying a shorter version. A refinement replaces it only if it passes the checks again.

`summon` records each attempt, `log.json`, and `report.md` under `runs/<time>/` next to the contract. The project’s [historical runs](../records/runs/) are separate from newly generated output.

## The grimoire: optional project lore

The project borrows its character names from the *Ars Goetia*. They are labels for jobs; you do not need them to use the CLI, CI, or MCP.

| Name | Job | Uses AI? |
| --- | --- | --- |
| Solomon (you) | Read the rules and examples, then seal the contract | No, a person |
| #71 Dantalion | Draft a contract from a plain request; ask at most one A/B question | Yes |
| #53 Caim | Look for missing rules before sealing | No (its proposal generator was written by an AI and frozen) |
| #5 Marbas | Write the implementation | Yes |
| #72 Andromalius | Check the seal; scan the code for cheating | No (one of its two scanners was written by an AI and frozen) |
| #3 Vassago | Property tests, minimal counterexamples, replay | No |
| #55 Orobas | Final verdict | No |
| #61 Zagan | Shorten passing code; the result must pass again | Optional |
| #18 Bathin | Plan event sequences from a state table | No |
| #50 Furcas | Re-check fields that should not change, to catch faults that show up a step later | No |
| #39 Malphas | Compile Rust candidates to a closed WebAssembly module | No |
| #49 Crocell | Measure how many steps each fault needs before it shows; label the faults a planner missed | No |

"Written by an AI and frozen" means an AI wrote that module under a sealed benchmark, it passed, and it is now fixed code. It does not call a model while it runs.

## Sealing: what it protects and what it doesn't

Sealing records the contract's SHA-256 fingerprint in `contract.seal.json` and makes the file read-only.

- **It catches changes.** If the contract changes after sealing, for any reason, the next run refuses it. Every trial runs on a temporary copy whose fingerprint is checked again.
- **It does not stop someone with access to the folder.** Anyone who can edit the folder can unseal, edit and seal again. Read-only flags are not kept on every file system; the fingerprint check is what matters.
- **Why the craftsman cannot touch the contract:** not because of the seal, but because the craftsman only ever receives prompt text. It has no contract source, checks, benchmark or seal file, and no tool to read them.

## Counterexample store

`summon` and MCP's `judge` save failing inputs to `counterexamples.json` next to the contract; later trials read those inputs before generating new cases. The file-based CLI `judge` reads the same store but returns evidence without appending to it. Random tests use fixed seeds. Compare judgments using the same trial budget and stored inputs.

For an experimental contrast across a rename, projection, reader change, or
other representation boundary, see [Orias](../experiments/portfolio_corpus/ORIAS.md).
The experiment uses author-declared input relationships to build extra contrasts
within the same route budget. It does not replace the default planner or change
the judge. The [Witness Keeper experiment](../experiments/portfolio_rsi/README.md)
checks a different concern: whether reorganizing a deck preserves witnesses
to failures that were already observed.

## How the tool improves its own modules

Some modules (Vassago's input generator, Caim's proposals, Andromalius's second scanner, Zagan, Bathin's Rust planner) were written or rewritten by an AI under sealed contracts that carry a fixed benchmark:

- Each benchmark has public cases and held-out cases. The craftsman is told which public cases it missed, never which held-out cases. A benchmark may attach an `about` sentence to a public case in its `details`; a missed case is then reported with that sentence. The sentence is part of the sealed contract, so the person who seals it decides what the craftsman learns. An `about` on a held-out case is never relayed.
- In improve mode (`summon --base <current version>`), a new version must pass the contract and score higher than the current version on the public cases. A tie does not count.
- Old versions are kept in [`goetia/hunters/archive/`](../goetia/hunters/archive/); `python3 tools/score_file.py <contract> <file>` re-scores any version on any benchmark.
- Prompts are never weakened to force failures, and benchmarks are not changed to make a version pass. When a module reaches the top of its benchmark, a new contract is written and sealed by a person first.

See the [trial and archive index](TRIALS.md) for results and the [development history](HISTORY.md) for early rounds, including attempts that did not improve the tools.

## Rust mode

See [Rust/Wasm setup](RUST.md) for the toolchain, supported contract shape, and execution limits.

## Run a full round with Claude Code

Install [Claude Code](https://claude.com/claude-code) and sign in once by running `claude`. Then:

```sh
mkdir -p mine && cp examples/offering/contract.py mine/contract.py
python3 solomon.py audit  mine/contract.py
python3 solomon.py seal   mine/contract.py
python3 solomon.py summon mine/contract.py --medium claude-cli --max-attempts 3 --trials 200
```

Each attempt calls `claude -p` once. The prompt goes in on standard input, all Claude Code tools are turned off (`--tools ""`), and the call runs in an empty temporary folder, so the model sees only the prompt text, not the contract file. If Claude Code is missing, not signed in, or returns an error, the run stops with exit code 2 instead of treating the error message as code. Use `--model` to choose a model and `--ai-timeout` to set the wait per call (default 600 seconds).

Tests cover how the tool calls and reads `claude -p`, using a fake `claude` executable. A signed-in Claude Code was not available while this mode was built, so a live round has not been run by the project yet; the project's own measurements used inbox mode.

Run the project's tests with `python3 -m pip install pytest` and `python3 -m pytest -q`. GitHub Actions runs them on pushes to main and on pull requests (Python 3.12 and 3.13, plus a job with Rust and the wasm32 target).

## Check code from inside Claude Code (MCP)

If you installed only the core CLI, install the MCP extra before registration:

```sh
python3 -m pip install "solomon-key[mcp] @ git+https://github.com/shihchengwei-lab/solomon-key@v1.7.0"
```

`solomon_mcp.py` is an MCP server with three tools. Add it once:

```sh
claude mcp add solomon -- solomon-mcp --root /your/project
# from a source checkout instead: claude mcp add solomon -- python3 /full/path/solomon-key/solomon_mcp.py --root /your/project
```

- `describe`: show a contract's rules, examples and seal state.
- `judge`: check a Python implementation against a sealed contract (static cheating checks, examples, property tests per rule). It runs 1000 trials per rule unless the client passes `trials` (at most 2000), the same default as the CLI. Failures come back with counterexamples, which are also saved for replay.
- `audit`: Caim looks for missing rules in a draft contract.

There is no seal or unseal tool: only a person seals a contract, and `judge` refuses unsealed or modified contracts. Contracts that carry a benchmark (used to improve the tool's own modules) are refused by all three tools, so a client cannot probe hidden or held-out cases. Only contract files inside `--root` are loaded, because contracts are Python and get executed. The server does not hide files from Claude Code, which can already read your disk; it keeps the verdict deterministic and keeps the contract under human control. Python implementations only for now.

## Current limits

Passing a finite suite is not proof. Python static checks are not a sandbox; use trusted code and contracts. Each trial runs in its own process with a time limit and a 3 GB memory ceiling on every platform; a candidate that exceeds either fails its trial and is rejected. These limits protect the machine from a runaway candidate and are not a security boundary. The Claude CLI integration is tested with a fake executable; the project's reported live-model trials used inbox mode. See the [trial index](TRIALS.md) for measurements and the [records index](../records/README.md) for original artifacts.
