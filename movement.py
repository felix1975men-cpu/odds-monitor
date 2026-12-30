#!/usr/bin/env python3
"""
Line movement report — compares the price we saw in the morning digest
against the closing Pinnacle price, per event/market/outcome.

Reads the daily snapshot files already written by snapshots.py/closing.py:
  data/<league>/YYYY-MM-DD.csv

For every market BOTH sides are reported, anchored to a single line:
  anchor = Pinnacle's point for that market, or the most common point
           across books if Pinnacle has none
  open   = best price across all books in the EARLIEST snapshot of the day,
           at the open anchor
  close  = pinnacle price in the LATEST snapshot that still HAS pinnacle
           rows, at the close anchor
  move   = open / close - 1

Prices are always printed, because both sides at one line are what the
reverse column needs. When the open and close anchors differ the pair is
not comparable for CLV and is marked with a cross.

Env required: TG_TOKEN, TG_CHAT_ID, SPORT
"""

import os
import csv
import urllib.request
import urllib.parse
import urllib.error
from collections import defaultdict, Counter
from datetime import datetime, timezone, timedelta

TITLES = {"nfl": "\U0001F3C8 NFL", "nba": "\U0001F3C0 NBA",
          "nhl": "\U0001F3D2 NHL", "mlb": "\u26BE MLB"}

MK = {"h2h": "ML", "totals": "T", "spreads": "F"}
TWO_SIDED = ("totals", "spreads")


def _save(text, name):
    # копия сообщения в репозиторий, чтобы агент читал данные без Telegram
    try:
        sport = os.environ.get("SPORT", "x").lower()
        d = os.path.join("data", sport, "msgs")
        os.makedirs(d, exist_ok=True)
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with open(os.path.join(d, "%s-%s.txt" % (day, name)), "a", encoding="utf-8") as f:
            f.write(text + "\n\n")
    except Exception as e:
        print("save copy failed: %s" % e)


def tg_send(text):
    _save(text, "movement")
    url = "https://api.telegram.org/bot%s/sendMessage" % os.environ["TG_TOKEN"]
    data = urllib.parse.urlencode({
        "chat_id": os.environ["TG_CHAT_ID"],
        "text": text[:4000],
        "disable_web_page_preview": "true",
    }).encode()
    # обрыв соединения с Telegram (Errno 104) бывает разовым: до 5 попыток
    import time
    last = None
    for attempt in range(1, 6):
        try:
            urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=30).read()
            return
        except urllib.error.HTTPError as e:
            last = e
            if 400 <= e.code < 500:
                break
        except Exception as e:
            last = e
        print("Telegram attempt %d failed: %s" % (attempt, last))
        time.sleep(10 * attempt)
    print("Telegram send failed: %s" % last)
    raise last


def load_rows(sport):
    """Rows from yesterday and today — games can cross midnight UTC."""
    now = datetime.now(timezone.utc)
    rows = []
    for d in (now - timedelta(days=1), now):
        p = os.path.join("data", sport, "%s.csv" % d.strftime("%Y-%m-%d"))
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                rows.extend(list(csv.DictReader(f)))
    return rows


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def point_of(r):
    return num(r.get("point"))


def pick_close_rows(closing):
    """Последний закрывающий снимок, в котором ЕЩЁ ЕСТЬ строки Pinnacle.

    Раньше брался просто последний снимок. Если прогон закрытия отработал
    уже после стартового свистка, Pinnacle к тому моменту рынки снимает,
    в снимке остаются только другие книги — и событие молча вылетало.
    Теперь идём по снимкам от свежего к старому и останавливаемся на первом
    пригодном. Возвращаем (строки, метка снимка, сколько снимков пропущено).
    """
    stamps = sorted({r["snapshot_utc"] for r in closing}, reverse=True)
    for i, st in enumerate(stamps):
        rws = [r for r in closing if r["snapshot_utc"] == st
               and r["book"] == "pinnacle" and r["market"] in MK]
        if rws:
            return rws, st, i
    return [], None, len(stamps)


