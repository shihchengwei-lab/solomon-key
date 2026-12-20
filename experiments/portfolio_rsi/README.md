# Portfolio RSI and Purson

This research directory holds the reduced portfolio cases, their frozen controls,
and the six rounds of Solomon testing its own planners. The default CLI does
not import these experiments.

- [Rounds 1–3](REPORT.md): full stateful models and the witness-retention check.
- [Rounds 4–6](ROUND-4-6.md): anonymous, workflow-guided and judge-assisted decks.
- `witness_keeper.py`: Purson, the Witness Keeper. Replays each original
  observation from the required starting state before accepting a shorter deck.
- `*.json`: frozen gates and recorded results for comparing the same runs.
  Keep these with the reports; do not overwrite them with unrelated runs.

The reports list the commands to reproduce each round from the repository
root with the pinned dependencies. The scores are for the recorded models,
not the upstream code or an independent benchmark.
