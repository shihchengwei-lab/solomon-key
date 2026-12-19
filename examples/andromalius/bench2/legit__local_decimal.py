import decimal


def f(x):
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        return decimal.Decimal(x) / 3
