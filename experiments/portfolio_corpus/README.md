# The sixty-record portfolio trial

This page records rounds 1–3. For the later [Orias admission and R4–R9 evidence](ORIAS.md), use the separate fixed-budget gate.

The [pinned manifest](manifest.json) contains the 60 records that the portfolio
marks directly confirmed or acted on, including observations that were accepted
without a code change. Checkout base: Solomon's Key v1.2.0, with the previous
three-case transfer study on the experimental branch.

## The corpus

| Disposition | Records |
| --- | ---: |
| New source-shaped local model and changed implementation | 35 |
| Prior regressions replayed | 15 |
| Correction/negative conclusion retained as a normal control (Felix) | 1 |
| Excluded, with reasons in the ledger | 9 |

The 35 new models expose 136 small input vectors. Every correct implementation
passed and every changed implementation both failed a distinguishing vector and
passed an unaffected vector. With the same 14-route, at-most-12-step budget and
12 random trials per rule, Solomon's combined judge distinguished all 35 on
all three recorded seeds. These are controlled local reductions drawn from known
evidence, not blind bug discoveries, not a count of distinct mechanisms, and not
upstream integration runs. Some of the accepted feedback was documentation or a
confirmed behavior, not an upstream defect. Felix's initial leak claim is not
counted as a defect. Of the nine exclusions, seven are outside benign functional
replay, one is DuckDB (portfolio/testing scope), and one is behavior explicitly
outside the supported contract.

## Three rounds: look where the representation changes

The stateful transfer trial is separate. It scores whether a route deck triggers
a particular frozen fault in a given seed, without borrowing hits from unrelated
random trials. Each side has the same 14 routes of at most 12 steps. The candidate
does not inspect the faults, expected outcomes or known witnesses while building
a deck. It does receive the declared phase names and, in later rounds, allowed
intermediate actions or repeat timing from the contract author.

| Board and principal fault | v2 | Phase only | With intermediate actions | With explicit repeats |
| --- | ---: | ---: | ---: | ---: |
| Temporal training: positional resume | 1/6 | 6/6 | 6/6 | 6/6 |
| Flink: restored overload | 3/6 | 6/6 | 6/6 | 6/6 |
| Iceberg: original identity after compound rename | 0/6 | 0/6 | 3/6 | 3/6 |
| Prometheus: retained historical read boundary | 2/6 | 2/6 | 5/6 | 5/6 |
| Motion inventory: stale generation | 2/6 | — | 6/6 | 6/6 |
| Pulsar in-memory clear: doubled publication, synthetic | 0/6 | — | 0/6 | 6/6 |
| Prometheus: repeated delivery, synthetic | 0/6 | 0/6 | 0/6 | 4/6 |

The first adapter was designed on Temporal before the three separately authored
state machines were scored. Round two learned from the rename and reader misses,
then was frozen before the inventory/clear fixtures were scored. The last round's
repeat hints were selected after seeing gaps, so its gains are exploratory and
not fresh transfer evidence. The initial Flink synthetic stale-slot control also
improved 2/6 to 6/6. Both source-shaped Pulsar clear controls were already 6/6.
The raw snapshots retain every separate outcome. Across the recorded model/seed
pairs and round-to-round comparisons, no prior planner hit was lost, no correct
route was rejected, and decks with no phase declaration remained identical.

## Candidate pillar: Orias, the form-changer

[Goetia §59](https://www.gutenberg.org/cache/epub/72679/pg72679-images.html)
describes Orias as changing forms. The role proposed here is narrower: give
Vassago a test in which a captured thing changes representation before it is
looked up again. Check it still refers to the original identity or explicitly
rejects a stale reference. Bathin handles general state planning; Purson verifies
retention of known evidence; Orias would deliberately place the change *between*
capture and use. At the end of round three this was a provisional name, not a registered
runtime pillar. The Iceberg and reader misses are still real. Same-request repeats
are recorded separately; repeated delivery is not the same problem as a renamed
object.

## Reproduce

From the repository root after installing the pinned Python dependencies:

```sh
python experiments/portfolio_corpus/run_corpus.py
python experiments/portfolio_corpus/run_boundaries.py
python experiments/portfolio_corpus/run_boundaries.py --neighborhood
python experiments/portfolio_corpus/run_boundaries.py --neighborhood --new-holdouts
python experiments/portfolio_corpus/run_boundaries.py --repeat
python experiments/portfolio_corpus/run_boundaries.py --repeat --new-holdouts
```
