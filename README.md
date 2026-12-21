# Solomon's Key

**A contract-first test harness for AI-written code.** You define the rules, examples, and inputs. The AI writes an implementation. A deterministic judge runs property-based tests and returns counterexamples you can replay.

[![tests](https://github.com/shihchengwei-lab/solomon-key/actions/workflows/tests.yml/badge.svg)](https://github.com/shihchengwei-lab/solomon-key/actions/workflows/tests.yml) · [User guide](docs/GUIDE.md) · [Examples](examples/README.md) · [Changelog](CHANGELOG.md)

![A signet ring seals a contract while a spirit offers a second sheet from the triangle.](docs/assets/sealing-the-contract-ring-a585961d.webp)

## Quick start

Install the latest tagged release with Python 3.12 or later:

```sh
python3 -m pip install "solomon-key @ git+https://github.com/shihchengwei-lab/solomon-key@v1.3.0"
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

On the current source branch, use `solomon judge contract.py candidate.py` to check an existing Python implementation. Add `--deep` only for a stateful contract that declares a deeper model. This command is not in the `v1.3.0` install above.

## Where to go next

| Goal | Start here |
| --- | --- |
| Write a function or stateful contract; run the CLI, inbox or Claude Code | [User guide](docs/GUIDE.md) |
| Check code inside Claude Code | [MCP setup](docs/GUIDE.md#check-code-from-inside-claude-code-mcp) |
| Run a sealed example or inspect a PR-derived case | [Examples](examples/README.md) |
| Check an existing candidate from the current source branch | [Judge and optional deep trial](docs/GUIDE.md#optional-deep-trial) |
| Try Rust/Wasm | [Rust mode](docs/RUST.md) |
| Try Orias on the fixed portfolio research cases | [Orias experiment](experiments/portfolio_corpus/ORIAS.md) (separate from the default CLI) |
| Reproduce a score or find an old run | [Trial index](docs/TRIALS.md) · [Records](records/README.md) |
| Work on the repository | [Maintenance tools](tools/README.md) |

Passing finite tests is not a proof of correctness. Python checks are not a security sandbox, and contracts are executable Python: only load ones you trust. Licensed under [MIT](LICENSE).
