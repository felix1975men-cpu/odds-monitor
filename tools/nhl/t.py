import re,sys,glob; sys.path.insert(0,'/home/claude/w')
from v import verdict
meth=open('/mnt/user-data/outputs/nhl-totals-method.html',encoding='utf-8').read()
MK={}
for d,g,h,a,x in re.findall(r'\{d:"([^"]+)",g:"([^"]+)",line:[\d.]+,(?:tot:\d+,)?h:"([^"]+)",a:"([^"]+)",x:"([^"]+)"\}',meth): MK[(d,g)]=(h,a,x)
def parse(t):
    t=re.sub(r'\n\(\d/\d\)\n\n','\n',t)
    out=[]
    for b in re.split(r'\n\s*\d+\. ',t.split('метод по тоталам')[1])[1:]:
        lines=[l.strip() for l in b.split('\n')]
        line=float(re.search(r'тотал ([\d.]+)',lines[0]).group(1))
        codes=[l.split()[0] for l in lines if re.match(r'[A-Z]{3} (дома|гости)',l)]
        rows=[]
        for l in lines[1:]:
            if re.match(r'([A-Z]{3} (дома|гости)|очные)',l): rows.append(''); continue
            if l and re.fullmatch(r'[+\- ]+',l): rows[-1]+=l.replace(' ','')
        out.append((f'{codes[0]} - {codes[1]}',line,rows))
    return out
if __name__=='__main__':
    ok=bad=0
    for f in glob.glob('/mnt/user-data/uploads/*attachment.txt'):
        t=open(f,encoding='utf-8').read()
        if 'NHL — метод по тоталам' not in t: continue
        ds=set(d for (d,g) in MK)
        for g,l,rows in parse(t):
            if len(rows)!=3: continue
            got=tuple(verdict(z)[0] for z in rows)
            cand=[k for k in MK if k[1]==g]
            if any(MK[k]==got for k in cand): ok+=1
            else: bad+=1; print(f[-30:],g,got,[MK[k] for k in cand][-2:])
    print(ok,bad)
