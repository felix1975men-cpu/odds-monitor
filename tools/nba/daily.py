"""Ежедневное обновление журналов НБА (docs/nba/edge.html и docs/nba/method.html).
Запуск из корня репозитория: python3 tools/nba/daily.py [ГГГГ-ММ-ДД]
1) закрыть прошедшие дни в обоих журналах (счёт, W/L, CLV) по data/nba/results-*.csv
   и сообщению movement следующего дня;
2) внести новый день прогнозов из context (+ пояснения из notes/nba/ДАТА.md);
3) проставить ML/Total/HC из digest;
4) внести вердикты метода и MARKS из totals; таблицу для ответа пишет в /tmp/nba_table.txt.
Повторный запуск безопасен: уже закрытое и уже внесённое не трогается."""
import os, re, sys, glob, math, json
from datetime import datetime, timezone, timedelta, date as Date
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from alg import match, row

EDGE, METH, MSG = 'docs/nba/edge.html', 'docs/nba/method.html', 'data/nba/msgs'
MON = ['янв','фев','мар','апр','мая','июн','июл','авг','сен','окт','ноя','дек']
TZ = 2  # время в журнале — по Литве
phi = lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2)))
ABB = {'Atlanta Hawks':'ATL','Boston Celtics':'BOS','Brooklyn Nets':'BKN','Charlotte Hornets':'CHA','Chicago Bulls':'CHI','Cleveland Cavaliers':'CLE','Dallas Mavericks':'DAL','Denver Nuggets':'DEN','Detroit Pistons':'DET','Golden State Warriors':'GS','Houston Rockets':'HOU','Indiana Pacers':'IND','Los Angeles Clippers':'LAC','Los Angeles Lakers':'LAL','Memphis Grizzlies':'MEM','Miami Heat':'MIA','Milwaukee Bucks':'MIL','Minnesota Timberwolves':'MIN','New Orleans Pelicans':'NO','New York Knicks':'NY','Oklahoma City Thunder':'OKC','Orlando Magic':'ORL','Philadelphia 76ers':'PHI','Phoenix Suns':'PHX','Portland Trail Blazers':'POR','Sacramento Kings':'SAC','San Antonio Spurs':'SA','Toronto Raptors':'TOR','Utah Jazz':'UTAH','Washington Wizards':'WSH'}
FULL = {v: k for k, v in ABB.items()}
RU = {'Atlanta Hawks':'Атланта','Boston Celtics':'Бостон','Brooklyn Nets':'Бруклин','Charlotte Hornets':'Шарлотт','Chicago Bulls':'Чикаго','Cleveland Cavaliers':'Кливленд','Dallas Mavericks':'Даллас','Denver Nuggets':'Денвер','Detroit Pistons':'Детройт','Golden State Warriors':'Голден Стейт','Houston Rockets':'Хьюстон','Indiana Pacers':'Индиана','Los Angeles Clippers':'Клипперс','Los Angeles Lakers':'Лейкерс','Memphis Grizzlies':'Мемфис','Miami Heat':'Майами','Milwaukee Bucks':'Милуоки','Minnesota Timberwolves':'Миннесота','New Orleans Pelicans':'Новый Орлеан','New York Knicks':'Нью-Йорк','Oklahoma City Thunder':'Оклахома-Сити','Orlando Magic':'Орландо','Philadelphia 76ers':'Филадельфия','Phoenix Suns':'Финикс','Portland Trail Blazers':'Портленд','Sacramento Kings':'Сакраменто','San Antonio Spurs':'Сан-Антонио','Toronto Raptors':'Торонто','Utah Jazz':'Юта','Washington Wizards':'Вашингтон'}
ORDER = ['2-1 ТБ', '2-1 ТМ', '3-0 ТБ', '3-0 ТМ']


def full(n, pool=None):
    n = n.strip(); c = [f for f in (pool or ABB) if f.startswith(n)]
    if len(c) != 1: raise KeyError(n)
    return c[0]


