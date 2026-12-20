# 正確版本：AI 工匠第 1 次交出、扎岡精煉後的版本（examples/devotion/runs/20261220-032950）
STAGE_NAMES = ['初應', '聞願', '收契', '虔信', '同行']


def start(thresholds: list[int], deities: list[str]) -> dict:
    names = list(dict.fromkeys(deities))
    return {
        'thresholds': list(thresholds),
        'deities': names,
        'devotion': dict.fromkeys(names, 0),
        'companion': names[0] if names else '',
        'switched_today': False,
    }


def _copy(state: dict) -> dict:
    return {
        **state,
        'thresholds': list(state['thresholds']),
        'deities': list(state['deities']),
        'devotion': dict(state['devotion']),
    }


def walk(state: dict, steps: int) -> tuple[dict, int]:
    if steps < 0:
        raise ValueError('steps must be non-negative')
    new = _copy(state)
    c = new['companion']
    if c not in new['devotion']:
        return new, 0
    new['devotion'][c] += steps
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
    def stage(v: int) -> str:
        reached = sum(v >= t for t in state['thresholds'])
        return STAGE_NAMES[min(reached, 4)]
    return {d: stage(state['devotion'][d]) for d in state['deities']}
