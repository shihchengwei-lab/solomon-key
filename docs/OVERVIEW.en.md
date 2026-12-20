# Solomon’s Key: Contract-first testing for AI-written code

[繁體中文 README](../README.md) · [MIT license](../LICENSE)

Solomon’s Key is a local Python CLI that tests AI-written implementations against executable acceptance criteria. A human approves a contract: plain-language rules, executable checks, input ranges, and expected examples. An AI can write the implementation; a non-AI judge checks its behavior with Hypothesis, saves counterexamples, and replays them on later attempts.

## Install

```sh
python3 -m pip install "solomon-key[all] @ git+https://github.com/shihchengwei-lab/solomon-key@v1.1.0"
solomon --version
```

This installs two commands: `solomon` (the same as `python3 solomon.py` below) and `solomon-mcp` (the MCP server). Python 3.12 or later is required. Drop `[all]` for the Python-only core; `[rust]` adds wasmtime for Rust mode and `[mcp]` adds the MCP server. The example contracts and the demo script live in the source tree, so clone the repository to run the demo. See [CHANGELOG.md](../CHANGELOG.md) for versions (in Chinese).

## Run the scripted demo

Use Python 3.12 and Bash (WSL on Windows). No model account or Rust toolchain is needed for this demo.

```sh
git clone https://github.com/shihchengwei-lab/solomon-key.git
cd solomon-key
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install .
bash run_demo.sh
```

The [offering example](../examples/offering/contract.py) divides an integer among a set of temples. One rule checks that the shares add back up to the original total. Other rules cover non-negative shares, balance, and where the remainder goes. The demo evaluates several prewritten attempts before accepting one; it is not a live model benchmark.

## What each tool does

| What you want to do | Where to start |
| --- | --- |
| Check a draft contract for missing rules | `solomon.py audit` (Caim) |
| Approve the checks and record the contract's fingerprint | `solomon.py seal` |
| Test a candidate implementation and record counterexamples | `solomon.py summon` (Vassago and the verdict pipeline) |
| Use any coding assistant or a human to supply candidate code | `solomon.py summon --medium inbox`; the CLI writes prompt files and reads answer files |
| Let Claude Code write the candidate code | `solomon.py summon --medium claude-cli`; see below |
| Let Claude Code check its own code against a sealed contract while it works | `solomon_mcp.py` MCP server; see below |
| Generate event sequences from a known finite-state model | `solomon.py plan` (Bathin); takes a JSON transition table, separately from function acceptance testing |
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

These contracts are acceptance criteria, not Design by Contract. They are checked from the outside before code is accepted, not as runtime pre- and post-conditions. Since v1.1.0, a stateful contract (`KIND = "machine"`) can test a sequence of operations and the state observed after each step. See the [stateful examples](../examples/README.md). Separately, for a finite-state model, `solomon.py plan` (Bathin) plans event sequences separately.

## The pipeline, step by step

1. **Draft:** write the contract yourself, or let Dantalion (`solomon.py interview`) draft one from a plain request. Dantalion asks at most one A/B question when two readings of the request disagree; answer it with `solomon.py choose`.
2. **Audit:** Caim (`solomon.py audit`) tries answers that look like plausible mistakes against your rules and reports any that slip through. A slipped answer usually means a missing rule.
3. **Seal:** you read the rules and examples and seal the contract (`solomon.py seal`). Only a person seals.
4. **Summon:** Marbas, the AI craftsman, sees only the rule text, the examples and why earlier attempts failed. It never sees the contract source, the checks, or any benchmark.
5. **Trial:** Andromalius checks the seal and scans the code for cheating. Vassago runs the examples, replays saved counterexamples, then runs Hypothesis property tests per rule. Orobas gives the verdict without any AI. The same contract and code always get the same verdict.
6. **Refine:** after a pass, Zagan tries to make the code shorter. The shorter version only replaces the passing one if it passes everything again. The passing version is saved before refinement starts.

Your runs are recorded next to the contract in `runs/<time>/`: each attempt, `log.json`, and `report.md`. The project’s [historical runs](../records/runs/) are separate from newly generated output.

## The modules

The tools are named after spirits from the *Ars Goetia*. The name is a label for a fixed job; the contract decides what the job is.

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

Counterexamples found by Vassago are saved in `counterexamples.json` next to the contract and replayed first on every later trial. Random tests use fixed seeds, so the same contract and the same code give the same result every time.

## How the tool improves its own modules

