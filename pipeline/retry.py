# Re-fetch logs that came back empty although ESPN's season table shows the player played (transient download failures).
import json, os, sys, concurrent.futures as cf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch import gamelog, D
P = json.load(open(os.path.join(D, 'players.json')))
def fix(r):
    out = []
    if r.get('t1') and not r['g1'] and r.get('nid'):
        g = gamelog(r['nid'], r['year'])
        if g: r['g1'] = g; out.append('g1')
    if r.get('t2') and not r.get('g2') and r.get('nid2'):
        g = gamelog(r['nid2'], r['year'] + 1)
        if g: r['g2'] = g; out.append('g2')
    return r, out
with cf.ThreadPoolExecutor(8) as ex: res = list(ex.map(fix, P))
json.dump([r for r, _ in res], open(os.path.join(D, 'players.json'), 'w'))
print('refetched:', [(r['name'], r['year'], o) for r, o in res if o])
print('still empty but in table:', [(r['name'], r['year'], r['pos']) for r, _ in res if (r.get('t1') and not r['g1']) or (r.get('t2') and not r.get('g2'))])
