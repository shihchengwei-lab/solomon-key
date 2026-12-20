"""Public portfolio acceptance cards: finite behavioral reductions, no upstream executions.

A route is a checkpoint trace with a required suffix and its observable value.
Replaying the shortest complete route proves the fixture can distinguish its bad control.
For a real lift, the same route must be generated rather than handed to the judge.
"""
from hypothesis import strategies as st
from types import SimpleNamespace

# Ordered public scenarios and independently specified incorrect observations.
# No URLs are consulted when replaying.
CASES = {
    "datasets": {
      "source":"https://github.com/huggingface/datasets/pull/9351",
      "events":["load_parquet_workers","shuffle","consume_prefix","save","restore","consume_suffix"],
      "facts":[[["load_parquet_workers","shuffle","consume_prefix","save","restore"],"resume_without_crash","index_error"],
               [["save","restore","consume_suffix"],"record_ids_observed_for_comparison","assume_no_replay"]],
    },
    "felix": {
      "source":"https://github.com/apache/felix-dev/pull/606",
      "events":["bind","stop","late_added","tracker_removed","destroy","inspect"],
      "facts":[[["stop","late_added","tracker_removed"],"release_once_on_remove","leaked"],
               [["stop","late_added"],"not_yet_verdict","leaked"],
               [["bind","destroy","inspect"],"no_retained_binding","retained"]],
    },
    "pinot": {
      "source":"https://github.com/apache/pinot/pull/20399",
      "events":["upload_without_offset","queue_healthy_partition","repair","inspect_missing","inspect_healthy"],
      "facts":[[["upload_without_offset","queue_healthy_partition","repair","inspect_healthy"],"healthy_resumed","global_failure"],
               [["upload_without_offset","repair","inspect_missing"],"missing_partition_paused","restart_from_guessed_offset"]],
    },
    "iceberg_bounds": {
      "source":"https://github.com/apache/iceberg-go/pull/2729",
      "events":["put_uniform_file","put_null_mixed_file","read_bounds","scan_nulls"],
      "facts":[[["put_uniform_file","read_bounds","scan_nulls"],"no_matching_row","one_matching_row"],
               [["put_null_mixed_file","read_bounds","scan_nulls"],"one_matching_row_or_explicit_rejection","silent_zero_rows"]],
    },
    "datafusion": {
      "source":"https://github.com/apache/datafusion/pull/27597",
      "events":["read_nullable_unique_key","project_away_prefix","sort_with_last_tiebreak","collect"],
      "facts":[[["read_nullable_unique_key","project_away_prefix","sort_with_last_tiebreak","collect"],"1,2","2,1"]],
    },
    "iceberg_ack": {
      "source":"https://github.com/apache/iceberg-go/pull/2679",
      "events":["send","commit","lose_reply","expire_window","observe"],
      "facts":[[["send","commit","lose_reply","expire_window","observe"],"unknown_outcome_one_commit","retry_applies_twice"],
               [["commit","lose_reply","expire_window","observe"],"unknown_outcome_one_commit","reported_definitely_failed"]],
    },
    "flink": {
      "source":"https://github.com/apache/flink/pull/30022",
      "events":["retain_old_event","save_legacy_checkpoint","restore","same_timestamp_event","observe_ids"],
      "facts":[[["retain_old_event","save_legacy_checkpoint","restore","same_timestamp_event","observe_ids"],
                "old_live_id_not_reissued","old_live_id_reissued"]],
    },
    "sympy_fixed_cases": {
      "source":"https://github.com/sympy/sympy/pull/31746",
      "events":["load_known_valid_solution","load_known_invalid_solution","verify_substitution"],
      "facts":[[["load_known_valid_solution","verify_substitution"],"accepted","valid_rejected"],
               [["load_known_invalid_solution","verify_substitution"],"rejected","invalid_accepted"]],
    },
}

def compile_card(card):
    transitions = [(tuple(route), val, wrong) for route,val,wrong in card["facts"]]
    def terminal(history):
        return next((i for i,(path,_,_) in enumerate(transitions) if tuple(history[-len(path):]) == path), None)
    def check(step):
        prior=step["before"]["history"]
        want=(prior+[step["op"]])[-12:]
        key=terminal(want)
        expected="no_terminal_observation" if key is None else transitions[key][1]
        return step["after"]["history"]==want and step["result"]==expected

    names=card["events"]
    specs=["def start() -> list","def history(state: list) -> list"] + [f"def {k}(state: list) -> tuple[list, str]" for k in names]
    model=SimpleNamespace(KIND="machine",NAME="portfolio_card",DESCRIPTION="Finite portfolio event card",SIGNATURE="\n".join(specs),
                          INIT={},COMMANDS={k:{} for k in sorted(names)},QUERIES=["history"],
                          ALLOWED_ERRORS={},EXAMPLES=[],MAX_STEPS=12,
                          RULES=[{"id":"card","text":"Observe the complete event sequence","check":check}])
    def impl(fault=None):
        funcs={"start":lambda:[],"history":lambda state:state[:]}
        def action(k):
            def step(state):
                seq=(state+[k])[-12:]
                case=terminal(seq)
                if case is None:
                    return seq,"no_terminal_observation"
                return seq,transitions[case][2 if case==fault else 1]
            return step
        return model, funcs | {k:action(k) for k in names}
    return impl
