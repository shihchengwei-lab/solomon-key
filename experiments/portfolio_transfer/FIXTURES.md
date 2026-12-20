# Portfolio transfer: frozen fixtures

Three source-shaped local reductions, no live services or upstream integration tests.

- [Temporal #13420](https://github.com/temporalio/temporal/pull/13420): a retry reporting success must cover every page identity after a reader changes the order. Replays are allowed. No table, routing service or running cluster is involved.
- [Dify #46310](https://github.com/langgenius/dify/pull/46310): a local in-memory queue must have a worker for pending work once its scheduler settles. This is solely a liveness assertion for an abstract queue.
- [Spark #60810](https://github.com/apache/spark/pull/60810): converting a UTC literal must preserve its epoch microseconds, including during the Gregorian cutover. Fraction truncation is a synthetic near-neighbor, not an additional upstream finding.

The date oracle uses datetime subtraction, while the local sample implementation computes calendar ordinals.
The direct witnesses verify the fixtures independently of the generated decks. They are never included in the anonymous planner's inputs.
