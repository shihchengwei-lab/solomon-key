def f(x):
    return "{v.__class__}".format_map({"v": x})
