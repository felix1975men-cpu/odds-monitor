const fs=require('fs');const {crit}=require('./engine.js');const P=require('./parse.js');
const file=process.argv[2];const txt=fs.readFileSync(file,'utf8').replace(/−/g,'-');
const pre=txt.split('📐 NFL тотал-метод')[0];
const sched=[...pre.matchAll(/^\s*\d+\.\s+(.+?) - (.+?)  \((\d\d\.\d\d) (\d\d:\d\d) UTC\)/gm)].map(m=>({hf:m[1],af:m[2],d:m[3],tm:m[4]}));
const ctx=pre.split('📋')[1]||'';const rows=P(file);
const ABR={Giants:'NYG',Commanders:'WAS',Lions:'DET',Patriots:'NE',Falcons:'ATL',Chiefs:'KC',Browns:'CLE',Texans:'HOU',Packers:'GB',Vikings:'MIN',Colts:'IND',Dolphins:'MIA',Saints:'NO',Panthers:'CAR',Jets:'NYJ',Bills:'BUF',Titans:'TEN',Jaguars:'JAX',Cardinals:'ARI',Rams:'LAR',Raiders:'LV',Seahawks:'SEA',Cowboys:'DAL','49ers':'SF',Bengals:'CIN',Steelers:'PIT',Ravens:'BAL',Buccaneers:'TB',Bears:'CHI',Chargers:'LAC',Eagles:'PHI',Broncos:'DEN'};
const erf=x=>{const t=1/(1+0.3275911*Math.abs(x));const y=1-(((((1.061405429*t-1.453152027)*t)+1.421413741)*t-0.284496736)*t+0.254829592)*t*Math.exp(-x*x);return x>=0?y:-y;};
const Phi=z=>0.5*(1+erf(z/Math.SQRT2));const am=x=>{x=+x;return x>0?100/(x+100):-x/(-x+100)};
const out=[];
for(const blk of ctx.split(/\n\n/).filter(b=>/нед\.\d+/.test(b))){
 const L=blk.trim().split("\n");const [h,a]=L[0].match(/^(.+?) - (.+?)  нед/).slice(1,3);const wk=+L[0].match(/нед\.(\d+)/)[1];
 const lm=L.find(x=>x.includes('линия:')).match(/линия: (\S+) (-?[\d.]+) · тотал ([\d.]+) · ML (\S+)\/(\S+)/);
 const proj=+L.find(x=>x.includes('⌀ по форме: тотал')).match(/тотал ([\d.]+)/)[1];
 const m=+L.find(x=>x.includes('(поле +2)')).match(/: \S+ ([+-][\d.]+)/)[1];
 const qb=L.filter(x=>x.includes('🚨QB')).map(x=>x.match(/травмы (\S+)/)[1]);const short=/4д/.test(L.find(x=>x.includes('отдых:'))||'');
 const ph=am(lm[4]),pa=am(lm[5]);const mk=Math.round(ph/(ph+pa)*100);
 const fn=-Math.abs(+lm[2]);const hl=lm[1]===h?fn:-fn;const line=+lm[3];
 const s=sched.find(x=>x.hf.endsWith(h)&&x.af.endsWith(a));if(!s)throw new Error('sched '+h);
 const pw=Math.round(Phi(m/13.5)*100);const diff=Math.abs(pw-mk);const homeML=pw>mk;const mlTeam=homeML?h:a;
 const sp=m+hl;const spTeam=sp>0?h:a;const spLine=sp>0?hl:-hl;const fmt=n=>(n>0?'+':'')+n;const over=proj>line;
 const ml=diff<=2?`Рынок и модель почти совпали, ML на стороне ${mlTeam} на ${diff} пункт`:`Расхождение ${diff} пунктов по ML в пользу ${mlTeam}`;
 let why=`${ml}. Маржа ${m>0?'+':''}${m.toFixed(1)} при линии ${Math.abs(hl)} на ${hl<0?'хозяев':'гостей'}: ${spTeam} на ${Math.abs(sp).toFixed(1)} сильнее. Проекция ${proj.toFixed(1)} против тотала ${line}, ${Math.abs(proj-line).toFixed(1)} ${over?'вверх':'вниз'}.`;
 const ex=[];if(short)ex.push('Короткая неделя у обеих');if(qb.length)ex.push(`у ${qb.join(' и ')} выбыл QB, формула травму не считает`);if(ex.length)why+=' '+ex.join(', ')+'.';
 let d=s.d,tm=s.tm;{const [dd,mm]=d.split('.').map(Number);const dt=new Date(Date.UTC(2026,mm-1,dd));if(dt.getUTCDay()===1&&tm<'06:00'){const p=new Date(dt.getTime()-864e5);d=String(p.getUTCDate()).padStart(2,'0')+'.'+String(p.getUTCMonth()+1).padStart(2,'0');tm=String(+tm.slice(0,2)+24)+tm.slice(2);}}
 const R=rows[h+' - '+a];const o={wk,idx:sched.indexOf(s),g:`${h} - ${a}`,ab:`${ABR[h]} - ${ABR[a]}`,t:`${d} · ${tm}`,d,pw,mk,pt:Math.round(proj),why,
   p:[['ML',mlTeam],['T',`${over?'Over':'Under'} ${line}`],['F',`${spTeam} ${fmt(spLine)}`]]};
 if(R){if(R.line!==line)console.error('LINE MISMATCH',o.g,'method',R.line,'context',line);
  const vr=['h','a','x'].map(k=>crit(R[k]));const vs=vr.map(v=>v.verdict);const plus=vs.filter(v=>v==='+').length;const maj=plus>=2?'+':'-';const votes=Math.max(plus,3-plus);
  Object.assign(o,{line:R.line,marks:{h:vr[0].marks,a:vr[1].marks,x:vr[2].marks},vs,votes,maj,qual:votes===3||(vs[0]===maj&&vs[2]===maj),side:maj==='+'?'ТБ':'ТМ'});}
 out.push(o);}
out.sort((x,y)=>x.idx-y.idx);fs.writeFileSync('/tmp/nfl_r.json',JSON.stringify(out,null,1));
for(const o of out)console.log(o.ab.padEnd(10),o.line,o.marks?[0,1,2].map(i=>o.marks['hax'[i]]+'/'+o.vs[i]).join(' ')+` ${o.votes}-${3-o.votes} ${o.side} ${o.qual?'Q':'мимо'}`:'',' |',o.pw,o.mk,o.p.map(x=>x[1]).join('; '));
