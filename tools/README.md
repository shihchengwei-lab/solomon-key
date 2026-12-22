# Maintenance tools

For normal use, start with the [user guide](../docs/GUIDE.md). These are development tools:

| Tool | Purpose |
| --- | --- |
| [score_bench.py](score_bench.py) | Score a directory against a sealed contract; count caught faults and false positives. |
| [score_file.py](score_file.py) | Run one candidate under a sealed contract and report its rule results or benchmark score. |
| [score_old.py](score_old.py) | Historical comparison script; it does not automatically restore the original judge. |
| [setup_rust.sh](setup_rust.sh) | Prepare [Rust/Wasm mode](../docs/RUST.md). |
| [check_changelog.py](check_changelog.py) | Fail when shipped code changes between two commits without a changelog entry; used in [CI](../.github/workflows/tests.yml). |
| [smoke_installed.sh](smoke_installed.sh) | Exercise the installed CLI outside the checkout; used in [CI](../.github/workflows/tests.yml). |

Use the exact versions, inputs and budget referenced in the [trial index](../docs/TRIALS.md) when reproducing historical scores. Before v1.6.0 the inputs also depended on running from a source checkout, so a score recorded then is reproduced from a checkout of that version, not from an installed copy.

Maintain user-facing docs in English. Update the canonical guide rather than creating a parallel translation. Keep historical reports and sealed inputs in their original language.
