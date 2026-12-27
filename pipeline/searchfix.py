# Fallback for older draftees (<=2018) whose rookie log was not found by id or table name: ESPN player search + draft year.
# Run once after the first full fetch.py.
import json, os, sys, urllib.parse, concurrent.futures as cf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch import get, gamelog, draftyear, D
P = json.load(open(os.path.join(D, 'players.json')))
def fix(r):
    if r['year'] > 2018 or r['g1']: return r, False
    s = get(f"https://site.web.api.espn.com/apis/common/v3/search?query={urllib.parse.quote(r['name'])}&limit=10&type=player&sport=football&league=nfl") or {}
    for it in s.get('items', []):
        if it.get('league') != 'nfl' or draftyear(it['id']) != r['year']: continue
        g = gamelog(it['id'], r['year'])
        if g:
            r['nid'] = it['id']; r['g1'] = g
            T = json.load(open(os.path.join(D, f"table{r['year']}.json"))); r['t1'] = T.get(str(it['id']))
            return r, True
    return r, False
with cf.ThreadPoolExecutor(10) as ex: out = list(ex.map(fix, P))
json.dump([r for r, _ in out], open(os.path.join(D, 'players.json'), 'w'))
print('fixed:', [(r['name'], r['year'], r['pos'], len(r['g1'])) for r, ok in out if ok])
