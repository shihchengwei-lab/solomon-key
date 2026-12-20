# Kafka remote-index cache lifecycle

This [sealed Python contract](contract.py) models [Kafka PR #24292](https://github.com/apache/kafka/pull/24292), KAFKA-21569. It checks the Python model, not Kafka's Java implementation. The two upstream-inspired cases concern starting the cleaner after restore and leaving an evicted entry unclosed when restore fails. Restore failure and shutdown are explicit commands so generated sequences can cover the transitions after them.

In the original generator-v1 trial (200 trials per rule, seeds 0, 1, and 2), example checks caught all 15 fault variants across all seeds and accepted both correct controls. Without examples, eight of nine public variants were caught across all three seeds, including both upstream-inspired cases; the ninth was caught on one seed. Five of six held-out variants were caught; the remaining variant was missed across all three seeds.

See the [framed contract](../index_cache_framed/contract.py) or the [generator-v2 comparison](../../docs/TRIALS.md).