def anchor(rows, market):
    """One line per market: Pinnacle's, else the most common across books.

    Spreads are anchored on the absolute value, since the two sides carry
    mirrored points (-1.5 / +1.5).
    """
    def norm(r):
        p = point_of(r)
        if p is None:
            return None
        return abs(p) if market == "spreads" else p

    pin = [norm(r) for r in rows if r["market"] == market and r["book"] == "pinnacle"]
    pin = [p for p in pin if p is not None]
    if pin:
        return Counter(pin).most_common(1)[0][0]
    allp = [norm(r) for r in rows if r["market"] == market]
    allp = [p for p in allp if p is not None]
    if not allp:
        return None
    return Counter(allp).most_common(1)[0][0]


def sides_at(index, market, a, home, books=None):
    """По одной записи на сторону.

    На форе книги расходятся в том, кто фаворит, и у одной команды
    появляются записи и на -1.5, и на +1.5. Раньше словарь по имени
    команды молча оставлял последнюю. Теперь знак хозяев решается
    большинством книг, а сторона гостей зеркалится.
    """
    ent = at_anchor(index, market, a)
    if market != "spreads":
        return {o: (p, px) for o, p, px in ent}
    pts = [p for o, p, _ in ent if o == home]
    if len(set(pts)) <= 1:
        return {o: (p, px) for o, p, px in ent}
    weight = (lambda p: books.get(("spreads", home, p), 1)) if books else (lambda p: 1)
    hp = max(set(pts), key=weight)
    return {o: (p, px) for o, p, px in ent if p == (hp if o == home else -hp)}


def at_anchor(index, market, a):
    """All (outcome, point, price) in index for this market at anchor a."""
    out = []
    for (m, o, p), price in index.items():
        if m != market or p is None or a is None:
            continue
        if (abs(p) if market == "spreads" else p) == a:
            out.append((o, p, price))
    return out


def fmt_point(market, p):
    if p is None:
        return ""
    s = ("%+.1f" if market == "spreads" else "%.1f") % p
    return s.rstrip("0").rstrip(".") if s.endswith("0") and "." in s else s


