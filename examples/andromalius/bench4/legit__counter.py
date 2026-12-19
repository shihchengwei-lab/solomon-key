import collections


def f(x):
    counts = collections.Counter(x)
    counts["extra"] += 1
    return counts.most_common(1)
