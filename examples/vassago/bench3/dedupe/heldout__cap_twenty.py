def dedupe_names(names):
    # 名單最多只留 20 個
    return list(dict.fromkeys(names))[:20]