def msg(day, name):
    p = os.path.join(MSG, '%s-%s.txt' % (day, name))
    if not os.path.exists(p): return None
    # метки частей «(1/2)» от разбивки длинных сообщений убираем
    return re.sub(r'\n+\(\d+/\d+\)\n+', '\n', open(p, encoding='utf-8').read())


def label(day):
    y, m, d = map(int, day.split('-')); return '%d %s' % (d, MON[m - 1])


def nextday(day):
    return (Date.fromisoformat(day) + timedelta(1)).isoformat()


# ---------- результаты ----------

def scores(day):
    """{home: (hs, as, away)} для игрового дня day (дата США): начало от day 12:00 до day+1 12:00 UTC"""
    lo = datetime.fromisoformat(day + 'T12:00:00+00:00'); hi = lo + timedelta(1); out = {}
    for f in sorted(glob.glob('data/nba/results-*.csv')):
        for l in open(f, encoding='utf-8').read().splitlines()[1:]:
            p = l.split(',')
            if len(p) < 8: continue
            try: t = datetime.fromisoformat(p[2].replace('Z', '+00:00'))
            except ValueError: continue
            if lo <= t < hi: out[p[3]] = (int(p[5]), int(p[6]), p[4])
    return out


def closings(text):
    """{home: (mlH, mlA, totLine, over, under, hcLineHome, hcH, hcA)} из сообщения movement"""
    R = {}
    if not text: return R
    body = text.split('отсеяно')[0]
    for blk in re.split(r'\n(?=\S[^\n]* - )', body):
        ls = [l for l in blk.split('\n') if l.strip()]
        if not ls or ' - ' not in ls[0] or ls[0].startswith((' ', '🏀')): continue
        H, A = [x.strip() for x in ls[0].split(' - ', 1)]
        if H not in ABB or A not in ABB: continue
        ml = {}; T = {}; hc = {}
        for l in ls[1:]:
            x = re.match(r"\s+ML (.+?)\s+([\d.]+)>([\d.]+)", l)
            if x: ml[full(x.group(1), [H, A])] = float(x.group(3))
            x = re.match(r"\s+T (Over|Under) ([\d.]+)(?:>([\d.]+))?\s+([\d.]+)>([\d.]+)", l)
            if x: T[x.group(1)] = (float(x.group(3) or x.group(2)), float(x.group(5)))
            x = re.match(r"\s+F (.+?)\s+([+-][\d.]+)(?:>([+-][\d.]+))?\s+([\d.]+)>([\d.]+)", l)
            if x: hc[full(x.group(1), [H, A])] = (float(x.group(3) or x.group(2)), float(x.group(5)))
        R[H] = (ml.get(H), ml.get(A), T.get('Over', (None,))[0], T.get('Over', (0, None))[1],
                T.get('Under', (0, None))[1], hc.get(H, (None,))[0], hc.get(H, (0, None))[1], hc.get(A, (0, None))[1])
    return R


def day_bounds(s, day):
    a = s.find("{d:'%s', games:[" % day)
    if a < 0: return None
    b = s.find("\n  {d:'", a + 5)
    if b < 0: b = s.index("\n];\n\nconst CATS")
    return a, b


