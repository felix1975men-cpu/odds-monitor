"""Проверка журналов НБА: скрипт каждой страницы должен разбираться node --check."""
import re, subprocess, sys
bad = 0
for p in ('docs/nba/edge.html', 'docs/nba/method.html'):
    s = open(p, encoding='utf-8').read()
    js = re.findall(r'<script>(.*?)</script>', s, re.S)[-1]
    open('/tmp/chk.js', 'w', encoding='utf-8').write(js)
    r = subprocess.run(['node', '--check', '/tmp/chk.js'], capture_output=True, text=True)
    print(p, 'ok' if r.returncode == 0 else 'ОШИБКА\n' + r.stderr[-800:]); bad |= r.returncode
sys.exit(1 if bad else 0)
