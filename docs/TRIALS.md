# Trials and archives

These are measurements on named fixtures with fixed budgets, not estimates of production correctness. The [experiment records](../records/README.md) keep the source material; [early development notes](HISTORY.md) are historical.

| Trial | Result and source |
| --- | --- |
| Ragnarok A/B | [First run](https://github.com/shihchengwei-lab/solomon-key/blob/e0f37cd23d36e4ffe9895b74a0c2b284ef1962f4/arena/matches/2026-12-19/REPORT.md): 63.3% vs 55.4% macro-average fault-family recall on four synthetic contracts. [Second run](https://github.com/shihchengwei-lab/solomon-key/blob/9e3788d7cac9fd27c123a19bb5b45561891840d2/arena/matches/2026-12-19-2/REPORT.md) is separate. |
| Furcas | [Round 7](https://github.com/shihchengwei-lab/solomon-key/blob/18b1e021ef473d79286ab2de7adbb335f646b0f3/experiments/furcas_trial/REPORT-R7.md): 33/45 → 35/45 under 14 sequences of at most 12 steps; one new fault family and no losses. |
| Multi-actor sequence generation | [Final archived report](https://github.com/shihchengwei-lab/solomon-key/blob/c0147408b48789c80b5bc48275fb6463f3c3b61c/experiments/actor_fuzzing/REPORT-FIXED-SUFFIX.md): no candidate met both the score and retention gates within the 14-sequence budget. |
| Stateful generator v1 | On the Devotion hard set at 200 trials per rule, public 6/10 → 9/10 and held-out 4/8 → 7/8. See [the benchmark](../examples/vassago_machine/contract.py). |
| Stateful generator v2 (default engine) | On the [fourth benchmark](../examples/vassago_machine4/contract.py), without example checks: Kafka public 8/9 → 9/9, HBase public unchanged at 8/9, combined held-out 17/24 → 18/24. Eight improvement attempts on the preceding HBase benchmark had failed to clear the gate. |
| Portfolio RSI | [Six-round trial and reproduction guide](../experiments/portfolio_rsi/README.md): 32/32 on three full models; workflow guidance 14/15 and known replay 15/15 on the separate event-card set. Purson checks retention of known witnesses. |
| Portfolio transfer | [Three-case transfer study](../experiments/portfolio_transfer/REPORT.md): separate planner hits from random checks; exercise checkpoint identity with Temporal, queue liveness and UTC conversion. |
| Sixty-record corpus and Orias | [Corpus ledger and rounds 1–3](../experiments/portfolio_corpus/README.md) · [Orias, rounds 4–9](../experiments/portfolio_corpus/ORIAS.md). Fixed budget: 14 routes, at most 12 steps. Core gate: 1,024/1,024 seed-by-fault observations. Optimizer gate: 256/256, counted separately. |
| Optional deep trial | The [nursery contract](../examples/deep_trial/contract.py) reaches the fifth-donation boundary at step 25, beyond its normal 12-step limit. [CLI regression tests](../tests/test_deep_trial.py) check verdicts, budgets and replay isolation. This is a reduced fixture, not a production estimate. |
| Trusted frames | [Devotion frame experiment](../examples/devotion/frame/README.md): 29 of 38 seeded faults were outside what the hook interface could express. See [first frame trial records](../records/frame_round1/README.md) for the next design and its checks. |

The [previous trial ledger](https://github.com/shihchengwei-lab/solomon-key/blob/2c723870c04af5665f57e4568acd44faf1acab84/docs/TRIALS.md) keeps the full chronology, exact per-round scores, and sealing provenance in their original language. For the actual output, find its report under [historical runs](../records/runs/).