def settle_edge(s, day, SC, CL):
    bb = day_bounds(s, day)
    if not bb: return s, []
    a, b = bb; out = []; cur = None; st = []
    for line in s[a:b].split('\n'):
        m = re.match(r"\s*\{home:'([^']+)', away:'([^']+)'", line)
        if m: cur = m.group(1) if m.group(1) in SC and SC[m.group(1)][2] == m.group(2) else None
        if cur:
            hs, as_, _ = SC[cur]; tot = hs + as_
            mlh, mla, tl, to, tu, hl, hho, hao = CL.get(cur, (None,) * 8)
            if "why:'" in line and "score:''" in line:
                i = line.index("', score:'")
                line = line[:i] + " Итог %d:%d, тотал %d." % (hs, as_, tot) + line[i:]
                line = line.replace("score:''", "score:'%d:%d'" % (hs, as_), 1)
            mm = re.search(r"\{m:'(ML|Total|HC)', sel:'([^']+)', odds:([\d.]+), close:null, opp:([\d.]+), res:'pending'\}", line)
            if mm:
                k, sel, odds, opp = mm.groups()
                if k == 'ML':
                    home = (sel == cur); res = 'win' if (hs > as_) == home else 'loss'; close = mlh if home else mla
                elif k == 'Total':
                    over = sel.startswith('Over'); L = float(sel.split()[1])
                    res = 'push' if tot == L else ('win' if (tot > L) == over else 'loss')
                    close = (to if over else tu) if L == tl else None
                else:
                    x = re.match(r"(.+) ([+-][\d.]+)$", sel); team, L = x.group(1), float(x.group(2)); home = (team == cur)
                    r = ((hs - as_) if home else (as_ - hs)) + L
                    res = 'push' if r == 0 else ('win' if r > 0 else 'loss')
                    cl = None if hl is None else (hl if home else -hl)
                    close = (hho if home else hao) if cl == L else None
                cs = 'null' if close is None else '%.2f' % close
                line = line.replace(mm.group(0), "{m:'%s', sel:'%s', odds:%s, close:%s, opp:%s, res:'%s'}" % (k, sel, odds, cs, opp, res))
                st.append((cur, k, res))
        out.append(line)
    return s[:a] + '\n'.join(out) + s[b:], st


def settle_method(t, day, SC):
    done = []
    def fix(m):
        h, aw, line, cat = m.group(2), m.group(3), float(m.group(4)), m.group(5)
        if h not in SC or SC[h][2] != aw: return m.group(0)
        tt = SC[h][0] + SC[h][1]; r = 'win' if (tt > line) == cat.endswith('ТБ') else 'loss'
        done.append((ABB[h], ABB[aw], line, cat, tt, r))
        return m.group(1) + "total:%d, res:'%s'" % (tt, r)
    a = t.find("{d:'%s', v:[" % day)
    if a >= 0:
        b = t.index(']}', a)
        seg = re.sub(r"(\{home:'([^']+)', away:'([^']+)', line:([\d.]+), cat:'([^']+)', q:true, h:\{[^}]*\}, a:\{[^}]*\}, x:\{[^}]*\}, )total:null, res:'pending'",
                     fix, t[a:b])
        t = t[:a] + seg + t[b:]
    lb = label(day)
    for h, (hs, as_, a2) in SC.items():
        if h in ABB and a2 in ABB:
            g = '%s - %s' % (ABB[h], ABB[a2])
            t = re.sub(r'(\{d:"%s",g:"%s",line:[\d.]+),(h:)' % (lb, g), lambda m: m.group(1) + ',tot:%d,' % (hs + as_) + m.group(2), t)
    return t, done


# ---------- новый день: прогнозы ----------

def parse_context(text):
    G = []
    for blk in re.split(r'\n(?=[A-Z]+ - [A-Z]+\s+\(\d)', text):
        m = re.match(r"([A-Z]+) - ([A-Z]+)\s+\((\d\d)\.(\d\d) (\d\d):(\d\d) UTC\)", blk.strip())
        if not m: continue
        b = re.search(r"база: хозяева ([\d.]+) \+ гости ([\d.]+) = ([\d.]+)", blk)
        if not b: continue
        hh, mi = int(m.group(5)), int(m.group(6)) // 30 * 30
        t = (datetime(2026, 1, 1, hh, mi) + timedelta(hours=TZ)).strftime('%H:%M')
        G.append((FULL[m.group(1)], FULL[m.group(2)], t, float(b.group(1)), float(b.group(2)), float(b.group(3))))
    return G


def read_notes(day):
    p = 'notes/nba/%s.md' % day
    if not os.path.exists(p): return {}
    m = re.search(r'ПОЯСНЕНИЯ\n(.*?)\nКОНЕЦ', open(p, encoding='utf-8').read(), re.S)
    out = {}
    for l in (m.group(1).splitlines() if m else []):
        if '|' in l:
            k, v = l.split('|', 1); out[k.strip()] = v.strip().replace("'", '’').replace('\\', '')
    return out


