const norm=s=>s.replace(/−/g,'-').replace(/[^+-]/g,'');
function runs(r){const out=[];for(const c of r){if(out.length&&out[out.length-1].s===c)out[out.length-1].n++;else out.push({s:c,n:1});}return out;}
function vote(cont,brk,s){const o=s==='+'?'-':'+';if(cont>brk)return s;if(brk>cont)return o;return s;}
function crit(row,mode='A'){
  const r=norm(row);const R=runs(r);const cur=R[R.length-1];const s=cur.s,L=cur.n,o=s==='+'?'-':'+';const marks=[];
  // 1 sums
  const p=[...r].filter(c=>c==='+').length,m=r.length-p;marks.push(p>m?'+':m>p?'-':s);
  // 2 passage
  {let c=0,b=0;for(let i=0;i<R.length-1;i++){const x=R[i];if(x.s!==s||x.n<L)continue;if(x.n>L)c++;else b++;}marks.push(vote(c,b,s));}
  // 3 after opposite run of exact M
  {let c=0,b=0;if(R.length>=2){const M=R[R.length-2].n;for(let i=0;i<R.length-2;i++){const x=R[i];if(x.s!==o||x.n!==M)continue;const f=R[i+1];if(!f||f.n<L)continue;
     if(i+1===R.length-1)continue;if(f.n>L)c++;else b++;}}marks.push(vote(c,b,s));}
  // 4 after previous same-sign run N
  {let c=0,b=0;if(R.length>=3){const N=R[R.length-3].n;
    const cand=w=>{const res=[];for(let i=0;i<R.length-3;i++){const x=R[i];if(x.s!==s)continue;if(w?x.n<N:x.n!==N)continue;const f=R[i+2];if(!f)continue;res.push(f.n);}return res;};
    let list=cand(false);
    if(mode==='A'){if(!list.length)list=cand(true);}else{if(!list.filter(n=>n>=L).length)list=cand(true);}
    for(const n of list){if(n<L)continue;if(n>L)c++;else b++;}}
    marks.push(vote(c,b,s));}
  // 5 rhyme
  {const N=r.length;let v=s;for(let k=Math.floor(N/2);k>=2;k--){const blk=r.slice(N-k);let pl=0,mi=0,found=false;
     for(let i=0;i+k<=N-k;i++){if(r.slice(i,i+k)===blk){found=true;const nx=r[i+k];if(nx==='+')pl++;else mi++;}}
     if(found){v=pl>mi?'+':mi>pl?'-':s;break;}}
   marks.push(v);}
  const pc=marks.filter(x=>x==='+').length;return {marks:marks.join(''),verdict:pc>=3?'+':'-'};
}
module.exports={norm,crit};