Some modules (Vassago's input generator, Caim's proposals, Andromalius's second scanner, Zagan, Bathin's Rust planner) were written or rewritten by an AI under sealed contracts that carry a fixed benchmark:

- Each benchmark has public cases and held-out cases. The craftsman is told which public cases it missed, never which held-out cases.
- In improve mode (`summon --base <current version>`), a new version must pass the contract and score higher than the current version on the public cases. A tie does not count.
- Old versions are kept in [`goetia/hunters/archive/`](../goetia/hunters/archive/); `python3 tools/score_file.py <contract> <file>` re-scores any version on any benchmark.
- Prompts are never weakened to force failures, and benchmarks are not changed to make a version pass. When a module reaches the top of its benchmark, a new contract is written and sealed by a person first.

See the [trial and archive index](TRIALS.md) for results and the [development history](HISTORY.md) for early rounds, including attempts that did not improve the tools.

## Rust mode

`--lang rust` asks the craftsman for Rust. Malphas compiles it to WebAssembly with no imports, and Vassago runs it inside an isolated runtime with fuel and memory limits, so cheats such as editing modules at runtime, opening files or reading the clock cannot be written. With rustup installed, run `bash tools/setup_rust.sh` once to add the wasm32 target and install `wasmtime`. Details: [RUST.md](RUST.md) (in Chinese).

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

`solomon_mcp.py` is an MCP server with three tools. Add it once:

```sh
claude mcp add solomon -- solomon-mcp --root /your/project
# from a source checkout instead: claude mcp add solomon -- python3 /full/path/solomon-key/solomon_mcp.py --root /your/project
```

- `describe`: show a contract's rules, examples and seal state.
- `judge`: check a Python implementation against a sealed contract (static cheating checks, examples, property tests per rule). Failures come back with counterexamples, which are also saved for replay.
- `audit`: Caim looks for missing rules in a draft contract.

There is no seal or unseal tool: only a person seals a contract, and `judge` refuses unsealed or modified contracts. Contracts that carry a benchmark (used to improve the tool's own modules) are refused by all three tools, so a client cannot probe hidden or held-out cases. Only contract files inside `--root` are loaded, because contracts are Python and get executed. The server does not hide files from Claude Code, which can already read your disk; it keeps the verdict deterministic and keeps the contract under human control. Python implementations only for now.

## Current limits

- Random testing is not proof. Passing a finite set of tests does not make code correct.
- Cheating checks are static, not a sandbox. They catch plain and common tricks, not a deliberate attack. Trials run in a separate process on temporary copies, with a 3 GB memory limit where the system supports it.
- Andromalius's second scanner was written by an AI and judges AI code, so the original hand-written checks still run alongside it; either one can block. Its fifth version no longer blocks the normal programs in its benchmark (30/30), but it tracks modules passed around as values less strictly, and there may be tricks outside the benchmark it misses.
- Where modules still fall short on their own benchmarks (held-out cases are hidden from the craftsman):
  - Bathin: 217/228. One missed fault needs all 12 steps to show, exactly the length of each sequence.
  - Caim: 18/19 with at most 20 proposals per answer; held-out 13/15.
  - Zagan: 24/24 public, held-out 10/12. The public cases are already full marks, so improving it needs a new contract first.
  - Vassago: 21/23 with only 20 inputs per rule; held-out 14/16.
- A function contract describes a single function; a bounded stateful contract checks a sequence of commands and queries. Neither proves the behavior of an entire system.
- The direct Claude Code mode is tested with a fake executable; a live signed-in round has not been run by the project.
- Contracts are Python files and are executed. Only seal contracts you have read.

## Records

Historical prompts and answers are indexed in [Records](../records/README.md). The top-level `inbox/` folder is ignored by git and is yours for running inbox mode.

## What has been measured

[The first Ragnarok run](https://github.com/shihchengwei-lab/solomon-key/blob/e0f37cd23d36e4ffe9895b74a0c2b284ef1962f4/arena/matches/2026-12-19/REPORT.md) compares test generators on four synthetic contracts under the same scoring budget: 63.3% versus 55.4% macro-average fault-family recall. The report includes the frozen versions, inputs, and per-task results. [The second run](https://github.com/shihchengwei-lab/solomon-key/blob/9e3788d7cac9fd27c123a19bb5b45561891840d2/arena/matches/2026-12-19-2/REPORT.md) is recorded separately. These runs compare generators on those tasks, not model intelligence, production reliability, or security coverage.

The [development history](HISTORY.md) explains why the tools are named after characters from the *Ars Goetia*, including how the winning state-aware generator became Bathin.