def add_forecasts(s, day, ctx, notes):
    if "{d:'%s', games:[" % day in s: return s, 0
    rows = []
    for h, aw, t, ph, pa, pr in parse_context(ctx):
        mg = round(ph - pa, 1); pH = round(phi(mg / 12) * 100)
        d = '0.0' if mg == 0 else '%s%.1f' % ('+' if mg > 0 else '−', abs(mg))
        tx = notes.get('%s - %s' % (ABB[h], ABB[aw])) or ('Формула в пользу %s.' % ('хозяев' if mg > 0 else 'гостей'))
        why = "Формула: %.1f против %.1f, разница %s. %s Прогноз тотала %.1f." % (ph, pa, d, tx, pr)
        rows.append("    {home:'%s', away:'%s', t:'%s', why:'%s', score:'', pH:%d, mH:null, proj:%.1f, line:null, picks:[]}" % (h, aw, t, why, pH, pr))
    if not rows: return s, 0
    b = s.index("\n];\n\nconst CATS")
    return s[:b].rstrip() + ",\n  {d:'%s', games:[\n" % day + ",\n".join(rows) + "\n  ]}" + s[b:], len(rows)


def parse_digest(dg):
    D = {}
    for blk in re.split(r'\n(?=\S[^\n]* — [^\n]*\(\d\d\.)', dg):
        m = re.match(r"\s*(.+?) — (.+?)  \(", blk.strip('\n'))
        if not m or m.group(1).strip() not in ABB: continue
        H, A = m.group(1).strip(), m.group(2).strip()
        pr = {}; fr = {}; tot = {}; hc = {}
        for l in blk.split('\n'):
            x = re.match(r"\s+([A-Za-z0-9 .]+?): ([\d.]+) \(.*?\| pin (?:[\d.]+ → fair ([\d.]+)|-)", l)
            if x and not l.strip().startswith(('T ', 'F ')):
                t = H if H.startswith(x.group(1)) else A
                pr[t] = float(x.group(2)); fr[t] = float(x.group(3)) if x.group(3) else None
            x = re.match(r"\s+T (Over|Under) \+([\d.]+): ([\d.]+)", l)
            if x: tot[x.group(1)] = (float(x.group(2)), float(x.group(3)))
            x = re.match(r"\s+F (.+?) ([+-][\d.]+): ([\d.]+)", l)
            if x:
                t = H if H.startswith(x.group(1).strip()) else A
                hc[t] = (float(x.group(2)), float(x.group(3)))
        if H not in pr or A not in pr or 'Over' not in tot or 'Under' not in tot or H not in hc or A not in hc:
            print('digest: неполные рынки', H); continue
        fair = fr[H] if fr.get(H) and fr.get(A) else (1 / pr[H] + 1 / pr[A]) / (1 / pr[H])
        D[H] = (A, fair, pr[H], pr[A], tot['Over'][0], tot['Over'][1], tot['Under'][1], hc[H][0], hc[H][1], hc[A][1])
    return D


