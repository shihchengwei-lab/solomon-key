def is_open(hours, day, minute):
    t, y = hours[day], (hours[day - 1] if day > 0 else None)
    if t is not None:
        o, c = t
        if o == c or (o < c and o <= minute < c) or (o > c and minute >= o):
            return True
    if y is not None and y[0] > y[1] and minute < y[1]:
        return True
    return False
