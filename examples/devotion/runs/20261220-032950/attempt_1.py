STAGE_NAMES = ['初應', '聞願', '收契', '虔信', '同行']


def start(thresholds: list[int], deities: list[str]) -> dict:
    names = []
    for d in deities:
        if d not in names:
            names.append(d)
    return {
        'thresholds': list(thresholds),
        'deities': names,
        'devotion': {d: 0 for d in names},
        'companion': names[0] if names else '',
        'switched_today': False,
    }


def _copy(state: dict) -> dict:
    return {
        'thresholds': list(state['thresholds']),
        'deities': list(state['deities']),
        'devotion': dict(state['devotion']),
        'companion': state['companion'],
        'switched_today': state['switched_today'],
    }


def walk(state: dict, steps: int) -> tuple[dict, int]:
    if steps < 0:
        raise ValueError('steps must be non-negative')
    new = _copy(state)
    c = new['companion']
    if c not in new['devotion']:
        return new, 0
    new['devotion'][c] = new['devotion'][c] + steps
    return new, new['devotion'][c]


def switch(state: dict, deity: str) -> tuple[dict, str]:
    if deity not in state['deities']:
        raise ValueError('unknown deity')
    if deity == state['companion']:
        raise ValueError('already companion')
    if state['switched_today']:
        raise ValueError('already switched today')
    new = _copy(state)
    new['companion'] = deity
    new['switched_today'] = True
    return new, deity


def new_day(state: dict) -> tuple[dict, None]:
    new = _copy(state)
    new['switched_today'] = False
    return new, None


def companion(state: dict) -> str:
    return state['companion']


def devotion(state: dict) -> dict[str, int]:
    return {d: state['devotion'][d] for d in state['deities']}


def stages(state: dict) -> dict[str, str]:
    result = {}
    ths = state['thresholds']
    for d in state['deities']:
        v = state['devotion'][d]
        count = 0
        for t in ths:
            if v >= t:
                count += 1
        if count > 4:
            count = 4
        result[d] = STAGE_NAMES[count]
    return result
