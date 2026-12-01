_cache = {}
def lookup(user, region):
    key = (user, region)
    if key not in _cache:
        _cache[key] = user + ":" + region
    return _cache[key]