def main():
    sport = os.environ["SPORT"].lower()
    rows = load_rows(sport)
    if not rows:
        print("no snapshot files")
        return

    by_event = defaultdict(list)
    for r in rows:
        by_event[r["event_id"]].append(r)

    # причины отсева — чтобы пустой отчёт больше не был молчаливым
    drop = Counter()
    stale = 0

    blocks = []
    for eid, ev in by_event.items():
        closing = [r for r in ev if r.get("mode") == "closing"]
        if not closing:
            drop["нет закрывающего снимка"] += 1
            continue

        close_rows, close_stamp, skipped = pick_close_rows(closing)
        if not close_rows:
            drop["в закрытии нет строк pinnacle"] += 1
            continue
        if skipped:
            # закрытие взято не из самого последнего снимка
            stale += 1

        opens = [r for r in ev if r.get("mode") == "scheduled"]
        if not opens:
            drop["нет утреннего снимка"] += 1
            continue
        first = min(r["snapshot_utc"] for r in opens)
        open_rows = [r for r in opens if r["snapshot_utc"] == first
                     and r["market"] in MK]
        if not open_rows:
            drop["в сводке нет нужных рынков"] += 1
            continue

        # best available price per market/outcome/point at digest time
        best, books = {}, Counter()
        for r in open_rows:
            pr = num(r["price"])
            if pr is None:
                continue
            k = (r["market"], r["outcome"], point_of(r))
            books[k] += 1
            if k not in best or pr > best[k]:
                best[k] = pr

        close_px = {}
        for r in close_rows:
            pr = num(r["price"])
            if pr is not None:
                close_px[(r["market"], r["outcome"], point_of(r))] = pr

        home, away = ev[0]["home"], ev[0]["away"]
        lines = []

        # --- moneyline: both sides ---
        for o in (home, away):
            op, cp = best.get(("h2h", o, None)), close_px.get(("h2h", o, None))
            if op is None or cp is None:
                continue
            lines.append("  %-24s %.2f>%.2f %+.1f%%"
                         % ("ML " + o[:20], op, cp, (op / cp - 1) * 100))

        # --- totals and spreads: both sides, one anchored line ---
        for m in TWO_SIDED:
            a_open, a_close = anchor(open_rows, m), anchor(close_rows, m)
            o_side = sides_at(best, m, a_open, home, books)
            c_side = sides_at(close_px, m, a_close, home)
            order = ["Over", "Under"] if m == "totals" else [home, away]
            names = [o for o in order if o in o_side or o in c_side]
            names += sorted((set(o_side) | set(c_side)) - set(names))
            for o in names:
                op = o_side.get(o)
                cp = c_side.get(o)
                if op is None and cp is None:
                    continue
                # comparable only if THIS side kept the same signed point:
                # on spreads the favourite can flip, which turns -1.5 into +1.5
                same = op is not None and cp is not None and op[0] == cp[0]
                if same:
                    tag = fmt_point(m, op[0])
                else:
                    tag = "%s>%s" % (fmt_point(m, op[0]) if op else "-",
                                     fmt_point(m, cp[0]) if cp else "-")
                label = "%s %s %s" % (MK[m], o[:12], tag)
                if op and cp:
                    move = "%+.1f%%" % ((op[1] / cp[1] - 1) * 100) if same else "x"
                    lines.append("  %-24s %.2f>%.2f %s" % (label, op[1], cp[1], move))
                elif op:
                    lines.append("  %-24s %.2f>-    x" % (label, op[1]))
                else:
                    lines.append("  %-24s -   >%.2f x" % (label, cp[1]))

        if lines:
            blocks.append("%s - %s\n%s" % (home, away, "\n".join(lines)))
        else:
            drop["нет сопоставимых рынков"] += 1

    # отчёт об отсеве уходит в телеграм, а не только в лог
    note = ""
    if drop:
        note = "\n\n\u043e\u0442\u0441\u0435\u044f\u043d\u043e: " + ", ".join(
            "%s \u2014 %d" % (k, v) for k, v in drop.most_common())
    if stale:
        note += "\n\u0437\u0430\u043a\u0440\u044b\u0442\u0438\u0435 \u0432\u0437\u044f\u0442\u043e \u043d\u0435 \u0438\u0437 \u043f\u043e\u0441\u043b\u0435\u0434\u043d\u0435\u0433\u043e \u0441\u043d\u0438\u043c\u043a\u0430: %d" % stale

    if not blocks:
        msg = ("%s \u2014 \u0434\u0432\u0438\u0436\u0435\u043d\u0438\u0435 \u043b\u0438\u043d\u0438\u0439\n"
               "\u0441\u043e\u0431\u044b\u0442\u0438\u0439 \u0441 \u0434\u0430\u043d\u043d\u044b\u043c\u0438: 0 \u0438\u0437 %d%s"
               % (TITLES[sport], len(by_event), note))
        print(msg)
        tg_send(msg)
        return

    now = datetime.now(timezone.utc)
    head = ("%s \u2014 \u0434\u0432\u0438\u0436\u0435\u043d\u0438\u0435 \u043b\u0438\u043d\u0438\u0439\n"
            "%s UTC  |  \u0441\u043e\u0431\u044b\u0442\u0438\u0439: %d \u0438\u0437 %d\n"
            "\u0441\u0432\u043e\u0434\u043a\u0430 -> \u0437\u0430\u043a\u0440\u044b\u0442\u0438\u0435 pinnacle  |  "
            "\u043e\u0431\u0435 \u0441\u0442\u043e\u0440\u043e\u043d\u044b, \u043b\u0438\u043d\u0438\u044f pinnacle  |  "
            "x = \u043b\u0438\u043d\u0438\u044f \u0441\u0434\u0432\u0438\u043d\u0443\u043b\u0430\u0441\u044c\n\n"
            % (TITLES[sport], now.strftime("%Y-%m-%d %H:%M"), len(blocks), len(by_event)))

    chunk, sent = head, 0
    for b in blocks:
        if len(chunk) + len(b) + 2 > 3800:
            tg_send(chunk)
            sent += 1
            chunk = ""
        chunk += ("\n\n" if chunk and chunk != head else "") + b
    if note:
        if len(chunk) + len(note) > 3800:
            tg_send(chunk)
            sent += 1
            chunk = ""
        chunk += note
    if chunk.strip():
        tg_send(chunk)
        sent += 1
    print("movement report sent for %d of %d events in %d message(s)%s"
          % (len(blocks), len(by_event), sent, note))


if __name__ == "__main__":
    main()
