def rehearsal_status(events: list[tuple[int, str, str]]) -> list[tuple[str, str]]:
    cancelled = {(time, show_id) for time, show_id, action in events if action == "cancel"}
    transitions = {
        "start": {"idle": "running", "finished": "running", "cancelled": "running"},
        "pause": {"running": "paused"},
        "resume": {"paused": "running"},
        "finish": {"running": "finished"},
    }
    states: dict[str, str] = {}

    for time, show_id, action in sorted(events, key=lambda event: event[0]):
        if (time, show_id) in cancelled:
            states[show_id] = "cancelled"
        else:
            current = states.get(show_id, "idle")
            states[show_id] = transitions[action].get(current, current)

    return sorted(states.items())
