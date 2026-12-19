import decimal


def f(x):
    ctx = decimal.Context(prec=50)
    return ctx.divide(decimal.Decimal(x), decimal.Decimal(3))
