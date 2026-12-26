#!/usr/bin/env python3
"""
nhl_totals.py — 10:00 UTC.
Строки метода по тоталам: дома / гости / очные, плюсы и минусы против
сегодняшней линии. Глубина 60 с добором из прошлых сезонов.
Линия — консенсус книг из снапшота, только .5, якорь от 2 книг.

Снимок даёт ПОЛНЫЕ имена команд ("Carolina Hurricanes"), а api-web
понимает только коды ("CAR"). Соответствие берётся из /standings/now,
без учёта акцентов, иначе "Montréal Canadiens" не сходится.

Считаются регулярка И плей-офф; не считается только предсезонка.
Очные тянутся вглубь, пока API отдаёт сезоны: на своей площадке пара
встречается 1-2 раза за сезон, и на трёх сезонах строка упиралась в 5-6
знаков. Строки дома/гости набирают свои 60 за пару сезонов, поэтому
для гостей вглубь не лезем — только для хозяев, чьи игры нужны и очным.

Тотал — по финальному счёту, с ОТ и буллитами.

Вердикты строк считает сам скрипт — пять критериев, большинство:
  1 суммы знаков; 2 проход через текущую длину серии;
  3 серия после противоположной серии той же длины (строго);
  4 серия после прошлой серии того же знака (точно, затем >=);
  5 свободная рифма (хвост от 2 знаков, копия без наложения на хвост).
Нет прецедента или ничья внутри критерия — продолжаем текущую серию.
«Поезд ушёл»: серии короче текущей длины не считаются.
Матч: 3-0 — проход; 2-1 — только если согласны дома и очные.
Результат сохраняется в data/nhl/verdicts/ГГГГ-ММ-ДД.json для агента.
Env: TG_TOKEN, TG_CHAT_ID
"""

import os
import csv
import json
import unicodedata
import urllib.request
import urllib.parse
import urllib.error
from datetime import datetime, timezone, timedelta

BASE = "https://api-web.nhle.com/v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

WINDOW_H = 30
DEPTH = 60            # глубина строк дома / в гостях
H2H_DEPTH = 60        # потолок очных
MIN_BOOKS = 2
MAX_SEASONS = 25      # предохранитель на обход вглубь
EMPTY_STOP = 2        # столько подряд пустых сезонов — и хватит
COUNT_TYPES = (2, 3)  # регулярка и плей-офф; 1 — предсезонка, не берём
TG_CHUNK = 3800


MSG_NAME = "totals"
def _save(text):
    # копия сообщения в репозиторий, чтобы агент читал данные без Telegram
    try:
        d = os.path.join("data", "nhl", "msgs")
        os.makedirs(d, exist_ok=True)
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with open(os.path.join(d, "%s-%s.txt" % (day, MSG_NAME)), "a", encoding="utf-8") as f:
            f.write(text + "\n\n")
    except Exception as e:
        print("save copy failed: %s" % e)


def _post(text):
    _save(text)
    url = "https://api.telegram.org/bot%s/sendMessage" % os.environ["TG_TOKEN"]
    data = urllib.parse.urlencode({
        "chat_id": os.environ["TG_CHAT_ID"],
        "text": text,
        "disable_web_page_preview": "true",
    }).encode()
    urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=30).read()


def chunks(text, size=TG_CHUNK):
    out, buf = [], ""
    for line in text.split("\n"):
        if len(buf) + len(line) + 1 > size and buf:
            out.append(buf)
            buf = line
        else:
            buf = line if not buf else buf + "\n" + line
    if buf:
        out.append(buf)
    return out


def tg_send(text):
    parts = chunks(text)
    try:
        for i, part in enumerate(parts, 1):
            suffix = "" if len(parts) == 1 else "\n\n(%d/%d)" % (i, len(parts))
            _post(part + suffix)
    except Exception as e:
        print("Telegram send failed: %s" % e)
        raise


def api(path):
    req = urllib.request.Request(BASE + urllib.parse.quote(path, safe="/?=&"))
    req.add_header("User-Agent", UA)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        print("HTTP %s on %s" % (e.code, path))
    except Exception as e:
        print("failed %s: %s" % (path, e))
    return None


