def split_offering(total, temples):
    # 餘數全部塞給最後一間廟
    parts = [total // temples] * temples
    parts[-1] += total % temples
    return parts
