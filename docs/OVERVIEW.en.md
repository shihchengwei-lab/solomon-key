# Solomon’s Key: Contract-first testing for AI-written code

[繁體中文 README](../README.md) · [MIT license](../LICENSE)

Solomon’s Key is a local Python CLI that tests AI-written implementations against executable acceptance criteria. A human approves a contract: plain-language rules, executable checks, input ranges, and expected examples. An AI can write the implementation; a non-AI judge checks its behavior with Hypothesis, saves counterexamples, and replays them on later attempts.

## Run the scripted demo

Use Python 3.12 and Bash (WSL on Windows). No model account or Rust toolchain is needed for this demo.

```sh
git clone https://github.com/shihchengwei-lab/solomon-key.git
cd solomon-key
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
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

Run the project's tests with `python3 -m pip install pytest` and `python3 -m pytest -q`. GitHub Actions runs them on every push and pull request (Python 3.12 and 3.13, plus a job with Rust and the wasm32 target).

## Check code from inside Claude Code (MCP)

`solomon_mcp.py` is an MCP server with three tools. Add it once:

```sh
claude mcp add solomon -- python3 /full/path/solomon-key/solomon_mcp.py --root /your/project
```

- `describe`: show a contract's rules, examples and seal state.
- `judge`: check a Python implementation against a sealed contract (static cheating checks, examples, property tests per rule). Failures come back with counterexamples, which are also saved for replay.
- `audit`: Caim looks for missing rules in a draft contract.

There is no seal or unseal tool: only a person seals a contract, and `judge` refuses unsealed or modified contracts. Contracts that carry a benchmark (used to improve the tool's own modules) are refused by all three tools, so a client cannot probe hidden or held-out cases. Only contract files inside `--root` are loaded, because contracts are Python and get executed. The server does not hide files from Claude Code, which can already read your disk; it keeps the verdict deterministic and keeps the contract under human control. Python implementations only for now.

## What has been measured

[The first Ragnarok run](https://github.com/shihchengwei-lab/solomon-key/blob/e0f37cd23d36e4ffe9895b74a0c2b284ef1962f4/arena/matches/2026-12-19/REPORT.md) compares test generators on four synthetic contracts under the same scoring budget: 63.3% versus 55.4% macro-average fault-family recall. The report includes the frozen versions, inputs, and per-task results. [The second run](https://github.com/shihchengwei-lab/solomon-key/blob/9e3788d7cac9fd27c123a19bb5b45561891840d2/arena/matches/2026-12-19-2/REPORT.md) is recorded separately. These runs compare generators on those tasks, not model intelligence, production reliability, or security coverage.

The [development history](HISTORY.md) explains why the tools are named after characters from the *Ars Goetia*, including how the winning state-aware generator became Bathin.
