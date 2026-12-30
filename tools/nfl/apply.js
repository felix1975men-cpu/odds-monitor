// usage: node apply.js <tour>  — writes r.json slate into both logs (replacing pending entries of same games)
const fs=require('fs');process.chdir(require('path').join(__dirname,'../../docs/nfl'));const tour=+process.argv[2];
const O=JSON.parse(fs.readFileSync('/tmp/nfl_r.json','utf8')).filter(o=>!o.wk||o.wk===tour);const q=JSON.stringify;
const entry=o=>`  {g:${q(o.g)}, t:${q(o.t)}, sc:"", pw:${o.pw}, mk:${o.mk}, pt:${o.pt},\n   why:${q(o.why)},\n   p:[${o.p.map(x=>`[${q(x[0])},${q(x[1])},null,null,""]`).join(',')}]},\n`;
let e=fs.readFileSync('edge.html','utf8');
const h=`{ tour:${tour}, label:"Тур ${tour}", anchored:true, games:[\n`;
// прежние незакрытые записи этих матчей в туре удаляются без сверки времени: начало матча может сдвинуться
for(const o of O)for(;;){const a=e.indexOf(h);if(a<0)break;const b=e.indexOf('  ]},\n',a);const m=e.slice(a,b).match(new RegExp('  \\{g:'+q(o.g)+', t:"[^"]*", sc:""'));if(!m)break;
 const i=a+m.index;const j=e.indexOf(']]},\n',i)+5;e=e.slice(0,i)+e.slice(j).replace(/^\n/,'');}
if(e.indexOf(h)<0){const end=e.lastIndexOf('  ]},\n];');e=e.slice(0,end)+'  ]},\n  '+h+'  ]},\n'+e.slice(end+'  ]},\n'.length);}
{const a=e.indexOf(h);const b=e.indexOf('  ]},\n',a);e=e.slice(0,b)+'\n'+O.map(entry).join('\n')+e.slice(b);}
e=e.replace(/\n\n\n+/g,'\n\n');fs.writeFileSync('edge.html',e);
let t=fs.readFileSync('method.html','utf8');
const rank=o=>(o.votes===3?2:0)+(o.side==='ТБ'?0:1);const sg=v=>v==='+'?'+':'−';
const gline=o=>`    { d:${q(o.d)}, ab:${q(o.ab)}, g:${q(o.g)}, t:${q(o.votes===3?'3-0':'2-1')}, s:${q(o.side)}, ln:${o.line}, fact:null, rows:${q('дома '+sg(o.vs[0])+' · гости '+sg(o.vs[1])+' · очные '+sg(o.vs[2]))} },`;
const M=O.filter(o=>o.marks);const names=new Set(M.map(o=>o.g));
let L=t.split('\n');L=L.filter(l=>{const m=l.match(/^    \{ d:"[\d.]+", ab:"[^"]+", g:"([^"]+)".*fact:null/);return !(m&&names.has(m[1]));});
L=L.filter(l=>{const m=l.match(/^ \{d:"[\d.]+",g:"([^"]+)",line:[\d.]+,h:/);return !(m&&names.has(m[1]));});t=L.join('\n');
const dk=d=>{const [dd,mm]=d.split('.');return +mm*100+ +dd;};
const lines=[...new Set(M.map(o=>o.d))].sort((x,y)=>dk(x)-dk(y)).flatMap(d=>M.filter(o=>o.d===d&&o.qual).map((o,i)=>({o,i})).sort((x,y)=>rank(x.o)-rank(y.o)||x.i-y.i).map(x=>gline(x.o)));
const h2=`{ tour:${tour}, label:"Тур ${tour}", games:[\n`;
if(t.indexOf(h2)<0){const end=t.indexOf('  ]},\n];');t=t.slice(0,end)+'  ]},\n  '+h2+'  ]},\n'+t.slice(end+'  ]},\n'.length);}
{const a=t.indexOf(h2);const b=t.indexOf('  ]},\n',a);t=t.slice(0,b)+lines.map(x=>x+'\n').join('')+t.slice(b);}
const mk=o=>` {d:${q(o.d)},g:${q(o.g)},line:${o.line},h:${q(o.marks.h)},a:${q(o.marks.a)},x:${q(o.marks.x)}},\n`;
{const mi=t.lastIndexOf('\n',t.indexOf('];',t.lastIndexOf(' {d:"')))+1;t=t.slice(0,mi)+M.map(mk).join('')+t.slice(mi);}
fs.writeFileSync('method.html',t);
for(const f of ['edge.html','method.html']){const s=fs.readFileSync(f,'utf8');new Function([...s.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/g)].pop()[1]);}
console.log('ok');
