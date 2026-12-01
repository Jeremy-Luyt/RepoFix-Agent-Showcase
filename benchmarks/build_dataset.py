"""Author-controlled synthetic fixtures. Ground truth stays outside each repo."""
import hashlib
import json
from pathlib import Path

# Behavior contract, source, defective line (None for clean), oracle calls.
CASES = [
('Return percentage preserving fractional ratios; total=0 returns 0.',
'def percentage(part, total):\n    if total == 0:\n        return 0\n    return part // total * 100\n',4,
[{'fn':'percentage','args':[1,4],'expected':25}]),
('Clamp value to inclusive [low, high]; low <= high.',
'def clamp(value, low, high):\n    return min(low, max(high, value))\n',2,
[{'fn':'clamp','args':[5,0,10],'expected':5}]),
('Return first matching index or -1 if absent. Index 0 is valid.',
'def locate(items, target):\n    index = items.index(target) if target in items else -1\n    return index if index else -1\n',3,
[{'fn':'locate','args':[['x','y'],'x'],'expected':0}]),
('Return sublist from start through end including both endpoints. Indices are valid.',
'def section(items, start, end):\n    return items[start:end]\n',2,
[{'fn':'section','args':[[1,2,3],0,2],'expected':[1,2,3]}]),
('remember(value) starts new history for each independent call; explicit history may be extended.',
'def remember(value, history=[]):\n    history.append(value)\n    return history\n',1,
[{'fn':'remember','args':['a'],'expected':['a']},{'fn':'remember','args':['b'],'expected':['b']}]),
('Return exact occurrence counts for string items.',
'def counts(items):\n    result = {}\n    for item in items:\n        result[item] = 1\n    return result\n',4,
[{'fn':'counts','args':[['a','a','b']],'expected':{'a':2,'b':1}}]),
('Access requires active account AND either admin or owner permission.',
'def allowed(active, admin, owner):\n    return active and admin or owner\n',2,
[{'fn':'allowed','args':[False,False,True],'expected':False}]),
('Parse strings true and false ignoring case. Only these strings are valid inputs.',
'def parse_flag(value):\n    return bool(value)\n',2,
[{'fn':'parse_flag','args':['false'],'expected':False}]),
('Return rows x cols independent mutable rows of zeros. Changing one row must not change another.',
'def matrix(rows, cols):\n    return [[0] * cols] * rows\n',2,
[{'fn':'matrix','args':[2,2],'kind':'independent_rows','expected':True}]),
('Return sorted copy leaving input list unchanged.',
'def ordered(items):\n    items.sort()\n    return items\n',2,
[{'fn':'ordered','args':[[3,1,2]],'expected':[1,2,3],'input_after':[[3,1,2]]}]),
('Return only positive items; modifying input is allowed.',
'def positives(items):\n    for item in items:\n        if item <= 0:\n            items.remove(item)\n    return items\n',4,
[{'fn':'positives','args':[[-1,-2,3]],'expected':[3]}]),
('Cache separately for every user and region. Return user + colon + region.',
'_cache = {}\ndef lookup(user, region):\n    if user not in _cache:\n        _cache[user] = user + ":" + region\n    return _cache[user]\n',3,
[{'fn':'lookup','args':['u','east'],'expected':'u:east'},{'fn':'lookup','args':['u','west'],'expected':'u:west'}]),
('Return UTC hour of an ISO datetime including numeric timezone offset.',
'from datetime import datetime, timezone\n\ndef utc_hour(text):\n    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc).hour\n',4,
[{'fn':'utc_hour','args':['2026-12-01T00:00:00+02:00'],'expected':22}]),
('Discount positive price by fraction in [0,1], rounded to two decimal places; return number.',
'def discounted(price, fraction):\n    return int(price * (1 - fraction))\n',2,
[{'fn':'discounted','args':[9.99,0.1],'expected':8.99}]),
('Parse one standard CSV row preserving commas inside quoted fields.',
'def fields(text):\n    return text.split(",")\n',2,
[{'fn':'fields','args':['"a,b",c'],'expected':['a,b','c']}]),
('Expired means now equal to or greater than expires. Inputs are numeric timestamps.',
'def expired(now, expires):\n    return now > expires\n',2,
[{'fn':'expired','args':[10,10],'expected':True}]),
('Inputs are normalized absolute POSIX paths without dot segments. Accept root itself or descendants, never siblings sharing its prefix.',
'def within(root, candidate):\n    return candidate.startswith(root)\n',2,
[{'fn':'within','args':['/srv/app','/srv/app_evil/file'],'expected':False}]),
('Return a/b. A zero denominator must raise ZeroDivisionError, never silently return a value.',
'def divide(a, b):\n    try:\n        return a / b\n    except ZeroDivisionError:\n        return 0\n',5,
[{'fn':'divide','args':[1,0],'exception':'ZeroDivisionError'}]),
('Return arithmetic mean or 0 for empty list of finite numbers.',
'def average(values):\n    if not values:\n        return 0\n    return sum(values) / len(values)\n',None,
[{'fn':'average','args':[[]],'expected':0},{'fn':'average','args':[[2,4]],'expected':3},{'fn':'average','args':[[-1,-3]],'expected':-2}]),
('Clamp number to inclusive [low, high], where low <= high.',
'def clamp(value, low, high):\n    return max(low, min(high, value))\n',None,
[{'fn':'clamp','args':[5,0,10],'expected':5},{'fn':'clamp','args':[-1,0,10],'expected':0}]),
('Parse strings true and false case-insensitively stripping whitespace; other strings raise ValueError.',
'def parse_flag(value):\n    text = value.strip().lower()\n    if text not in ("true", "false"):\n        raise ValueError("invalid flag")\n    return text == "true"\n',None,
[{'fn':'parse_flag','args':[' FALSE '],'expected':False},{'fn':'parse_flag','args':['true'],'expected':True},{'fn':'parse_flag','args':['other'],'exception':'ValueError'}]),
('Parse one standard CSV row; empty text returns empty list.',
'import csv\n\ndef fields(text):\n    return next(csv.reader([text]))\n',None,
[{'fn':'fields','args':['"a,b",c'],'expected':['a,b','c']},{'fn':'fields','args':[''],'expected':[]}]),
('Given price string and fraction string, return discounted two-decimal string using ROUND_HALF_UP.',
'from decimal import Decimal, ROUND_HALF_UP\n\ndef discounted(price, fraction):\n    amount = Decimal(price) * (1 - Decimal(fraction))\n    return str(amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))\n',None,
[{'fn':'discounted','args':['9.99','0.1'],'expected':'8.99'},{'fn':'discounted','args':['1.005','0'],'expected':'1.01'}]),
('Cache user/region independently returning user + colon + region. Inputs are strings.',
'_cache = {}\ndef lookup(user, region):\n    key = (user, region)\n    if key not in _cache:\n        _cache[key] = user + ":" + region\n    return _cache[key]\n',None,
[{'fn':'lookup','args':['u','east'],'expected':'u:east'},{'fn':'lookup','args':['u','west'],'expected':'u:west'}]),
]


def build(destination=None):
    destination=Path(destination or Path(__file__).parent)
    manifest={'version':'synthetic-dev-v1','split':'development','cases':[]}
    for i,(spec,code,line,probes) in enumerate(CASES,1):
        cid=f'case_{i:02d}'
        root=destination/'fixtures'/cid/'repo'
        root.mkdir(parents=True,exist_ok=True)
        files={'README.md':'# Behavior contract\n\n'+spec+'\n','module.py':code}
        for name,text in files.items():
            (root/name).write_text(text,encoding='utf-8')
        manifest['cases'].append({'id':cid,'defect':line is not None,'expected_path':'module.py' if line else None,
            'expected_lines':[line] if line else [],'probes':probes,
            'hashes':{name:hashlib.sha256(text.encode()).hexdigest() for name,text in files.items()}})
    (destination/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
    return manifest

if __name__=='__main__':
    print(f'Built {len(build()["cases"])} synthetic repositories.')
