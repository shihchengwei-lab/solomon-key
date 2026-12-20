# The portfolio trial: the signet, the judge, and the witnesses

The signet fixed the rules. Vassago could change how it searched, not what counted as a failure. When a shorter trace disappeared inside a longer one, Purson learned the hard part: appearing in the transcript is not the same as surviving the change in state.

## Scope

The public portfolio's 11 featured functional case families were covered: two existing Solomon contracts (HBase and Kafka), the new Hudi model, and eight event cards (Datasets, Felix, Pinot, Iceberg footer statistics, DataFusion, Iceberg lost reply, Flink, and fixed SymPy acceptance examples). Paimon and a fuller Iceberg footer model supply additional stateful test beds. The cards are deliberately small modeled traces. Their scores do **not** validate the upstream software, the full portfolio corpus, or arbitrary inputs. Felix distinguishes the withdrawn early-event argument from the distinct, upstream-confirmed instance-destruction issue. Datasets records the distinction between a demonstrated resume crash and an unresolved replay claim. The SymPy card only verifies fixed expected responses; it neither searches for nor computes roots.

Pinned main for the experiment: 394bf9f8e6e15b458b0ca3e67baf02d2587034a7. Original stateful exam frozen in 99b7646, then sealed by Haru under the maintainer's delegated authorization. The examiner compares 14 plans of at most 12 operations, 12 random trials per rule, seeds 0/1/2, no examples for the new models. A fault family counts only if all three seeds detect it. No prior per-seed detection may be lost; correct controls must pass.

## Search with no known witness

| Round | Result | Decision |
| --- | --- | --- |
| A: preserve prefixes and extend | Hudi 10/12, Paimon 9/12, no new complete family | Reject |
| B: structured probes with two replacements | Hudi 10/12; Paimon 9→11/12; no losses | Training gate not met |
| C: short contrast traces | Hudi 10→11/12, but one pre-existing Paimon seed lost its detection | Reject |
| D: combine short list contrasts with map probes | Hudi 10→11/12; Paimon 9→11/12; zero per-seed losses and no correct control rejected | Accepted experimental finalist by Solomon's Vassago runner; two structural rules passed |
| Forward transfer | Iceberg footer model authored after D was frozen: 7→8/8, zero losses | Positive transfer on one additional model, not proof of generalization |
| Second forward round | Paimon 11→12/12; Hudi 11/12 unchanged; Iceberg 8/8 unchanged; no lost detections | Retain the new empty-state probe in experiments |
| Third forward round | Expanded Hudi 11→12/12; original Hudi retained all reachable hits, and Paimon and Iceberg decks stayed identical to round 2 | Three full stateful models now 32/32 across all three seeds on the measured pools |
| Event cards | Existing planner 5/15; covering different event orders 7/15, no per-seed losses | Improvement, not closure for unaided generation |

D's output decks were also exactly equal to the incumbent on Devotion, HBase and Kafka at the existing 20-step cap, both 14 and 200 plans, three seeds. D was selected after exploratory Hudi/Paimon results; Paimon is not blind evidence for D. The later Iceberg transfer was authored after candidate code freeze, by the same investigator. Treat all results as exploratory, not independent verification.

## Known behavior lane

**Purson, the Witness Keeper**, packs reviewed traces and replays every original observation against the good and incorrect control before accepting a pack. On the catalog-ack card, the short route initially disappeared inside a longer route, which reached a more specific terminal and stopped testing the short route's distinct observation. Checking sequence containment alone missed it. The keeper restored a separate fresh-state run, and all **15/15** reviewed card observations survived packing; the largest card uses 2 of 14 routes and no route exceeds 7 of 12 steps. This is replay coverage using known evidence and is not part of the unaided 7/15 score. Vassago searches for counterexamples; Orobas decides what passes or fails; Purson verifies that rearranging or shortening the deck preserves each already observed failure from the required starting state.

The Hudi cross-tenant control could not trigger inside the original pool: it did not contain the same nullable composite value for two tenants in one partition. A new direct control discriminates it after adding exactly that input. The original sealed exam was not changed; a separate expanded round measures the added dimension. The third-round planner covers different one-field changes from clean initial states and fixed the remaining expanded-pack miss (cross-partition collision under global indexing). The direct search also produced replayable witnesses for all 23 other Hudi/Paimon faults within four operations. Neither claiming a win on the unreachable case nor changing the original denominator is warranted.

## Closeout

For the finite portfolio shortlist, every modeled case has a deterministic check or an existing sealed regression. All 32 mutants across the three fully modeled contracts were caught on all three seeds after the third round. On the eight thinner event cards, all 15 observations have reviewed deterministic witnesses; unguided order generation still finds only 7/15 across three seeds. That is the boundary between controlled regressions and generating unfamiliar behavior unaided. This is the first three rounds; see [rounds 4–6](ROUND-4-6.md) for the later results. The planners and witness checker are research tools; these reductions do not justify an upstream correctness guarantee.

## Reproduce

With Solomon's pinned Hypothesis dependency installed, run from the repository root:

```sh
python experiments/portfolio_rsi/witnesses.py
python experiments/portfolio_rsi/witness_keeper.py
python experiments/portfolio_rsi/minimum.py
python experiments/portfolio_rsi/card_rsi.py
python experiments/portfolio_rsi/transfer.py
python experiments/portfolio_rsi/round2.py
python experiments/portfolio_rsi/round3.py
```

For the original candidate gate, call `goetia.vassago.trial("experiments/portfolio_rsi/exam.py", "experiments/portfolio_rsi/candidate_d.py", trials=30, timeout=450)` and inspect the rule and benchmark verdicts. Recorded JSON preserves per-seed outcomes. Seventeen targeted project tests also passed. No production planner change was made.