def fnum(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def parse_iso(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def txt(v):
    if isinstance(v, dict):
        return v.get("default") or "?"
    return v if v else "?"


def abbrev(d):
    return txt(d.get("abbrev")) if isinstance(d, dict) else "?"


def norm(s):
    """Ключ для сравнения имён: без акцентов, без регистра и лишних пробелов."""
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.lower().split())


# ---------- имя команды -> код ----------

_codes = None


def team_codes():
    """{нормализованное имя: код}. Из standings — там и полное имя, и код."""
    global _codes
    if _codes is not None:
        return _codes
    _codes = {}
    js = api("/standings/now")
    for t in (js or {}).get("standings", []):
        code = txt(t.get("teamAbbrev"))
        if not code or code == "?":
            continue
        for key in ("teamName", "teamCommonName", "teamPlaceName"):
            nm = txt(t.get(key))
            if nm and nm != "?":
                _codes[norm(nm)] = code
        _codes[norm(code)] = code
    return _codes


def code_of(name):
    """Код команды по имени из снимка, иначе None."""
    m = team_codes()
    n = norm(name)
    if n in m:
        return m[n]
    for k, v in m.items():
        if k and (k in n or n in k):
            return v
    parts = n.split()
    if parts and parts[-1] in m:
        return m[parts[-1]]
    return None


# ---------- игры команд ----------

_season_cache = {}
_walked = {}


def season_games(code, season):
    """Сыгранные матчи команды за один сезон, без предсезонки."""
    key = (code, season)
    if key not in _season_cache:
        js = api("/club-schedule-season/%s/%s" % (code, season))
        games = [g for g in (js or {}).get("games", [])
                 if g.get("gameState") in ("FINAL", "OFF")
                 and g.get("gameType") in COUNT_TYPES]
        games.sort(key=lambda g: g.get("gameDate", ""))
        _season_cache[key] = (games, js or {})
    return _season_cache[key][0]


def current_season(code):
    js = api("/club-schedule-season/%s/now" % code)
    if js:
        _season_cache[(code, "now")] = (
            [g for g in js.get("games", [])
             if g.get("gameState") in ("FINAL", "OFF")
             and g.get("gameType") in COUNT_TYPES],
            js)
        c = js.get("currentSeason")
        if c:
            return int(c)
    now = datetime.now(timezone.utc)
    start = now.year if now.month >= 8 else now.year - 1
    return int("%d%d" % (start, start + 1))


def walk(code, need=None, want=None):
    """Матчи команды от свежих к старым, по сезонам вглубь.

    need — сколько подходящих матчей достаточно (None = пока API отдаёт).
    want(g) — фильтр, по которому считается достаточность.
    Возвращает список по возрастанию даты."""
    cached = _walked.get(code)
    if cached is not None and (need is None or cached[1] is None):
        return cached[0]

    s = current_season(code)
    out, empties = [], 0
    for i in range(MAX_SEASONS + 1):
        sid = s - 10001 * i
        games = season_games(code, "now") if i == 0 else season_games(code, str(sid))
        if not games:
            empties += 1
            if empties >= EMPTY_STOP and i > 0:
                break
            continue
        empties = 0
        out = games + out
        if need is not None and want is not None:
            if sum(1 for g in out if want(g)) >= need:
                break
    _walked[code] = (out, need)
    return out


def total_of(g):
    h = (g.get("homeTeam") or {}).get("score")
    a = (g.get("awayTeam") or {}).get("score")
    if h is None or a is None:
        return None
    return h + a


def marks(games, line):
    """+ тотал выше линии, - ниже. Строка группами по пять."""
    syms = []
    for g in games:
        t = total_of(g)
        if t is None:
            continue
        syms.append("+" if t > line else "-")
    grouped = " ".join(["".join(syms[i:i + 5]) for i in range(0, len(syms), 5)])
    return grouped, syms


def row_home(code, line):
    at_home = lambda g: abbrev(g.get("homeTeam", {})) == code
    g = [x for x in walk(code) if at_home(x)]
    return marks(g[-DEPTH:], line)


def row_away(code, line):
    at_away = lambda g: abbrev(g.get("awayTeam", {})) == code
    g = [x for x in walk(code, need=DEPTH, want=at_away) if at_away(x)]
    return marks(g[-DEPTH:], line)


def row_h2h(home_code, away_code, line):
    g = [x for x in walk(home_code)
         if abbrev(x.get("homeTeam", {})) == home_code
         and abbrev(x.get("awayTeam", {})) == away_code]
    return marks(g[-H2H_DEPTH:], line)


# ---------- вердикт строки: пять критериев ----------

def opp(s):
    return "-" if s == "+" else "+"


def runs_of(syms):
    """[(знак, длина), ...] слева направо."""
    out = []
    for s in syms:
        if out and out[-1][0] == s:
            out[-1][1] += 1
        else:
            out.append([s, 1])
    return [(s, n) for s, n in out]


def decide(further, stopped, cur):
    """Дальше > остановились — продолжаем; иначе ломаем; ничья — продолжаем."""
    if further == stopped:
        return cur
    return cur if further > stopped else opp(cur)


def crit_sums(syms, cur):
    p, m = syms.count("+"), syms.count("-")
    if p == m:
        return cur
    return "+" if p > m else "-"


def crit_pass(runs, cur, L):
    """2: прошлые серии текущего знака, дошедшие до L — пошли ли дальше."""
    past = [n for s, n in runs[:-1] if s == cur and n >= L]
    return decide(sum(1 for n in past if n > L), sum(1 for n in past if n == L), cur)


def follow_votes(lengths, cur, L):
    usable = [m for m in lengths if m >= L]          # поезд ушёл
    return decide(sum(1 for m in usable if m > L), sum(1 for m in usable if m == L), cur)


def crit_after_opp(runs, cur, L):
    """3: что шло после противоположной серии РОВНО той же длины."""
    if len(runs) < 2:
        return cur
    P = runs[-2][1]
    last = len(runs) - 2                              # индекс последней законченной серии
    nxt = [runs[i + 1][1] for i in range(0, last)
           if runs[i][0] != cur and runs[i][1] == P and i + 1 <= last]
    return follow_votes(nxt, cur, L)


def crit_after_same(runs, cur, L):
    """4: что шло после прошлой серии того же знака (точно, затем >=)."""
    if len(runs) < 3:
        return cur
    Q = runs[-3][1]
    last = len(runs) - 2
    def collect(ok):
        return [runs[i + 2][1] for i in range(0, last)
                if runs[i][0] == cur and ok(runs[i][1]) and i + 2 <= last]
    exact = [m for m in collect(lambda n: n == Q) if m >= L]
    if exact:
        return follow_votes(exact, cur, L)
    return follow_votes(collect(lambda n: n >= Q), cur, L)


def crit_rhyme(syms, cur):
    """5: самый длинный хвост (от 2 знаков) с копией в первых N-L знаках."""
    N = len(syms)
    for L5 in range(N // 2, 1, -1):
        tail = syms[N - L5:]
        # копия syms[j:j+L5] целиком в первых N-L5 знаках, за ней есть знак
        follow = [syms[j + L5] for j in range(0, N - 2 * L5 + 1)
                  if syms[j:j + L5] == tail]
        if follow:
            p, m = follow.count("+"), follow.count("-")
            if p == m:
                return cur
            return "+" if p > m else "-"
    return cur


def row_verdict(syms):
    """(пять отметок, вердикт) или (None, None) для пустой строки."""
    if not syms:
        return None, None
    runs = runs_of(syms)
    cur, L = runs[-1]
    c = [crit_sums(syms, cur), crit_pass(runs, cur, L), crit_after_opp(runs, cur, L),
         crit_after_same(runs, cur, L), crit_rhyme(syms, cur)]
    v = "+" if c.count("+") >= 3 else "-"
    return "".join(c), v


def match_verdict(vh, va, vq):
    """Голосование трёх строк. Возвращает (счёт, сторона, проходит)."""
    vs = [vh, va, vq]
    if None in vs:
        return None, None, False
    p = vs.count("+")
    side = "ТБ" if p >= 2 else "ТМ"
    if p in (0, 3):
        return "3-0", side, True
    return "2-1", side, vh == vq


def save_verdicts(now, games):
    d = os.path.join("data", "nhl", "verdicts")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, "%s.json" % now.strftime("%Y-%m-%d"))
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"generated_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                   "sport": "nhl", "games": games}, f, ensure_ascii=False, indent=1)
    print("saved %s" % path)


def main():
    now = datetime.now(timezone.utc)
    lines = {}
    best = {}
    for back in (1, 0):
        path = os.path.join("data", "nhl", "%s.csv" % (now - timedelta(days=back)).strftime("%Y-%m-%d"))
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r.get("mode") in ("live", "closing") or r.get("market") != "totals":
                    continue
                k = (r["event_id"], r["book"], r.get("point", ""))
                prev = best.get(k)
                if prev is None or r["snapshot_utc"] > prev["snapshot_utc"]:
                    best[k] = r

    ev = {}
    for r in best.values():
        p = fnum(r.get("point"))
        if p is None or p == int(p):      # целые не берём
            continue
        e = ev.setdefault(r["event_id"], {"home": r.get("home", ""), "away": r.get("away", ""),
                                          "start": r.get("commence_utc", ""), "books": {}})
        e["books"].setdefault(p, set()).add(r["book"])
    for eid, e in ev.items():
        if not e["books"]:
            continue
        line, bs = max(e["books"].items(), key=lambda kv: (len(kv[1]), -kv[0]))
        if len(bs) >= MIN_BOOKS:
            lines[eid] = (e["home"], e["away"], e["start"], line)

    items = []
    hi = now + timedelta(hours=WINDOW_H)
    for eid, (home, away, start, line) in lines.items():
        try:
            t = parse_iso(start)
        except Exception:
            continue
        if now <= t <= hi:
            items.append((t, home, away, line))
    items.sort()

    head = "\U0001F3D2 NHL — метод по тоталам\n%s UTC  |  матчей: %d\nлиния = консенсус книг, только .5, якорь от %d кн\nдома/гости — %d с добором  |  очные — на площадке хозяев, вся доступная история\nрегулярка и плей-офф, без предсезонки  |  старые слева, свежие справа\n" % (
        now.strftime("%Y-%m-%d %H:%M"), len(items), MIN_BOOKS, DEPTH)
    if not items:
        tg_send(head + "\nматчей с линией .5 в окне нет")
        return

    blocks, table, saved = [], [], []
    for i, (t, home, away, line) in enumerate(items, 1):
        hc, ac = code_of(home), code_of(away)
        b = ["\n%2d. %s - %s  %s   тотал %g" % (i, home, away, t.strftime("%H:%M"), line)]
        if not hc or not ac:
            miss = ", ".join(x for x, c in ((home, hc), (away, ac)) if not c)
            b.append("    код команды не определён: %s — строки не построены" % miss)
            blocks.append("\n".join(b))
            continue

        rows = {}
        for key, label, (s, raw) in (
                ("home", "%s дома" % hc, row_home(hc, line)),
                ("away", "%s гости" % ac, row_away(ac, line)),
                ("h2h", "очные дом", row_h2h(hc, ac, line))):
            cr, v = row_verdict(raw)
            rows[key] = {"seq": "".join(raw), "n": len(raw), "crit": cr, "verdict": v}
            b.append("    %s (%d)   %s" % (label, len(raw), ("%s/%s" % (cr, v)) if cr else "—"))
            b.append("      " + (s or "нет игр"))

        score, side, ok = match_verdict(rows["home"]["verdict"], rows["away"]["verdict"],
                                        rows["h2h"]["verdict"])
        itog = "нет данных" if not score else "%s %s%s" % (score, side, "" if ok else " мимо")
        b.append("    итог: " + itog)
        blocks.append("\n".join(b))

        cell = lambda r: ("%s/%s" % (r["crit"], r["verdict"])) if r["crit"] else "—"
        table.append("%s - %s (%g)  %s | %s | %s | %s" % (
            hc, ac, line, cell(rows["home"]), cell(rows["away"]), cell(rows["h2h"]), itog))
        saved.append({"home": home, "away": away, "home_code": hc, "away_code": ac,
                      "start_utc": t.strftime("%Y-%m-%dT%H:%M:%SZ"), "line": line,
                      "rows": rows, "vote": score, "side": side, "qualified": ok})

    save_verdicts(now, saved)
    if table:
        blocks.append("\n\U0001F4CB Вердикты (дома | гости | очные | итог)\n" + "\n".join(table))
    tg_send(head + "\n".join(blocks))
    print("totals: %d game(s)" % len(items))


if __name__ == "__main__":
    main()
