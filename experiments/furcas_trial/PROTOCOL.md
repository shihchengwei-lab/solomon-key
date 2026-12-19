# Furcas: trial protocol

- Incumbent: Bathin Python v1 at `30b60b78f5da2549c506456007a50803cb6de85b`. Challenger: same deck and same engine, at most four of the fourteen slots replaced.
- Each deck has 14 traces, at most 12 events each. Seeds: 389, 457, 509. Score after each event; renamed correct controls must have no differences.
- The reading-room case from the first Ragnarok is development material. Two previously unseen ordinary functional workflows, each with five error families, are scored as holdouts. The fixture author and challenger implementer work separately.
- Promotion requires at least one new (workflow, error family) not found by the incumbent under any seed, no lost incumbent (workflow, family, seed) hits, and zero incorrect control failures. Higher aggregate score alone does not promote the challenger.
- Holdout fixture module frozen 2026-12-19 20:07:43 UTC, SHA-256 `ccec068eaca8d0acfe2051eb09c708c8535bdf43cdaa9bc240bb4757a38d4e90`. Only the digest is recorded before scoring. The Python engine is explicit; results do not establish performance for Rust/Wasm.
