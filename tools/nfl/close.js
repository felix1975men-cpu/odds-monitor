// usage: node close.js <attachment>  — closes pending games found in results+digest
const fs=require('fs');const txt=fs.readFileSync(process.argv[2],'utf8').replace(/−/g,'-');process.chdir(require('path').join(__dirname,'../../docs/nfl'));
const resSec=txt.split('🏈 NFL — движение линий')[0];const dig=(txt.split('🏈 NFL — движение линий')[1]||'').split('🏈 NFL — расписание')[0];
const results=[...resSec.matchAll(/^(.+?) (\d+) : (\d+) (.+)$/gm)].map(m=>({h:m[1].trim(),hs:+m[2],as:+m[3],a:m[4].trim()}));
const games=[];
for(const b of dig.split(/\n\n/)){const L=b.trim().split('\n');const hm=L[0].match(/^(.+?) - (.+)$/);if(!hm||!L.some(x=>/^\s*ML /.test(x)))continue;
 const hf=hm[1],af=hm[2];const ml=L.filter(x=>/^\s*ML /.test(x)).map(x=>x.match(/([\d.]+)>([\d.]+)/).slice(1,3).map(Number));
 const tl=L.filter(x=>/^\s*T (Over|Under)/.test(x)).map(x=>{const m=x.match(/T (Over|Under) ([\d.]+)(?:>([\d.]+))?\s+([\d.]+)>([\d.]+)/);return {ol:+m[2],cl:m[3]?+m[3]:+m[2],p:[+m[4],+m[5]]};});
 const fl=L.filter(x=>/^\s*F /.test(x)).map(x=>{const m=x.match(/([+-]?[\d.]+)(?:>([+-]?[\d.]+))?\s+([\d.]+)>([\d.]+)/);return {ol:+m[1],cl:m[2]!==undefined?+m[2]:+m[1],p:[+m[3],+m[4]]};});
 const r=results.find(x=>hf.slice(0,18)===x.h.slice(0,18));if(!r){console.error('no result',hf);continue;}
 games.push({hf,af,hs:r.hs,as:r.as,ml,tl,fl});}
const clv=(a,b)=>Math.round((a/b-1)*10000)/100;const res=v=>v>0?'W':v<0?'L':'P';
let e=fs.readFileSync('edge.html','utf8');const out={};
for(const G of games){
 const re=/  \{g:"([^"]+) - ([^"]+)", t:"[^"]*", sc:""/g;let m,found=null;while((m=re.exec(e))){if(G.hf.endsWith(m[1])&&G.af.endsWith(m[2])){found=m;break;}}
 if(!found){console.error('no pending',G.hf);continue;}const [H,A]=[found[1],found[2]];
 const i=found.index;const j=e.indexOf(']]},\n',i)+3;let seg=e.slice(i,j);const mar=G.hs-G.as,tot=G.hs+G.as;
 const P=eval('['+seg.match(/p:\[(.*)\]\}$/s)[1]+']');
 const np=P.map(([mk,sel])=>{
  if(mk==='ML'){const home=sel===H;const k=home?0:1;return [mk,sel,G.ml[k][0],clv(G.ml[k][0],G.ml[k][1]),res(home?mar:-mar),G.ml[1-k][0]];}
  if(mk==='T'){const over=sel.startsWith('Over');let X=+sel.split(' ')[1];const T=G.tl[over?0:1],O=G.tl[over?1:0];let name=sel;
   if(X!==T.ol&&Number.isInteger(T.ol)&&Math.abs(X-T.ol)<=1){X=T.ol;name=(over?'Over ':'Under ')+X;}
   const r=res(over?tot-X:X-tot);if(X===T.ol)return [mk,name,T.p[0],T.cl===T.ol?clv(T.p[0],T.p[1]):'ns',r,O.p[0]];return [mk,name,null,null,r];}
  const home=sel.startsWith(H+' ');const h=+sel.slice(sel.lastIndexOf(' ')+1);const k=home?0:1;const F=G.fl[k];const r=res((home?mar:-mar)+h);
  if(h===F.ol)return [mk,sel,F.p[0],F.cl===F.ol?clv(F.p[0],F.p[1]):'ns',r,G.fl[1-k].p[0]];return [mk,sel,null,null,r];});
 seg=seg.replace('sc:""',`sc:"${G.hs}:${G.as}"`).replace(/p:\[.*\]\}$/s,'p:['+np.map(x=>JSON.stringify(x)).join(',')+']}');
 e=e.slice(0,i)+seg+e.slice(j);out[`${H} - ${A}`]={tot,sc:`${G.hs}:${G.as}`,np};}
fs.writeFileSync('edge.html',e);
let t=fs.readFileSync('method.html','utf8');const closedV=[];
for(const g in out){const tot=out[g].tot;const v=new RegExp('(\\{ d:"[\\d.]+", ab:"([^"]+)", g:"'+g+'", t:"([^"]+)", s:"([^"]+)", ln:([\\d.]+), fact:)null');const vm=t.match(v);
 if(vm){t=t.replace(v,'$1'+tot);closedV.push(`${vm[2]} ${vm[3]} ${vm[4]} ${vm[5]} → ${tot} ${(vm[4]==='ТБ')===(tot>+vm[5])?'W':'L'}`);}
 const mr=new RegExp('(\\{d:"[\\d.]+",g:"'+g+'",line:[\\d.]+,)(h:)');if(mr.test(t))t=t.replace(mr,'$1tot:'+tot+',$2');else console.error('no marks',g);}
fs.writeFileSync('method.html',t);
for(const f of ['edge.html','method.html']){const s=fs.readFileSync(f,'utf8');new Function([...s.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/g)].pop()[1]);}
for(const g in out)console.log(g,out[g].sc,JSON.stringify(out[g].np));console.log(closedV.join('\n'));
