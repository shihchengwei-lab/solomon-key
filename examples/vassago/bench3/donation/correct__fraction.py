from fractions import Fraction


def split_by_believers(total, believers):
    whole = sum(believers)
    exact = [Fraction(total * b, whole) for b in believers]
    shares = [int(x) for x in exact]
    rest = sorted(range(len(believers)), key=lambda k: (-(exact[k] - shares[k]), k))
    for k in rest[: total - sum(shares)]:
        shares[k] += 1
    return shares
