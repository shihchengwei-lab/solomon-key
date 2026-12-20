"""Public positive workflow descriptions, not inputs extracted from verdict witnesses.

These precedence declarations are allowed inputs to the guided generator only.
Do not credit the guided finalist with an independent blind discovery.
"""
PRIOR = {
    "datasets": ("load_parquet_workers","shuffle","consume_prefix","save","restore","consume_suffix"),
    "felix": ("bind","stop","late_added","tracker_removed","destroy","inspect"),
    "pinot": ("upload_without_offset","queue_healthy_partition","repair","inspect_missing","inspect_healthy"),
    "iceberg_bounds": ("put_uniform_file","put_null_mixed_file","read_bounds","scan_nulls"),
    "datafusion": ("read_nullable_unique_key","project_away_prefix","sort_with_last_tiebreak","collect"),
    "iceberg_ack": ("send","commit","lose_reply","expire_window","observe"),
    "flink": ("retain_old_event","save_legacy_checkpoint","restore","same_timestamp_event","observe_ids"),
    "sympy_fixed_cases": ("load_known_valid_solution","load_known_invalid_solution","verify_substitution"),
}

# These actions are alternatives within the positive workflow, rather than
# mandatory prerequisite steps. They can be independently omitted.
OPTIONAL = {
    "datasets": ("load_parquet_workers","shuffle","consume_prefix"),
    "felix": ("bind","stop","late_added","tracker_removed"),
    "pinot": ("queue_healthy_partition","inspect_missing","inspect_healthy"),
    "iceberg_bounds": ("put_uniform_file","put_null_mixed_file"),
    "datafusion": (),
    "iceberg_ack": ("send",),
    "flink": (),
    "sympy_fixed_cases": ("load_known_valid_solution","load_known_invalid_solution"),
}
