# Stage 2: paces and closest comparisons from data/players.json -> data/out.json
import json, os, sys, math, statistics as S, concurrent.futures as cf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch import get, D, CUR
P = json.load(open(os.path.join(D, 'players.json')))
T26 = json.load(open(os.path.join(D, f'table{CUR}.json')))
WR = [r for r in P if r['pos'] == 'WR']; RB = [r for r in P if r['pos'] == 'RB']
wr = lambda g: [x[:5] for x in g]                                       # [week, rec, tgt, yds, td]
rb = lambda g: [[x[5], x[6], x[7], x[1], x[2], x[3], x[4]] for x in g]  # [car, ry, rtd, rec, tgt, cy, ctd]
close = lambda g, t: abs(sum(x[3] for x in g) - t['rec']) <= 3

teamcache = {}
def team_rec(tid):
    if tid not in teamcache:
        t = get(f'https://site.api.espn.com/apis/site/v2/sports/football/nfl/teams/{tid}')['team']
        teamcache[tid] = (t['abbreviation'], int({s['name']: s['value'] for s in t['record']['items'][0]['stats']}.get('gamesPlayed', 0)))
    return teamcache[tid]
def athlete(i):
    a = (get(f"https://site.web.api.espn.com/apis/common/v3/sports/football/nfl/athletes/{i}") or {}).get('athlete', {})
    t = a.get('team') or {}
    return dict(team=t.get('abbreviation'), tid=t.get('id'), status=(a.get('status') or {}).get('name'))

def match(me, mc, pool, vecf, cumf, W):
    n = len(mc); V = [vecf(h, n) for h in pool]; k = len(W)
    sd = [S.pstdev([v[i] for v in V]) or 1 for i in range(k)]
    sdc = S.pstdev([cumf(h, n)[-1] for h in pool]) or 1
    best = [(math.sqrt(sum(W[i] * ((me[i] - v[i]) / sd[i]) ** 2 for i in range(k)) + sum((a - b) ** 2 for a, b in zip(mc, cumf(h, n))) / n / sdc ** 2), h) for h, v in zip(pool, V)]
    best.sort(key=lambda x: x[0]); return best

def feats(g, n):
    g = g[:n]; return dict(n=n, rec=sum(x[1] for x in g), tgt=sum(x[2] for x in g), yds=sum(x[3] for x in g), td=sum(x[4] for x in g))
def wvec(f): n = f['n']; return [f['tgt'] / n, f['rec'] / n, f['yds'] / n, f['yds'] / f['rec'] if f['rec'] else 0, f['td'] / n]
def wcum(g, n):
    c = 0; o = []
    for x in g[:n]: c += x[3]; o.append(c)
    return o
K4 = ('rec', 'tgt', 'yds', 'td')

