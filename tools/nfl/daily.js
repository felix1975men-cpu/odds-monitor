// Агент НФЛ: один прогон дня. Запуск из корня репозитория: node tools/nfl/daily.js [ГГГГ-ММ-ДД]
// 1) закрывает прошедшие матчи по results + movement за последние 7 дней (повтор безопасен:
//    закрываются только матчи без счёта);
// 2) вносит/обновляет слейт по schedule + context + totals за сегодня;
// 3) пишет итог в /tmp/nfl_report.json и таблицу метода в /tmp/nfl_table.txt.
const fs = require('fs'), path = require('path'), cp = require('child_process');
const ROOT = path.join(__dirname, '../..'), MSGS = path.join(ROOT, 'data/nfl/msgs'), T = __dirname;
const today = process.argv[2] || new Date().toISOString().slice(0, 10);
const clean = s => s.replace(/<[^>]+>/g, '').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
const rd = (d, n) => { const p = path.join(MSGS, `${d}-${n}.txt`); return fs.existsSync(p) ? clean(fs.readFileSync(p, 'utf8')) : null; };
const run = (args) => { const r = cp.spawnSync('node', args, { encoding: 'utf8' }); if (r.status !== 0) throw new Error(args.join(' ') + '\n' + r.stderr + r.stdout); return { out: r.stdout, err: r.stderr }; };
const rep = { date: today, settled: [], settled_verdicts: [], verdicts: [], line_diffs: [], missing: [], notes: [] };

// 1. закрытие
const day = d => { const x = new Date(today + 'T00:00:00Z'); x.setUTCDate(x.getUTCDate() - d); return x.toISOString().slice(0, 10); };
for (let k = 7; k >= 0; k--) {
  const d = day(k), res = rd(d, 'results'), mov = rd(d, 'movement');
  if (!res) continue;
  const f = `/tmp/nfl_close_${d}.txt`;
  fs.writeFileSync(f, 'NFL:\n' + res + '\n' + (mov || '') + '\n🏈 NFL — расписание тура\n');
  const r = run([path.join(T, 'close.js'), f]);
  for (const ln of r.out.split('\n')) {
    if (!ln.trim()) continue;
    if (ln.includes('→')) rep.settled_verdicts.push(ln.trim());
    else { const m = ln.match(/^(.+?) (\d+:\d+) (\[.*\])$/); if (m) rep.settled.push({ g: m[1], sc: m[2] }); }
  }
  if (d === today && !mov) rep.notes.push('нет movement за сегодня — цены закрытых матчей не проставлены');
}

// 2. слейт
for (const n of ['results', 'movement', 'schedule', 'context', 'totals']) if (!rd(today, n)) rep.missing.push(n);
const ctx = rd(today, 'context');
let table = '';
if (ctx) {
  let sch = rd(today, 'schedule');
  if (!sch) { // запасной вариант: пары из шапок контекста
    sch = '🏈 NFL — расписание тура\n' + [...ctx.matchAll(/^(.+?) - (.+?)  нед\.\d+ · (\d\d\.\d\d \d\d:\d\d) UTC/gm)]
      .map((m, i) => ` ${i + 1}. ${m[1]} - ${m[2]}  (${m[3]} UTC)`).join('\n');
  }
  const tot = rd(today, 'totals') || '';
  const f = `/tmp/nfl_slate_${today}.txt`;
  fs.writeFileSync(f, 'NFL:\n' + sch + '\n\n' + ctx + '\n\n' + tot);
  const r = run([path.join(T, 'round.js'), f]);
  for (const ln of r.err.split('\n')) { const m = ln.match(/LINE MISMATCH (.+) method ([\d.]+) context ([\d.]+)/); if (m) rep.line_diffs.push({ g: m[1], method: +m[2], context: +m[3] }); }
  const O = JSON.parse(fs.readFileSync('/tmp/nfl_r.json', 'utf8'));
  for (const wk of [...new Set(O.map(o => o.wk))].sort((a, b) => a - b)) run([path.join(T, 'apply.js'), String(wk)]);
  const cell = (o, k, i) => `${o.marks[k]}/${o.vs[i] === '+' ? '+' : '−'}`;
  const rows = O.filter(o => o.marks).map(o => `| ${o.ab} (${o.line}) | ${cell(o, 'h', 0)} | ${cell(o, 'a', 1)} | ${cell(o, 'x', 2)} | ${o.votes}-${3 - o.votes} ${o.side}${o.qual ? '' : ' мимо'} |`);
  if (rows.length) table = '| Матч | дома | гости | очные | Итог |\n|---|---|---|---|---|\n' + rows.join('\n') + '\n';
  rep.verdicts = O.filter(o => o.qual).map(o => `${o.d} ${o.ab} ${o.votes}-${3 - o.votes} ${o.side} ${o.line}`);
  rep.slate = O.length;
}
fs.writeFileSync('/tmp/nfl_table.txt', table);

// 3. статистика метода за сезон
const m = fs.readFileSync(path.join(ROOT, 'docs/nfl/method.html'), 'utf8');
const TOURS = eval(m.match(/const TOURS\s*=\s*(\[[\s\S]*?\n\]);/)[1]);
const C = {}; let w = 0, l = 0;
for (const t of TOURS) for (const g of t.games) {
  if (g.fact == null) continue; const win = g.s === 'ТБ' ? g.fact > g.ln : g.fact < g.ln; win ? w++ : l++;
  const k = `${g.t} ${g.s}`; C[k] = C[k] || [0, 0]; C[k][win ? 0 : 1]++;
}
rep.season_all = { w, l, pct: w + l ? Math.round(w / (w + l) * 100) : 0 };
rep.season = ['2-1 ТБ', '2-1 ТМ', '3-0 ТБ', '3-0 ТМ'].map(k => ({ cat: k, w: (C[k] || [0, 0])[0], l: (C[k] || [0, 0])[1] }));
fs.writeFileSync('/tmp/nfl_report.json', JSON.stringify(rep, null, 1));
console.log(JSON.stringify(rep, null, 1)); console.log(table);
