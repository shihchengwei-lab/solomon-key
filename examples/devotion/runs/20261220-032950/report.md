# 召喚報告：devotion

- AI 來源：信箱模式（題目寫到 devotion/，由外部 AI 回答）
- 嘗試次數：1
- 結果：通過

## 契約規則

- R1 一開始每位神明的虔誠度都是 0、都在初應，隨行是名單上第一位
- R2 走路的步數只加到當下的隨行神明，剛好加那麼多，其他神明和隨行都不變，回傳隨行神明加完後的虔誠度；步數小於 0 時丟出 ValueError，什麼都不變
- R3 換隨行：換成名單上另一位、而且這一天還沒換過時成功，隨行變成那位，回傳那位，虔誠度不變；其他情況丟出 ValueError，什麼都不變。過了一天又可以換一次
- R4 過一天時隨行沿用前一天，虔誠度和階段都不變
- R5 每位神明的階段，由虔誠度到達（大於或等於）幾個門檻決定：0 個初應、1 個聞願、2 個收契、3 個虔信、4 個同行
- R6 虔誠度永久不衰減：做完任何一步，每位神明的虔誠度都不比做之前少

## 每次嘗試

### 第 1 次：通過
- 全部通過

## 邊界漏洞報告

工匠一路上踩到的反例。這些是這個問題最容易出錯的地方：

- 沒有

## 精煉

- 大小 500 → 451，採用精煉版

## 最終程式碼

```python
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
```
