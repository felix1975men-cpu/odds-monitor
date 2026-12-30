"""Ежедневное обновление журналов НХЛ (docs/nhl/edge.html и method.html).
Запуск из корня репозитория: python tools/nhl/daily.py [ГГГГ-ММ-ДД]
Шаги: закрыть прошлый день в обоих журналах -> внести новый день.
Повторный запуск безопасен: уже закрытое и уже внесённое не трогается."""
import os, re, sys, glob
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import settle as S, day as DY, t as T
MON = ['янв','фев','мар','апр','мая','июн','июл','авг','сен','окт','ноя','дек']
EDGE, METH, MSG = 'docs/nhl/edge.html', 'docs/nhl/method.html', 'data/nhl/msgs'

def results_rows():
    rows = []
    for f in sorted(glob.glob('data/nhl/results-*.csv')):
        rows += [l.rstrip('\n').split(',') for l in open(f, encoding='utf-8') if l.count(',') >= 7]
    return rows

def merged_results(path):
    with open(path, 'w', encoding='utf-8') as f:
        for f2 in sorted(glob.glob('data/nhl/results-*.csv')):
            f.write(open(f2, encoding='utf-8').read().rstrip('\n') + '\n')

def label_from_context(text):
    # матчи 00:00-05:59 UTC относятся к предыдущему игровому дню
    from datetime import date, timedelta
    m = re.search(r'\((\d\d)\.(\d\d) (\d\d):\d\d UTC\)', text)
    if not m: return None
    d = date(2028, int(m.group(2)), int(m.group(1)))
    if int(m.group(3)) < 6: d -= timedelta(days=1)
    return '%d %s' % (d.day, MON[d.month - 1])

def read_notes(date):
    p = 'notes/nhl/%s.md' % date
    if not os.path.exists(p): return {}
    txt = open(p, encoding='utf-8').read()
    m = re.search(r'МЕТКИ\n(.*?)\nКОНЕЦ', txt, re.S)
    out = {}
    for line in (m.group(1).splitlines() if m else []):
        parts = [x.strip() for x in line.split('|')]
        if len(parts) >= 4: out[parts[0]] = (parts[2], parts[3].replace('"', "'"))
    return out

def settle_edge(s, mov):
    labels = re.findall(r'\{d:"([^"]+)", games:\[', s)
    for lab in labels[:3]:
        i = s.index('{d:"%s", games:[' % lab); j = s.find('\n{d:"', i + 5)
        if 'undefined' in s[i:j if j > 0 else len(s)]:
            tmp = '/tmp/nhl_res.csv'; merged_results(tmp)
            s2 = S.settle(s, lab, tmp, mov)
            if s2 != s: print('edge: закрыт', lab)
            s = s2
    return s

def okdays(label):
    from datetime import date, timedelta
    dd, mm = label.split(); d0 = date(2028, MON.index(mm) + 1, int(dd))
    return {(d0 + timedelta(k)).strftime('%m-%d') for k in (0, 1)}

def settle_method(s):
    res = results_rows(); names = set()
    for r in res: names.update([r[3], r[4]])
    def total(code_game, label):
        h, a = code_game.split(' - ')
        try:
            H = S.full_of(DY.C[h], names); A = S.full_of(DY.C[a], names)
        except KeyError:
            return None
        ok = okdays(label)
        rr = [r for r in res if r[3] == H and r[4] == A and r[2][5:10] in ok]
        return int(rr[-1][5]) + int(rr[-1][6]) if rr else None
    def mk(m):
        tot = total(m.group(3), m.group(2))
        return m.group(0) if tot is None else '%s,tot:%d,' % (m.group(1), tot)
    s = re.sub(r'(\{d:"([^"]+)",g:"([A-Z]{3} - [A-Z]{3})",line:[\d.]+),(?=h:)', mk, s)
    for lab in re.findall(r'\{d:"([^"]+)", games:\[', s)[:3]:
        i = s.index('{d:"%s", games:[' % lab); j = s.index(']},', i); seg = s[i:j]
        def dv(m):
            tot = total(m.group(2), lab)
            if tot is None: return m.group(0)
            w = (tot > float(m.group(4))) == (m.group(3) == 'ТБ')
            return m.group(0) + ', tot:%d, res:"%s"' % (tot, 'W' if w else 'L')
        seg = re.sub(r'(\{g:"([A-Z]{3} - [A-Z]{3})", grp:"[^"]+", side:"(ТБ|ТМ)", line:([\d.]+))(?![\d.])(?!, tot)', dv, seg)
        s = s[:i] + seg + s[j:]
    return s

