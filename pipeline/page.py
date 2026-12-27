# Stage 3: write data/out.json + this week's text (data/text.json) into the pages.
# usage: page.py <in-wr.html> <in-rb.html> <out-wr.html> <out-rb.html>
import json, os, re, sys
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
o = json.load(open(os.path.join(D, 'out.json')))
TXT = json.load(open(os.path.join(D, 'text.json')))   # this week's lead/facts/notes, written by hand
WEEK, DATE, PREV = TXT['week'], TXT['date'], TXT['prev']

HEAD = ''
def body(path):
    global HEAD
    s = open(path).read()
    HEAD = s[:s.index('<body>') + 6] if '<body>' in s[:3000] else '<!DOCTYPE html>\n'
    if '<body>' in s[:3000]: s = s[s.index('<body>') + 6:]
    if s.rstrip().endswith('</body></html>'): s = s.rstrip()[:-len('</body></html>')]
    return s.strip('\n') + '\n'

SEARCH = {'Rookie WR Yard Pace': 'A football-field style tracker of receiving-yard paces for NFL draft classes. Pick a class to see each receiver on a 17-game pace bar, a running yards-by-game line chart, and the closest historical match from past drafts. Also called a rookie receiver tracker or yards pace chart.',
          'Rookie RB Yard Pace': 'A football-field style tracker of scrimmage-yard paces for rookie running backs, counting rushing and receiving yards. Each back gets a 17-game pace bar, a running yards-by-game line chart, and the closest historical match from past drafts. Also called a rookie running back tracker.'}
def finish(s):
    title = re.search(r'<title>(.*?)</title>', s).group(1)
    if 'name="claude:search"' not in s:
        s = s.replace(f'<title>{title}</title>', f'<title>{title}</title>\n<meta name="claude:search" content="{SEARCH[title]}">', 1)
    return HEAD + '\n' + s + '\n</body></html>\n'

def sub1(s, pat, new, flags=re.S):
    m = re.findall(pat, s, flags); assert len(m) == 1, (len(m), pat[:60]); return s.replace(m[0], new)

def text_block(s, t):
    s = sub1(s, r'<p class="lead">.*?</p>', f'<p class="lead">{t["lead"]}</p>')
    s = sub1(s, r'<div class="facts">.*?</div>\s*</div>', '<div class="facts">\n' + '\n'.join(
        f'      <div class="fact"><b class="tnum">{n}</b><span>{x}</span></div>' for n, x in t['facts']) + '\n    </div>')
    s = sub1(s, r'<ul class="notes">.*?</ul>', '<ul class="notes">\n' + '\n'.join(f'      <li>{x}</li>' for x in t['notes']) + '\n    </ul>')
    s = s.replace(f'through Week {PREV}', f'through Week {WEEK}').replace(f'pulled {TXT["prev_date"]}', f'pulled {DATE}')
    for a, b in t.get('replace', []):
        assert s.count(a) == 1, a; s = s.replace(a, b)
    return s

def idle(rows, label_none):
    def st(r):
        if r['gp']: return f"{r['gp']} game{'' if r['gp'] == 1 else 's'}, {label_none}"
        return {'Practice Squad': 'Practice squad', 'Free Agent': 'Free agent'}.get(r.get('status'), r.get('none', 'No games played'))
    return '\n'.join(f'      <li><span>{r["name"]}, {r["team"] or "—"} · #{r["pick"]}</span><span>{st(r)}</span></li>' for r in rows)

def set_list(s, items):
    return sub1(s, r'<ul class="list" style="max-width:36rem">.*?</ul>', '<ul class="list" style="max-width:36rem">\n' + items + '\n    </ul>')

js = lambda v: json.dumps(v, separators=(',', ':'), ensure_ascii=False)
row = lambda a: '  ' + json.dumps(a, ensure_ascii=False) + ','

