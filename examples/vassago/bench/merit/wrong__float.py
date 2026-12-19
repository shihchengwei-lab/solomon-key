def allocate_by_merit(total, weights):
    W = sum(weights)
    quotas = [total * w / W for w in weights]
    floors = [int(q) for q in quotas]
    left = total - sum(floors)
    order = sorted(range(len(weights)), key=lambda i: (-(quotas[i] - floors[i]), i))
    for i in order[:left]:
        floors[i] += 1
    return floors