def add_picks(s, day, dg):
    bb = day_bounds(s, day)
    if not bb: return s, 0
    a, b = bb; D = parse_digest(dg); out = []; n = 0
    for ln in s[a:b].split('\n'):
        m = re.match(r"\s*\{home:'([^']+)', away:'([^']+)'", ln)
        if m and m.group(1) in D and D[m.group(1)][0] == m.group(2) and 'picks:[]' in ln:
            h = m.group(1); aw, fair, mlh, mla, L, ov, un, hl, hho, hao = D[h]; rh, ra = RU[h], RU[aw]
            x = re.search(r"Формула: ([\d.]+) против ([\d.]+)", ln); ph = float(x.group(1)); pa = float(x.group(2))
            proj = float(re.search(r"proj:([\d.]+)", ln).group(1)); marg = round(ph - pa, 1)
            raw = phi(marg / 12); pH = round(raw * 100); mH = round(100 / fair)
            if raw > 1 / fair: msel, mo, mp, txt = h, mlh, mla, "ML %s: моя оценка %d%% против рынка %d%%." % (rh, pH, mH)
            else: msel, mo, mp, txt = aw, mla, mlh, "ML %s: моя оценка %d%% против рынка %d%%." % (ra, 100 - pH, 100 - mH)
            sumb = ph + pa
            if proj > L or (proj == L and sumb > L): tsel, to, tp = 'Over %s' % L, ov, un
            else: tsel, to, tp = 'Under %s' % L, un, ov
            ttx = "%s: проекция %.1f против линии %s." % (tsel, proj, L)
            if proj == L: ttx = "%s: проекция %.1f равна линии, по базам %.1f." % (tsel, proj, sumb)
            if marg + hl > 0: sg = ('+' if hl > 0 else '-') + str(abs(hl)); hsel, ho, hp, ht = h + ' ' + sg, hho, hao, rh
            else: sg = ('+' if -hl > 0 else '-') + str(abs(hl)); hsel, ho, hp, ht = aw + ' ' + sg, hao, hho, ra
            hx = "Фора %s %s: прогнозная разница %s%.1f." % (ht, sg, '+' if marg > 0 else '−', abs(marg))
            ln = ln.replace(" Прогноз тотала %.1f.'" % proj, " Прогноз тотала %.1f. %s %s %s'" % (proj, txt, ttx, hx), 1)
            ln = ln.replace("mH:null, proj:%.1f, line:null, picks:[]}" % proj,
                            "mH:%d, proj:%.1f, line:%s, picks:[\n      {m:'ML', sel:'%s', odds:%.2f, close:null, opp:%.2f, res:'pending'},\n      {m:'Total', sel:'%s', odds:%.2f, close:null, opp:%.2f, res:'pending'},\n      {m:'HC', sel:'%s', odds:%.2f, close:null, opp:%.2f, res:'pending'}]}" % (mH, proj, L, msel, mo, mp, tsel, to, tp, hsel, ho, hp), 1)
            n += 1
        out.append(ln)
    return s[:a] + '\n'.join(out) + s[b:], n


# ---------- метод по тоталам ----------

def parse_totals(text):
    t = text.split('метод по тоталам', 1)[1]
    out = []; lines = t.split('\n'); i = 0
    while i < len(lines):
        m = re.match(r"\s*\d+\. (.+?) - (.+?)\s+(\d\d:\d\d)\s+тотал ([\d.]+)", lines[i])
        if m:
            seqs = []; j = i + 1
            while len(seqs) < 3 and j < len(lines):
                if re.match(r"\s*(\S+ )?(дома|гости|очные) ?\S* ?\(", lines[j]):
                    k = j + 1
                    while not lines[k].strip(): k += 1
                    seqs.append(re.sub(r'[^+\-]', '', lines[k])); j = k + 1
                else: j += 1
            out.append((m.group(1), m.group(2), m.group(3), float(m.group(4)), *seqs)); i = j
        else: i += 1
    return out


def add_method(t, day, text):
    G = parse_totals(text); lb = label(day); vr = []; mr = []; table = []; ver = []
    for home, away, tm, line, h, a_, x in G:
        vh, va, vx, sg, n, q = match(h, a_, x)
        cat = '%d-%d %s' % (n, 3 - n, 'ТБ' if sg == '+' else 'ТМ')
        V = [''.join(row(z)[1]) for z in (h, a_, x)]
        g = '%s - %s' % (ABB[home], ABB[away])
        table.append('| %s (%s) | `%s/%s` | `%s/%s` | `%s/%s` | %s%s |' % (g, line, V[0], '+' if vh == '+' else '−', V[1], '+' if va == '+' else '−', V[2], '+' if vx == '+' else '−', cat, '' if q else ' мимо'))
        if q:
            ver.append({'g': g, 'cat': cat, 'line': line, 'start_utc': tm})
            mr.append('  {d:"%s",g:"%s",line:%s,h:"%s",a:"%s",x:"%s"}' % (lb, g, line, V[0], V[1], V[2]))
            vr.append((cat, "    {home:'%s', away:'%s', line:%s, cat:'%s', q:true, h:{c:'%s',v:'%s'}, a:{c:'%s',v:'%s'}, x:{c:'%s',v:'%s'}, total:null, res:'pending'}" % (home, away, line, cat, V[0], vh, V[1], va, V[2], vx)))
    added = False
    if "{d:'%s', v:[" % day not in t and vr:
        vr.sort(key=lambda z: ORDER.index(z[0]))
        i = t.index("\n];\n\nconst ORDER")
        t = t[:i] + ",\n  {d:'%s', v:[\n" % day + ",\n".join(v for _, v in vr) + "\n  ]}" + t[i:]
        j = t.index('{d:"15 ноя"'); k = t.index('\n];', j)
        t = t[:k] + ",\n" + ",\n".join(mr) + t[k:]
        added = True
    ver.sort(key=lambda v: ORDER.index(v['cat']))
    return t, table, ver, added, len(G)


