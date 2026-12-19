# Actor-aware trial protocol

Baseline: Bathin's Python engine at `8c53d21023e8ed0b3a16473d006a03d6f73fdca3`. Compare with a planner that can use actor and action labels on the same underlying public finite-state model. Both arms see per-actor ownership in the state and in the test oracle. Both are limited to fourteen sequences, up to twelve events per sequence, 120 seconds per deck. Each stateful trace is evaluated after each event against the same independent judge and a correct renamed control.

The reading room is public development material. Its same-count example tests information loss in aggregate observation separately from the A/B planner comparison. The two new workflows, each with five functional error families, use three common seeds: 6101, 6221, 6343.

- Fixture module frozen 2026-12-19 21:28:25 UTC, SHA-256 `083c9e24e9c51e88cf52b007314fc17c0a304897d86bb316654111ef321e911d`.
- Descriptive action metadata frozen 2026-12-19 21:28:36 UTC, SHA-256 `4f367f509a808164ee65ccbabf458bfb1f241789e8f4c44d96686891ef33edbd`.
- Model board SHA-256 `e4cc9b7722b027d0c92b04ac8c03aa34bb9d0c309eb018f6effbd5a516d78a21`; cases `d3283d09c693b7de48c6b08d6a2c79620fc43b72ee2b50e9048fb54bcaf66536`.
- Report new error families, added or lost hits at (workflow, family, seed), and controls. This trial is synthetic, serial, and not a production release or a proof of coverage.
