def locate(items, target):
    index = items.index(target) if target in items else -1
    return index if index else -1
