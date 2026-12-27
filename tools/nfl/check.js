// Проверка обоих журналов НФЛ: скрипт страницы должен разбираться без ошибок.
const fs = require('fs'), path = require('path');
let ok = true;
for (const f of ['edge.html', 'method.html']) {
  const s = fs.readFileSync(path.join(__dirname, '../../docs/nfl', f), 'utf8');
  try { new Function([...s.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/g)].pop()[1]); console.log(f, 'ok'); }
  catch (e) { ok = false; console.log(f, 'ОШИБКА:', e.message); }
}
process.exit(ok ? 0 : 1);