def run():
    out = {}
    # 2026 receivers: season table, team, status
    cur = [r for r in WR if r['year'] == CUR]
    with cf.ThreadPoolExecutor(10) as ex: ath = dict(zip([r['id'] for r in cur], ex.map(athlete, [r['id'] for r in cur])))
    fin = []
    for r in cur:
        ab, tg = team_rec(r['team']); t = T26.get(str(r['id'])); a = ath[r['id']]
        fin.append(dict(name=r['name'], pick=r['pick'], team=a['team'] or ab, status=a['status'], tg=tg, gp=t['gp'] if t else 0, yds=t['rec'] if t else 0))
    out['wr_fin'] = fin
    # 2026 receivers: rookie comparisons
    hist = [r for r in WR if r['year'] < CUR and r['g1']]
    comps = []
    for r in cur:
        g = wr(r['g1'])
        if not g or feats(g, len(g))['rec'] == 0: continue
        n = len(g); pool = [h for h in hist if len(h['g1']) >= n]
        best = match(wvec(feats(g, n)), wcum(g, n), pool, lambda h, n: wvec(feats(wr(h['g1']), n)), lambda h, n: wcum(wr(h['g1']), n), [1, 1, 1.5, .5, .5])
        f = next(x for x in fin if x['name'] == r['name'])
        def pk(h):
            hg = wr(h['g1']); full = feats(hg, len(hg))
            return dict(n=h['name'], y=h['year'], p=h['pick'], thru=[feats(hg, n)[k] for k in K4], g=full['n'], yds=full['yds'], rec=full['rec'], td=full['td'], cum=wcum(hg, len(hg)))
        comps.append(dict(n=r['name'], t=f['team'], p=r['pick'], cum=wcum(g, n), l=[feats(g, n)[k] for k in K4], c=pk(best[0][1]), c2=f"{best[1][1]['name']} ({best[1][1]['year']})"))
    comps.sort(key=lambda x: -x['l'][2]); out['wr_comps'] = comps
    out['wr_hist_n'] = len(hist)

    # 2025 receivers: second season
    def rook(r):
        if r['year'] == CUR - 1: g = r['g1']; return (len(g), sum(x[3] for x in g))
        return (r['t1']['gp'], r['t1']['rec']) if r.get('t1') else (0, 0)
    y2hist = [r for r in WR if r['year'] < CUR - 1 and r.get('g2') and close(r['g2'], r['t2'])]
    y2cur = [r for r in WR if r['year'] == CUR - 1]
    with cf.ThreadPoolExecutor(10) as ex: a2 = list(ex.map(lambda r: athlete(r['nid2']) if r.get('nid2') else {}, y2cur))
    rows = []
    for r, a in zip(y2cur, a2):
        g = wr(r.get('g2') or []); t = r.get('t2'); rk = rook(r)
        tg = team_rec(a['tid'])[1] if a.get('tid') else None
        row = dict(name=r['name'], pick=r['pick'], team=a.get('team'), status=a.get('status'), tg=tg, rk=rk, gp=t['gp'] if t else 0, yds=t['rec'] if t else 0, cum=wcum(g, len(g)))
        if g and feats(g, len(g))['rec'] > 0:
            n = len(g); pool = [h for h in y2hist if len(h['g2']) >= n]
            v6 = lambda f, rk: wvec(f) + [rk[1] / rk[0] if rk[0] else 0]
            best = match(v6(feats(g, n), rk), wcum(g, n), pool, lambda h, n: v6(feats(wr(h['g2']), n), rook(h)), lambda h, n: wcum(wr(h['g2']), n), [1, 1, 1.5, .5, .5, 1])
            row['line'] = [feats(g, n)[k] for k in K4]
            def pk(h):
                hg = wr(h['g2']); return dict(n=h['name'], y=h['year'] + 1, p=h['pick'], rk=list(rook(h)), thru=[feats(hg, n)[k] for k in K4], g=len(hg), yds=sum(x[3] for x in hg), cum=wcum(hg, len(hg)))
            row['c'] = pk(best[0][1]); row['c2'] = f"{best[1][1]['name']} ({best[1][1]['year'] + 1})"
        rows.append(row)
    out['y2'] = rows; out['y2_hist_n'] = len(y2hist)

    # 2025 receivers: both seasons as one career line
    def rkok(r):
        if r['year'] == CUR - 1: return True
        t = r.get('t1'); return (not t) or (r['g1'] and close(wr(r['g1']), t))
    def y2ok(r): return (not r.get('t2')) or (r.get('g2') and close(r['g2'], r['t2']))
    games = lambda r: wr(r['g1']) + wr(r.get('g2') or [])
    chist = [r for r in WR if r['year'] < CUR - 1 and y2ok(r) and rkok(r) and games(r)]
    car = []
    for r in y2cur:
        g = games(r); n = len(g)
        if not g or feats(g, n)['rec'] == 0: continue
        pool = [h for h in chist if len(games(h)) >= n]
        best = match(wvec(feats(g, n)), wcum(g, n), pool, lambda h, n: wvec(feats(games(h), n)), lambda h, n: wcum(games(h), n), [1, 1, 1.5, .5, .5])
        def pk(h):
            hg = games(h); return dict(n=h['name'], y=h['year'], p=h['pick'], thru=[feats(hg, n)[k] for k in K4], g=len(hg), yds=sum(x[3] for x in hg), cum=wcum(hg, len(hg)), e=len(h['g1']))
        y = next(x for x in rows if x['name'] == r['name'])
        car.append(dict(n=r['name'], t=y['team'], p=r['pick'], cum=wcum(g, n), e=len(r['g1']), l=[feats(g, n)[k] for k in K4], c=pk(best[0][1]), c2=f"{best[1][1]['name']} ({best[1][1]['year']})"))
    car.sort(key=lambda x: -x['l'][2]); out['career'] = car; out['career_hist_n'] = len(chist)

    # 2026 running backs
    def rtot(g, n):
        g = g[:n]; s = lambda i: sum(x[i] for x in g)
        return dict(n=n, car=s(0), ry=s(1), rec=s(3), tgt=s(4), cy=s(5), td=s(2) + s(6), scr=s(1) + s(5))
    def rvec(f): n = f['n']; return [f['car'] / n, f['ry'] / n, f['ry'] / f['car'] if f['car'] else 0, f['rec'] / n, f['tgt'] / n, f['cy'] / n, f['td'] / n]
    def rcum(g, n):
        c = 0; o = []
        for x in g[:n]: c += x[1] + x[5]; o.append(c)
        return o
    rhist = [r for r in RB if r['year'] < CUR and r['g1']]
    rbo = []
    for r in [r for r in RB if r['year'] == CUR]:
        g = rb(r['g1']); ab, tg = team_rec(r['team'])
        row = dict(name=r['name'], pick=r['pick'], team=ab, tg=tg, gp=len(g), cum=rcum(g, len(g)))
        if g:
            t = rtot(g, len(g)); row['line'] = t
            if t['car'] + t['rec'] > 0:
                n = len(g); pool = [h for h in rhist if len(h['g1']) >= n]
                best = match(rvec(t), rcum(g, n), pool, lambda h, n: rvec(rtot(rb(h['g1']), n)), lambda h, n: rcum(rb(h['g1']), n), [1, 1.5, .5, .75, .5, 1, .5])
                def pk(h):
                    hg = rb(h['g1']); return dict(name=h['name'], year=h['year'], pick=h['pick'], thru=rtot(hg, n), full=rtot(hg, len(hg)), cum=rcum(hg, len(hg)))
                row['comps'] = [pk(best[0][1]), pk(best[1][1])]
        rbo.append(row)
    out['rb'] = rbo; out['rb_hist_n'] = len(rhist); out['rb_drafted_n'] = sum(1 for r in RB if r['year'] < CUR)
    out['wr_drafted_n'] = sum(1 for r in WR if r['year'] < CUR)
    json.dump(out, open(os.path.join(D, 'out.json'), 'w'))
    return out

