def dedupe_names(names):
    # 留下每個名字最後一次出現的位置
    return list(reversed(list(dict.fromkeys(reversed(names)))))
