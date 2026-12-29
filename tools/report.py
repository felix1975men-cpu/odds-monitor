"""Сохраняет ежедневный отчёт агента в docs/<вид спорта>/reports.json для страницы docs/reports.html.
Запуск из корня репозитория: python3 tools/report.py nhl|nba|nfl /tmp/report.md [ГГГГ-ММ-ДД]
Отчёт за ту же дату заменяется (повторный запуск безопасен). Хранятся последние 120 отчётов."""
import json, os, sys
from datetime import datetime, timezone

sport, path = sys.argv[1], sys.argv[2]
if sport not in ('nhl', 'nba', 'nfl', 'mlb'):
    sys.exit('неизвестный вид спорта: ' + sport)
day = sys.argv[3] if len(sys.argv) > 3 else datetime.now(timezone.utc).strftime('%Y-%m-%d')
text = open(path, encoding='utf-8').read().strip()
if not text:
    sys.exit('пустой отчёт')
out = 'docs/%s/reports.json' % sport
data = json.load(open(out, encoding='utf-8')) if os.path.exists(out) else []
data = [r for r in data if r.get('date') != day]
data.append({'date': day, 'saved_utc': datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M'), 'text': text})
data.sort(key=lambda r: r['date'], reverse=True)
os.makedirs(os.path.dirname(out), exist_ok=True)
json.dump(data[:120], open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('отчёт сохранён:', out, day)
