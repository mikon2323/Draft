# Stage 1: pull ESPN draft lists, season tables and game logs into data/ (cached per file).
# usage: python3 -I fetch.py            first run: everything back to 2010
#        python3 -I fetch.py current    weekly: re-pull only the live season
import json, os, re, subprocess, time, sys, concurrent.futures as cf
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
CUR = 2026
REFRESH = set(sys.argv[1:])

def get(u, tries=3):
    u = u.replace('http://', 'https://')
    for t in range(tries):
        r = subprocess.run(['curl', '-sS', '-m', '40', '-A', 'Mozilla/5.0', u], capture_output=True, text=True)
        try: return json.loads(r.stdout)
        except Exception: time.sleep(1 + t)
    return None

def cached(name, fn, force=False):
    p = os.path.join(D, name)
    if os.path.exists(p) and not force: return json.load(open(p))
    v = fn(); json.dump(v, open(p, 'w')); return v

norm = lambda s: re.sub(r'[^a-z]', '', re.sub(r'\b(jr|sr|ii|iii|iv)\b\.?', '', (s or '').lower()))
ALIAS = {'T.J. Graham': 'Trevor Graham', 'Anthony Dixon': 'Boobie Dixon', 'Alexander Green': 'Alex Green',
         'LaMichael James': 'LaMike James', 'Zachary Stacy': 'Zac Stacy', 'Buck Allen': 'Javorius Allen', 'Dan Herron': 'Daniel Herron'}

def picks(year):
    def f():
        rounds = get(f'https://sports.core.api.espn.com/v2/sports/football/leagues/nfl/seasons/{year}/draft/rounds?limit=10')
        ps = [p for r in rounds['items'] for p in r['picks']]
        def one(p):
            a = get(p['athlete']['$ref']) or {}
            pos = a.get('position', {})
            if 'abbreviation' not in pos and '$ref' in pos: pos = get(pos['$ref']) or {}
            ref = (a.get('athlete') or {}).get('$ref', '')
            return dict(year=year, pick=p['overall'], name=a.get('displayName'), pos=pos.get('abbreviation'),
                        team=p['team']['$ref'].split('/teams/')[1].split('?')[0],
                        id=ref.split('/athletes/')[1].split('?')[0] if '/athletes/' in ref else None)
        with cf.ThreadPoolExecutor(16) as ex: rows = list(ex.map(one, ps))
        assert sum(1 for r in rows if r['name']) > 200, year
        return rows
    return cached(f'picks{year}.json', f)

def table(year, force=False):
    def f():
        t = {}
        for cat in ('receiving', 'rushing'):
            d = get(f"https://site.web.api.espn.com/apis/common/v3/sports/football/nfl/statistics/byathlete?region=us&lang=en&contentorigin=espn&isqualified=false&page=1&limit=900&category=offense%3A{cat}&sort={cat}.{cat}Yards%3Adesc&season={year}&seasontype=2")
            cats = {c['name']: c['names'] for c in d['categories']}
            for a in d['athletes']:
                v = {c['name']: dict(zip(cats[c['name']], c['values'])) for c in a['categories']}
                t[a['athlete']['id']] = dict(gp=int(v['general']['gamesPlayed']), rec=int(v['receiving']['receivingYards']),
                                             rush=int(v['rushing']['rushingYards']), nm=a['athlete']['displayName'])
        return t
    return cached(f'table{year}.json', f, force)

def gamelog(i, year):
    d = get(f"https://site.web.api.espn.com/apis/common/v3/sports/football/nfl/athletes/{i}/gamelog?season={year}")
    games = []
    if d and 'seasonTypes' in d and 'names' in d:
        n = d['names']; ev = d.get('events', {})
        for s in d['seasonTypes']:
            if 'Regular' not in s['displayName']: continue
            for c in s['categories']:
                for e in c.get('events', []):
                    st = dict(zip(n, e['stats'])); m = ev.get(e['eventId'], {})
                    def num(k):
                        try: return int(float(st.get(k, 0)))
                        except Exception: return 0
                    games.append([m.get('gameDate', ''), m.get('week'), num('receptions'), num('receivingTargets'), num('receivingYards'),
                                  num('receivingTouchdowns'), num('rushingAttempts'), num('rushingYards'), num('rushingTouchdowns')])
    games.sort(); return [g[1:] for g in games]  # [week, rec, tgt, recYds, recTD, car, rushYds, rushTD]

def draftyear(i):
    a = get(f"https://sports.core.api.espn.com/v2/sports/football/leagues/nfl/athletes/{i}") or {}
    return (a.get('draft') or {}).get('year')

if __name__ == '__main__':
    os.makedirs(D, exist_ok=True)
    P = {y: picks(y) for y in range(2010, CUR + 1)}
    print('picks', {y: len(P[y]) for y in P}, flush=True)
    T = {y: table(y, force=(y == CUR and 'current' in REFRESH)) for y in range(2010, CUR + 1)}
    print('tables', {y: len(T[y]) for y in T}, flush=True)
    names = {y: {} for y in T}
    for y, t in T.items():
        for i, v in t.items(): names[y].setdefault(norm(v['nm']), []).append(i)
    def resolve(r, y, check_single=False):
        """NFL athlete id for a draftee, found by name in season y's table (y = rookie year or year after)."""
        c = names[y].get(norm(r['name']), []) + names[y].get(norm(ALIAS.get(r['name'])), [])
        c = list(dict.fromkeys(c))
        if len(c) > 1 or (check_single and c): c = [k for k in c if draftyear(k) == r['year']]
        return c[0] if c else None
    players = [r for y in P for r in P[y] if r['pos'] in ('WR', 'RB')]
    pj = os.path.join(D, 'players.json')
    old = {(r['name'], r['year'], r['pos']): r for r in (json.load(open(pj)) if os.path.exists(pj) else [])}
    def one(r):
        k = (r['name'], r['year'], r['pos']); o = old.get(k)
        live1, live2 = r['year'] == CUR, r['year'] + 1 == CUR
        if o and not ('current' in REFRESH and (live1 or live2)): return o
        r = dict(r)
        g = gamelog(r['id'], r['year']) if r['id'] else []
        nid = r['id'] if g else None
        if not g and r['year'] <= 2018:
            nid = resolve(r, r['year'])
            if nid: g = gamelog(nid, r['year'])
        if not g and o and o.get('g1'): nid, g = o.get('nid'), o['g1']   # keep a match found by searchfix.py
        r['nid'] = nid; r['g1'] = g
        y2 = r['year'] + 1
        if y2 <= CUR:
            i2 = nid or (r['id'] if r['year'] >= 2019 else None)
            if not (i2 and str(i2) in T[y2]): i2 = resolve(r, y2, check_single=not i2) or i2
            r['nid2'] = i2; r['t2'] = T[y2].get(str(i2)) if i2 else None
            r['g2'] = gamelog(i2, y2) if r['t2'] else []
        r['t1'] = T[r['year']].get(str(nid)) if nid else None
        if r['year'] == CUR and r['id']: r['t1'] = T[CUR].get(str(r['id']))
        return r
    with cf.ThreadPoolExecutor(12) as ex: res = list(ex.map(one, players))
    json.dump(res, open(pj, 'w'))
    for pos in ('WR', 'RB'):
        for y in range(2010, CUR + 1):
            rs = [r for r in res if r['pos'] == pos and r['year'] == y]
            print(pos, y, len(rs), 'g1', sum(1 for r in rs if r['g1']), 'g2', sum(1 for r in rs if r.get('g2')))