def add_method_day(s, label, totals_text, notes):
    if '{d:"%s", games:[' % label in s: return s
    g = T.parse(totals_text); rows = []; ver = []
    for name, line, r in g:
        ms = [T.verdict(x) for x in r]
        rows.append(' {d:"%s",g:"%s",line:%g,h:"%s",a:"%s",x:"%s"}' % (label, name, line, ms[0][0], ms[1][0], ms[2][0]))
        vs = [m[1] for m in ms]; p = vs.count('+'); side = 'ТБ' if p >= 2 else 'ТМ'
        grp = '3-0' if p in (0, 3) else '2-1'
        if grp == '3-0' or vs[0] == vs[2] == ('+' if side == 'ТБ' else '-'):
            ver.append((grp, side, name, line))
    k = s.index('\n];\n\nconst DAYS'); s = s[:k] + ',\n' + ',\n'.join(rows) + s[k:]
    order = {('2-1','ТБ'):0, ('2-1','ТМ'):1, ('3-0','ТБ'):2, ('3-0','ТМ'):3}
    ver.sort(key=lambda v: order[(v[0], v[1])])
    def card(v):
        gr, sd, n, l = v; e = ' {g:"%s", grp:"%s", side:"%s", line:%g' % (n, gr, sd, l)
        if n in notes: e += ', note:"%s", why:"%s"' % notes[n]
        return e + '}'
    blk = '{d:"%s", games:[\n%s\n]},\n' % (label, ',\n'.join(card(v) for v in ver))
    k = s.index('const DAYS = [\n') + len('const DAYS = [\n')
    print('method: внесён', label, 'вердиктов', len(ver))
    return s[:k] + blk + s[k:]

def add_notes(s, label, notes):
    """дописать пометки, если день уже внесён без них"""
    i = s.find('{d:"%s", games:[' % label)
    if i < 0 or not notes: return s
    j = s.index(']},', i); seg = s[i:j]
    for n, (nt, why) in notes.items():
        seg = re.sub(r'(\{g:"%s", grp:"[^"]+", side:"[^"]+", line:[\d.]+)(\})' % re.escape(n),
                     r'\1, note:"%s", why:"%s"\2' % (nt, why), seg)
    return s[:i] + seg + s[j:]

def main():
    date = sys.argv[1] if len(sys.argv) > 1 else datetime.now(timezone.utc).strftime('%Y-%m-%d')
    f = lambda n: os.path.join(MSG, '%s-%s.txt' % (date, n))
    mov = f('movement') if os.path.exists(f('movement')) else '/dev/null'
    edge = open(EDGE, encoding='utf-8').read(); meth = open(METH, encoding='utf-8').read()
    edge = settle_edge(edge, mov); meth = settle_method(meth)
    notes = read_notes(date)
    if os.path.exists(f('context')):
        ctx = open(f('context'), encoding='utf-8').read(); label = label_from_context(ctx)
        if label and '{d:"%s", games:[' % label not in edge and os.path.exists(f('digest')):
            blk, opp = DY.build(label, ctx, open(f('digest'), encoding='utf-8').read())
            k = edge.index('const DAYS = [\n') + len('const DAYS = [\n'); edge = edge[:k] + blk + edge[k:]
            k = edge.index('const OPP = {\n') + len('const OPP = {\n')
            edge = edge[:k] + ','.join('"%s":%g' % (a, b) for a, b in opp.items() if b) + ',\n' + edge[k:]
            print('edge: внесён', label)
        if label and os.path.exists(f('totals')):
            meth = add_method_day(meth, label, open(f('totals'), encoding='utf-8').read(), notes)
            meth = add_notes(meth, label, notes)
    else:
        print('контекста на', date, 'нет — только закрытие')
    open(EDGE, 'w', encoding='utf-8').write(edge); open(METH, 'w', encoding='utf-8').write(meth)

if __name__ == '__main__':
    main()