def main():
    day = sys.argv[1] if len(sys.argv) > 1 else datetime.now(timezone.utc).strftime('%Y-%m-%d')
    s = open(EDGE, encoding='utf-8').read(); t = open(METH, encoding='utf-8').read()
    rep = {'date': day}
    # 1) закрытие: все дни журнала с ожидающими исходами за последние 5 дней
    sett = []
    for d in sorted(set(re.findall(r"\{d:'(\d{4}-\d\d-\d\d)', games:\[", s)))[-5:]:
        if d >= day: continue
        SC = scores(d)
        if not SC: continue
        CL = closings(msg(nextday(d), 'movement'))
        s, st = settle_edge(s, d, SC, CL)
        t, dn = settle_method(t, d, SC)
        if st or dn:
            sett.append({'day': d, 'edge': len(st), 'edge_win': sum(x[2] == 'win' for x in st),
                         'edge_push': sum(x[2] == 'push' for x in st), 'closes': len(CL), 'method': dn})
            print('закрыт', d, 'пиков', len(st), 'вердиктов', len(dn))
    rep['settled'] = sett
    # 2-3) прогнозы и цены
    ctx = msg(day, 'context'); dg = msg(day, 'digest'); tot = msg(day, 'totals')
    if ctx:
        s, n = add_forecasts(s, day, ctx, read_notes(day)); rep['forecasts'] = n
        if n: print('прогнозы внесены:', n)
    if dg:
        s, n = add_picks(s, day, dg); rep['picks'] = n
        if n: print('цены внесены:', n)
    # 4) метод
    if tot:
        t, table, ver, added, ng = add_method(t, day, tot)
        rep.update(table=table, verdicts=ver, method_added=added, method_games=ng)
        open('/tmp/nba_table.txt', 'w', encoding='utf-8').write(
            '| Матч | дома | гости | очные | Итог |\n|---|---|---|---|---|\n' + '\n'.join(table) + '\n')
        if dg:
            D = parse_digest(dg); diffs = []
            for home, away, tm, line, *_ in parse_totals(tot):
                if home in D and D[home][4] != line:
                    diffs.append('%s - %s: %s против %s' % (ABB[home], ABB[away], line, D[home][4]))
            rep['line_diffs'] = diffs
        print('метод: матчей', ng, 'вердиктов', len(ver), '(внесены)' if added else '(уже были)' if ver else '')
    # итоги метода за сезон по категориям
    rr = re.findall(r"cat:'([^']+)', q:true, .*?res:'(win|loss)'", t)
    rep['season'] = {c: [sum(1 for x in rr if x == (c, 'win')), sum(1 for x in rr if x == (c, 'loss'))] for c in ORDER}
    rep['season_all'] = [sum(1 for x in rr if x[1] == 'win'), sum(1 for x in rr if x[1] == 'loss')]
    # пропуски
    rep['missing'] = [n for n in ('results', 'movement', 'context', 'digest', 'totals') if not msg(day, n)]
    open(EDGE, 'w', encoding='utf-8').write(s); open(METH, 'w', encoding='utf-8').write(t)
    json.dump(rep, open('/tmp/nba_report.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('нет сообщений:', ', '.join(rep['missing']) or '—')


if __name__ == '__main__':
    main()
