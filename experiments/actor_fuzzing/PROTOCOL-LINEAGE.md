# Actor trial, round two: resource lineage

Keep the same fixed Python Bathin engine and the first-round actor planner. Compare both against a third planner that can use the actor, action, and exact resource labels. Same public state observations and oracle; 14 traces of at most 12 events, at most four routes replaced by each challenger, real reference transitions preserved. A new simulator is not part of the change.

Two independently written synthetic workflows, five error families and one correct renamed control each, with seeds 6521, 6653, 6869. Include direct and delayed observation errors. Publish all hits by workflow/family/seed, including losses.

- Fixtures frozen 2026-12-19 21:35:39 UTC
- Fixture SHA-256 `ed32edd392551843a8f8bf3fc18f4ad99c11405dc06cb488dde0cab82f761e1d`
- Board SHA-256 `4b480af145062457e6a99bedf351fc1228e5ce24151de3a154ccd1b2479e5df7`
- Error cases SHA-256 `773a1d8d49eb2fec65b5cc0265cd75296d9313665b4260bceed337aec1b4ac39`
