# Portfolio transfer: a checkpoint may survive its reader

Three new [source-shaped cases](FIXTURES.md) on Solomon's Key v1.2.0. Each seed
was given 14 routes of at most 12 steps, with 12 random trials per rule in the
combined lane. The frozen direct witnesses are not supplied to either planner.

| Model | Random checks + v2 planner | v2 planner alone | With a declared reader-mode switch |
| --- | ---: | ---: | ---: |
| Temporal: position without identity | 3/3 seeds | 1/3 | 3/3 |
| Local queue handoff: forgotten wakeup | 3/3 | 3/3 | same deck |
| Spark: calendar alias | 3/3 | 3/3 | same deck |
| Spark: synthetic fraction truncation | 3/3 | 3/3 | same deck |

Solomon's combined judge caught the three source-shaped faults and one synthetic
control on all three original seeds. Planner-only scoring revealed that the
Temporal hit on two of those seeds came from the random checks. The guided
adapter covers a change in the declared reader mode while a checkpoint is
pending. It spends four slots, using public operation roles and existing input
values. It does not read judge results or the faulty implementation.

Across 12 seeds on the **same models**, the original planner alone caught the
Temporal failure on 3/12; the guided adapter caught it on 12/12. No earlier
seed-level detection was lost, every correct control passed, and the other two
decks were byte-for-byte equivalent as replay inputs. This is repeatability
across seeds, not evidence of transfer to an independently authored workload.

## Contract audit: success can be missing, not just wrong

The first Temporal rule tested completeness only if a resume returned a result.
A deliberately silent implementation could discard a pending checkpoint and
return no result, so the rule never checked it. A second trace-level rule pairs
each pending checkpoint with a completed retry, while preserving the normal
no-op when there is no pending checkpoint. The new guard rejects the silent
drop, still rejects the position-only resume, and accepts the correct replay
followed by an empty retry. This separate audit is not included in the score
above and is not an upstream Temporal finding.

## Reproduce

Run from the repository root with the project's pinned dependencies:

```sh
python experiments/portfolio_transfer/compare.py
python experiments/portfolio_transfer/audit_oracle.py
```

The default engine and release remain unchanged. Before proposing promotion,
test the declared checkpoint boundary on a fresh workflow with a different
checkpoint representation, not on another seed of this same fixture.