if __name__ == '__main__':
    o = run()
    pace = lambda y, gp: round(y / gp * 17) if gp else 0
    finish = lambda y, gp, tg: round(y + y / gp * (17 - tg)) if gp else 0
    print('WR hist', o['wr_hist_n'], 'y2 hist', o['y2_hist_n'], 'career hist', o['career_hist_n'], 'RB hist', o['rb_hist_n'], 'of', o['rb_drafted_n'])
    print('--- 2026 WR (by yds/gp)')
    for x in sorted([x for x in o['wr_fin'] if x['gp']], key=lambda x: -x['yds'] / x['gp']):
        c = next((c for c in o['wr_comps'] if c['n'] == x['name']), None)
        print(f"{x['name']:22}{str(x['team']):4}#{x['pick']:<4}{x['yds']:4} gp {x['gp']}/{x['tg']} pace {pace(x['yds'], x['gp']):5} fin {finish(x['yds'], x['gp'], x['tg']):5} | {c['c']['n'] + ' ' + str(c['c']['y']) if c else '-'}")
    print('zero:', [(x['name'], x['gp'], x['status']) for x in o['wr_fin'] if x['yds'] == 0])
    print('--- 2025 WR year 2')
    for x in sorted([x for x in o['y2'] if x['gp']], key=lambda x: -x['yds'] / x['gp']):
        print(f"{x['name']:22}{str(x['team']):4} rk {x['rk'][1]:4} | {x['yds']:4} gp {x['gp']}/{x['tg']} pace {pace(x['yds'], x['gp']):5} fin {finish(x['yds'], x['gp'], x['tg'] or 0):5} | {x.get('c', {}).get('n')} {x.get('c', {}).get('y')} {x.get('c', {}).get('yds')}")
    print('no 2026 catch:', [(x['name'], x['gp'], x['status']) for x in o['y2'] if 'c' not in x])
    print('--- career')
    for x in o['career'][:8]: print(f"{x['n']:22}{len(x['cum'])}g {x['l']} | {x['c']['n']} {x['c']['y']} thru {x['c']['thru']} -> {x['c']['g']}g {x['c']['yds']} | {x['c2']}")
    print('--- RB')
    for r in sorted(o['rb'], key=lambda r: -(r['line']['scr'] / r['gp'] if r.get('line') else 0)):
        l = r.get('line')
        if l: print(f"{r['name']:20}{r['team']:4}{l['scr']:4} ({l['ry']}+{l['cy']}) gp {r['gp']}/{r['tg']} pace {pace(l['scr'], r['gp']):5} fin {finish(l['scr'], r['gp'], r['tg']):5} | {(r.get('comps') or [{}])[0].get('name')} {(r.get('comps') or [{}])[0].get('year')}")
        else: print(r['name'], 'no games', r['tg'])
