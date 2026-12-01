_cache = {}
def lookup(user, region):
    if user not in _cache:
        _cache[user] = user + ":" + region
    return _cache[user]
