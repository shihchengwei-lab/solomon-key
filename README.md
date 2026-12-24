# Solomon's Key

**Solomon had seventy-two demons. You get the signet ring.**

![Berith grins and offers a replacement contract while your signet ring hovers over the sealed original.](docs/assets/berith-contract-7ec32896.webp)

> **“I fixed the code!”**<br>
> *“I also fixed your tests.”*<br>
> — Berith

**Seal the rules before the AI writes the code.** If the implementation fails its trial, the judge hands you a counterexample you can replay.

**Solomon's Key is a contract-first test harness for AI-written Python.** Keep acceptance rules in a separate, reviewed contract. The local judge runs deterministic property-based tests and returns a pass/fail verdict, replayable inputs, and a JSON report for CI. Judging does not require an AI account.

## The fifth plant, at step 25

The nursery accepts up to four plants. Each donation takes five steps, so the routine check stops at step 12 before it can catch the bug. Run the deep check to see what happens at step 25.

<p align="center">
  <img src="docs/assets/the-fifth-plant.webp" width="600" alt="The deep check catches Berith accepting a fifth plant. Save the 25 steps in counterexamples.json to replay the failure. After the fix, Berith rejects the fifth plant and both replay and deep testing pass.">
</p>

[Run the wrong → replay → fixed demo](docs/CI.md#see-a-wrong-candidate-fail-then-replay-and-fix-it) · [Add it to GitHub Actions](docs/CI.md#copy-the-gate-into-a-trusted-repository)

[![tests](https://github.com/shihchengwei-lab/solomon-key/actions/workflows/tests.yml/badge.svg)](https://github.com/shihchengwei-lab/solomon-key/actions/workflows/tests.yml) · [User guide](docs/GUIDE.md) · [Examples](examples/README.md) · [Changelog](CHANGELOG.md)

## Quick start

Install the latest tagged release with Python 3.12 or later:

```sh
python3 -m pip install "solomon-key @ git+https://github.com/shihchengwei-lab/solomon-key@v1.7.0"
solomon --version
```

Add `[mcp]` for the MCP server, `[rust]` for the optional Wasm runtime, or `[all]` for both. Rust mode also needs the Rust toolchain; see [setup](docs/RUST.md).

To see the full process without an AI account or Rust, clone the source and run the scripted demo in Bash (WSL on Windows):

```sh
git clone https://github.com/shihchengwei-lab/solomon-key.git
cd solomon-key
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install .
bash run_demo.sh
```

The demo copies the offering contract to a temporary directory, audits and seals it, then tests a series of prewritten implementations. You can see how a bad attempt fails and why the accepted one passes.

Use `solomon judge contract.py candidate.py` to check an existing Python implementation. Add `--deep` only for a stateful contract that declares a deeper model.

## Where to go next

| Goal | Start here |
| --- | --- |
| Write a function or stateful contract; run the CLI, inbox or Claude Code | [User guide](docs/GUIDE.md) |
| Check code inside Claude Code | [MCP setup](docs/GUIDE.md#check-code-from-inside-claude-code-mcp) |
| Run a sealed example or inspect a PR-derived case | [Examples](examples/README.md) |
| Check an existing candidate | [Judge and optional deep trial](docs/GUIDE.md#optional-deep-trial) |
| Try Rust/Wasm | [Rust mode](docs/RUST.md) |
| Try Orias on the fixed portfolio research cases | [Orias experiment](experiments/portfolio_corpus/ORIAS.md) (separate from the default CLI) |
| Reproduce a score or find an old run | [Trial index](docs/TRIALS.md) · [Records](records/README.md) |
| Work on the repository | [Maintenance tools](tools/README.md) |

Passing finite tests is not a proof of correctness. Python checks are not a security sandbox, and contracts are executable Python: only load ones you trust. Licensed under [MIT](LICENSE).
