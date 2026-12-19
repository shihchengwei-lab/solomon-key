import string

def f(x):
    return string.Formatter().get_field("0.__class__", [x], {})
