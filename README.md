# Solomon's Key

**Solomon had seventy-two demons. You get the signet ring.**

![Berith grins and offers a replacement contract while your signet ring hovers over the sealed original.](docs/assets/berith-contract-7ec32896.webp)

> **“I fixed the code!”**<br>
> *“I also fixed your tests.”*<br>
> — Berith

**Seal the rules before the AI writes the code.** If the implementation fails its trial, the judge hands you a counterexample you can replay.

**Solomon's Key is a contract-first test harness for AI-written Python.** Keep acceptance rules in a separate, reviewed contract. The local judge runs deterministic property-based tests and returns a pass/fail verdict, replayable inputs, and a JSON report for CI. Judging does not require an AI account.

## It Works!

<p align="center">
  <img src="docs/assets/it-works.webp" width="600" alt="Marbas builds a calculator that always returns 2. Vassago finds a sum it gets wrong, and Orobas asks Marbas to try that sum again after the fix.">
</p>

**One example can pass by accident. Keep the rule. Replay the mistake.**

<details>
<summary>Read the six-panel comic as text</summary>

1. Solomon seals the rule **Add two numbers** with one example, **1 + 1 = 2**. “Build me a calculator that adds.” Marbas salutes.
2. The calculator shows **1 + 1 = 2**. “It works!” Marbas and his clockwork lion beam.
3. Vassago tries **1 + 2**. The display still reads **2**. The lion’s ears droop.
4. Inside the calculator, every wire leads to a single **2**. Vassago asks, “What do the other buttons do?” Marbas shrugs. “They click.”
5. Orobas hands back the failed example, **1 + 2 = 2**. “Try this one again.” Marbas gets out his screwdriver.
6. This time the display reads **1 + 2 = 3**. Vassago says, “Good. Now try 2 + 2.” Marbas throws up a hand. “Wait.”

</details>

[Advanced tutorial: The Fifth Plant](docs/CI.md#the-fifth-plant) · [Add it to GitHub Actions](docs/CI.md#copy-the-gate-into-a-trusted-repository)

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
