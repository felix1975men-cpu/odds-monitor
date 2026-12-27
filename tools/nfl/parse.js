const fs=require('fs');const {norm,crit}=require('./engine.js');
module.exports=function(file){const txt=fs.readFileSync(file,'utf8').replace(/−/g,'-');const post=txt.split('📐 NFL тотал-метод')[1]||'';
 const out={};const blocks=post.split(/\n(?=\S.+ - .+  нед\.\d+ · )/).slice(1);
 for(const b of blocks){const m=b.match(/^(.+?) - (.+?)  нед\.\d+ · (\d\d\.\d\d) (\d\d:\d\d) · тотал ([\d.]+)/);if(!m)continue;
  const sec=k=>{const mm=b.match(new RegExp(k+' \\(\\d+\\)\\n((?:  .*\\n?)+)'));return mm?norm(mm[1]):'';};
  out[m[1]+' - '+m[2]]={d:m[3],tm:m[4],line:+m[5],h:sec('дома'),a:sec('в гостях'),x:sec('очные')};}
 return out;};
