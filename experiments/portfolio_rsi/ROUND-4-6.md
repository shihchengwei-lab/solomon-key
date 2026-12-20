# The continuation: orders, routes, and verdicts

After these rounds, the experimental witness role was formally named **Purson, the Witness Keeper**. The name is recorded here; its implementation remains part of this experiment. The next trial separated three types of evidence: finding an event order unaided, using information the contract author can actually supply, and having the judge certify that the chosen deck still catches what the old deck caught.

## Results

Eight existing event cards, 15 fault controls, seeds 0/1/2, and the unchanged budget of 14 routes of at most 12 operations with 12 random trials per rule. A family counts only if it is caught on all three seeds.

| Round | Information available | Existing cards, caught on all seeds | Lost prior seed-level detections |
| --- | --- | ---: | ---: |
| Existing covering planner | Anonymous event alphabet | 7/15 | — |
| 4: anonymous alternative | Anonymous event alphabet | 8/15 | 0 |
| 4: guided, either width | Public event order and optional stages, no verdicts | 14/15 | 0 |
| 5: certified deck | Guided variants and verdict feedback from the frozen fault controls | 15/15 | 0 |

The anonymous round newly found the DataFusion projection/tie-break order. The guided round left only the second Iceberg lost-reply observation unresolved. Merely including the shorter observation inside a longer route exercised the longer terminal instead. The certified round searched valid variants, had Solomon's judge score their observed coverage, and selected a set of traces that preserved the incumbent detections. It used at most two selected traces per seed and card, the longest containing 12 events; final decks retained the same 14-route allowance. This is known regression control, **not** 15/15 blind discovery.

## Forward check

The fixed round-4 methods were also applied to two later, separately specified reductions: [Prometheus #20585](https://github.com/prometheus/prometheus/pull/20585) (a rejected evaluation must preserve the original alert firing time) and [Concordia #492](https://github.com/google-deepmind/concordia/pull/492) (a rejected restore must preserve both state and the next visible action). The old deck caught 2/3 controls on all seeds; both the anonymous alternative and the guided alternative caught 3/3. The round-5 compiler certified all 18 controls across the ten cards. These are source-derived models authored in the same experiment, not independent or upstream test reruns.

## Reproduce

From the repository root with the pinned Hypothesis installed:

```sh
python experiments/portfolio_rsi/round4.py
python experiments/portfolio_rsi/round5.py
python experiments/portfolio_rsi/round6.py
```

The three result files preserve individual seed outcomes. The earlier 32/32 full stateful model result is a separate lane; neither denominator represents general software correctness.
