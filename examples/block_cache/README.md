# HBase block-cache size accounting

This [sealed Python contract](contract.py) models [HBase PR #8939](https://github.com/apache/hbase/pull/8939), HBASE-30584. It checks the model, not HBase's Java implementation. The two upstream-inspired fixtures cover failing to subtract a replaced block and charging an eviction against the stale block that was present when its key was selected. The `drop` command lets a generated sequence remove the selected block before eviction.

In the original generator-v1 trial (200 trials per rule, seeds 0, 1, and 2), example checks caught all 15 fault variants across all seeds and accepted both correct controls. Without the examples, six of nine public variants were caught across all seeds, and three missed one seed each; all six held-out variants were caught across all three seeds.

The [framed contract](../block_cache_framed/contract.py) keeps block identity, ordering, and size accounting in the frame. The candidate supplies the capacity decision and picks a victim. In the original design review only the capacity boundary and victim order remained directly expressible as the surveyed faults; those two were tested, the remaining thirteen were classified by inspection.
