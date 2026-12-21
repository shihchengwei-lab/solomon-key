# Examples and benchmarks

| What to try | Starting point |
| --- | --- |
| A function contract with rules and examples | [Offering allocation](offering/contract.py), used by [the scripted demo](../run_demo.sh) |
| A stateful contract | [Incense stages](incense_stage/contract.py) (unsealed illustration) or [Devotion stages](devotion/contract.py) (sealed) |
| Check a boundary past the normal sequence limit | [Nursery contract](deep_trial/contract.py) and [candidate](deep_trial/answer_1.py); the [current source guide](../docs/GUIDE.md#optional-deep-trial) shows `judge --deep`. |
| A trusted frame with small implementation hooks | [Devotion frame](devotion_framed/contract.py) and [single-hook variant](devotion_reached/contract.py) |
| Regressions adapted from upstream PRs | [HBase block cache](block_cache/README.md) and [Kafka index cache](index_cache/README.md), Python models on `main` |
| A benchmark for the sequence generator itself | [Fourth stateful-generator benchmark](vassago_machine4/contract.py) and [results](../docs/TRIALS.md), on `main` |

Copy an example into your own directory before editing it. Keep benchmark fixtures beside the contracts that use them. [Historical runs](../records/runs/) are separate from the new `runs/` output produced by your invocation.