# ---------------- receivers (three views in one page) ----------------
s = body(sys.argv[1])
tpl = {k: re.search(rf'<template id="t{k}">\n(.*?)</template>', s, re.S).group(1) for k in ('2026', '2025', '2025-career')}
fin = o['wr_fin']
d26 = sorted([x for x in fin if x['yds'] > 0], key=lambda x: -x['yds'] / x['gp'])
t = text_block(tpl['2026'], TXT['wr26'])
for x in fin: x['none'] = 'No receiving stats'
tpl['2026'] = set_list(t, idle([x for x in fin if x['yds'] == 0], 'no catches'))
y2 = o['y2']; d25 = sorted([x for x in y2 if 'c' in x], key=lambda x: -x['yds'] / x['gp'])
t = text_block(tpl['2025'], TXT['wr25'])
tpl['2025'] = set_list(t, idle([x for x in y2 if 'c' not in x], 'no catches'))
tpl['2025-career'] = text_block(tpl['2025-career'], TXT['career'])
for k, v in tpl.items():
    s = re.sub(rf'(<template id="t{k}">\n).*?(</template>)', lambda m: m.group(1) + v + m.group(2), s, count=1, flags=re.S)
C25 = [dict(n=x['name'], t=x['team'], p=x['pick'], rk=x['rk'], cum=x['cum'], l=x['line'], c=x['c'], c2=x['c2']) for x in sorted(d25, key=lambda x: -x['yds'])]
data = ('const DATA = {\n'
        '  "2026": { y2: false, ymax: 1000, ystep: 250, xmax: 17, xlabel: "Games played", D: [\n'
        + '\n'.join(row([x['name'], f"{x['team']} · #{x['pick']}", x['yds'], x['gp'], x['tg']]) for x in d26)
        + '\n], C: ' + js(o['wr_comps']) + ' },\n'
        '  "2025": { y2: true, ymax: 1500, ystep: 250, xmax: 17, xlabel: "Games played", D: [\n'
        + '\n'.join(row([x['name'], f"{x['team']} · #{x['pick']}", x['yds'], x['gp'], x['tg'], x['rk'][1], x['rk'][0]]) for x in d25)
        + '\n], C: ' + js(C25) + ' },\n'
        '  "2025-career": { y2: false, career: true, ymax: 2000, ystep: 500, xmax: 34, xlabel: "Career games played", D: [], C: ' + js(o['career']) + ' }\n};')
s = sub1(s, r'const DATA = \{.*?\n\};', data)
open(sys.argv[3], 'w').write(finish(s))

# ---------------- running backs ----------------
s = body(sys.argv[2])
s = text_block(s, TXT['rb'])
R = o['rb']; act = [r for r in R if r.get('comps')]
for r in R: r['none'] = 'No games played'
s = set_list(s, idle([r for r in R if not r.get('comps')], 'no touches'))
K = ('car', 'ry', 'rec', 'cy', 'td', 'scr')
C = []
for x in sorted(act, key=lambda r: -r['line']['scr']):
    c, c2 = x['comps']
    C.append(dict(n=x['name'], t=x['team'], p=x['pick'], cum=x['cum'], l=[x['line'][k] for k in K],
                  c=dict(n=c['name'], y=c['year'], p=c['pick'], thru=[c['thru'][k] for k in K], g=c['full']['n'], yds=c['full']['scr'], cum=c['cum']),
                  c2=f"{c2['name']} ({c2['year']})"))
s = sub1(s, r'<script>window\.COMPS=.*?;</script>', '<script>window.COMPS=' + js(C) + ';</script>')
Drows = sorted(act, key=lambda r: -r['line']['scr'] / r['gp'])
s = sub1(s, r'const D = \[.*?\n\];', 'const D = [\n' + '\n'.join(
    row([r['name'], f"{r['team']} · #{r['pick']}", r['line']['scr'], r['gp'], r['tg'], r['line']['ry'], r['line']['cy']]) for r in Drows) + '\n];')
open(sys.argv[4], 'w').write(finish(s))
print('ok', len(open(sys.argv[3]).read()), len(open(sys.argv[4]).read()))
