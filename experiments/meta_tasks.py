"""Two new end-to-end tasks, loaded only after the meta-search selects a policy."""
from experiments.forge_tasks import Task

FRESH = (
    Task("returns-desk", ("new", "review", "repair", "complete", "rejected"), "ARCDXN", "new", {
        ("new", "A"): "review",
        ("review", "R"): "repair",
        ("review", "C"): "complete",
        ("review", "X"): "rejected",
        ("repair", "D"): "review",
        ("repair", "X"): "rejected",
        ("complete", "A"): "new",
    }, (("new", "A"), ("review", "R"), ("repair", "D"), ("review", "X"), ("repair", "R"))),
    Task("rehearsal-cues", ("idle", "armed", "playing", "paused", "fading", "finished"),
         "ASPFCRN", "idle", {
        ("idle", "A"): "armed",
        ("armed", "S"): "playing",
        ("armed", "C"): "idle",
        ("playing", "P"): "paused",
        ("paused", "S"): "playing",
        ("playing", "F"): "fading",
        ("paused", "C"): "fading",
        ("fading", "R"): "finished",
        ("finished", "A"): "armed",
    }, (("idle", "A"), ("armed", "S"), ("playing", "P"), ("paused", "S"),
        ("playing", "F"), ("fading", "P"), ("fading", "R"))),
)
