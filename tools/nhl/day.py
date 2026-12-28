import re,sys,math,unicodedata
C={'ANA':'Anaheim','BOS':'Boston','BUF':'Buffalo','CGY':'Calgary','CAR':'Carolina','CHI':'Chicago','COL':'Colorado','CBJ':'Columbus','DAL':'Dallas','DET':'Detroit','EDM':'Edmonton','FLA':'Florida','LAK':'Los Angeles','MIN':'Minnesota','MTL':'Montreal','NYI':'NY Islanders','NYR':'NY Rangers','NSH':'Nashville','NJD':'New Jersey','OTT':'Ottawa','PHI':'Philadelphia','PIT':'Pittsburgh','SJS':'San Jose','SEA':'Seattle','STL':'St. Louis','TBL':'Tampa Bay','TOR':'Toronto','UTA':'Utah','VAN':'Vancouver','VGK':'Vegas','WSH':'Washington','WPG':'Winnipeg'}
RU={'Anaheim':'Анахайм','Boston':'Бостон','Buffalo':'Баффало','Calgary':'Калгари','Carolina':'Каролина','Chicago':'Чикаго','Colorado':'Колорадо','Columbus':'Коламбус','Dallas':'Даллас','Detroit':'Детройт','Edmonton':'Эдмонтон','Florida':'Флорида','Los Angeles':'Лос-Анджелес','Minnesota':'Миннесота','Montreal':'Монреаль','NY Islanders':'Айлендерс','NY Rangers':'Рейнджерс','Nashville':'Нэшвилл','New Jersey':'Нью-Джерси','Ottawa':'Оттава','Philadelphia':'Филадельфия','Pittsburgh':'Питтсбург','San Jose':'Сан-Хосе','Seattle':'Сиэтл','St. Louis':'Сент-Луис','Tampa Bay':'Тампа','Toronto':'Торонто','Utah':'Юта','Vancouver':'Ванкувер','Vegas':'Вегас','Washington':'Вашингтон','Winnipeg':'Виннипег'}
def norm(x): return unicodedata.normalize('NFKD',x).encode('ascii','ignore').decode().replace('NY ','New York ').replace('.','')
def pois(l,k): return math.exp(-l)*l**k/math.factorial(k)
def pw(lh,la):
    p=0
    for i in range(25):
        for j in range(25):
            q=pois(lh,i)*pois(la,j); p+= q if i>j else (q/2 if i==j else 0)
    return round(p*100)
def r1(x): return math.floor(x*10+0.5+1e-9)/10
def ctx(text):
    out=[]
    for b in re.split(r'\n(?=[A-Z]{3} - [A-Z]{3}  \()',text):
        m=re.match(r'([A-Z]{3}) - ([A-Z]{3})  \((\d\d)\.(\d\d) (\d\d:\d\d) UTC\)',b)
        if not m or 'база:' not in b: continue
        h,a=m.group(1),m.group(2)
        hs=re.search(r'%s дома: забито ([\d.]+), пропущено ([\d.]+)'%h,b); as_=re.search(r'%s в гостях: забито ([\d.]+), пропущено ([\d.]+)'%a,b)
        bm=re.search(r'база: хозяева ([\d.]+) \+ гости ([\d.]+) = ([\d.]+)',b)
        gl={}
        for t in (h,a):
            g=re.search(r'Вратари %s[^:]*: (.*)'%t,b).group(1)
            gl[t]=[(x.split('(')[0].strip().split('. ',1)[-1],float(re.search(r'gaa ([\d.]+)',x).group(1))) for x in g.split('; ')]
        rest=re.findall(r'отдых: ([^\n]*)',b)
        out.append(dict(h=h,a=a,day=int(m.group(3)),t=m.group(5),lh=float(bm.group(1)),la=float(bm.group(2)),base=float(bm.group(3)),
            hgf=float(hs.group(1)),hga=float(hs.group(2)),agf=float(as_.group(1)),aga=float(as_.group(2)),gl=gl,arest=rest[1] if len(rest)>1 else '',block=b))
    return out
def model(g):
    base=g['base']; r=r1(base); corr=0; lab='без поправки'
    cand=[]
    if any(gl[0][1]<=2.0 for gl in g['gl'].values()): cand.append(-0.3)
    if 'БЭК' in g['arest'] or 'выезд' in g['arest']: cand.append(0.3)
    if max(g['hga'],g['aga'])>=3.6 or any(gl[0][1]>=3.6 for gl in g['gl'].values()): cand.append(0.3)
    for c in cand:
        v=r1(base+c)
        if abs(v*10%10-5)>1e-6: corr=c; r=v; break
    lab='без поправки' if corr==0 else ('+ 0.3' if corr>0 else '− 0.3')
    return pw(g['lh'],g['la']),r,lab
def digest(text):
    D={}
    for b in text.split('\n\n'):
        m=re.match(r'(.+?) — (.+?)  \(',b)
        if not m: continue
        H,A=m.group(1),m.group(2); d={'H':H,'A':A,'ml':{},'T':{},'F':{}}
        for line in b.split('\n')[1:]:
            line=line.strip()
            mm=re.match(r'(?:(T|F) )?(.+?): ([\d.]+) \((\w+)[^)]*\) \| (?:fair ([\d.]+)\s+([+-][\d.]+)%)?',line)
            if not mm: continue
            k,name,pr,bk,fair,gap=mm.groups(); pr=float(pr); fair=float(fair) if fair else None
            if k=='T':
                side,ln=name.split(); d['T'][side]=(float(ln),pr,bk,fair,float(gap) if gap else None)
            elif k=='F':
                t,ln=name.rsplit(' ',1); d['F'][t]=(float(ln),pr,fair)
            else: d['ml'][name]=(pr,fair)
        D[(norm(H),norm(A))]=d
    return D
def find(D,h,a):
    for (H,A),d in D.items():
        if H.startswith(norm(C[h])) and A.startswith(norm(C[a])): return d
def build(label,ctext,dtext):
    G=ctx(ctext); D=digest(dtext); games=[]; opp={}
    for g in G:
        P,T,lab=model(g); hn,an=C[g['h']],C[g['a']]; gname='%s - %s'%(hn,an); d=find(D,g['h'],g['a'])
        gk='%s — %s (лидеры сезона)'%(' / '.join(x[0] for x in g['gl'][g['h']]),' / '.join(x[0] for x in g['gl'][g['a']]))
        why='%s дома забивает %.2f, пропускает %.2f; %s в гостях %.2f / %.2f. Проекция %.2f %s. Модель %d%% хозяевам.'%(RU[hn],g['hgf'],g['hga'],RU[an],g['agf'],g['aga'],g['base'],lab,P)
        picks=[];skip=[];mk=None
        if d:
            Hf,Af=d['H'],d['A']
            fh,fa=d['ml'][Hf][1],d['ml'][Af][1]
            if fh and fa: mk=round(100*(1/fh)/(1/fh+1/fa))
            fav,dog=(Hf,Af) if P>=50 else (Af,Hf); favs,dogs=(hn,an) if P>=50 else (an,hn)
            picks.append('["ML","%s",%g,undefined,null]'%(favs,d['ml'][fav][0])); opp['%s|%s|ML'%(label,gname)]=d['ml'][dog][0]
            side='Over' if T>d['T']['Over'][0] or (T==d['T']['Over'][0] and g['base']>T) else 'Under'
            if abs(T-d['T']['Over'][0])<1e-9: side='Over' if g['base']>T else 'Under'
            o='Under' if side=='Over' else 'Over'; ln,pr,bk,fair,gap=d['T'][side]
            picks.append('["T","%s %g",%g,undefined,null]'%(side,ln,pr)); opp['%s|%s|T'%(label,gname)]=d['T'][o][1]
            if side=='Over' and bk=='coolbet' and gap and gap>=6.6: why+=' Over у Coolbet на ~%d%% выше Pinnacle.'%round(gap)
            f=d['F'].get(dog)
            if f and f[0]==1.5:
                picks.append('["F","%s +1.5",%g,undefined,null]'%(dogs,f[1])); other=d['F'].get(fav); opp['%s|%s|F'%(label,gname)]=other[1] if other else None
            else: skip.append('["F","%s +1.5 не котируется на якорной линии — книги держат обратную ориентацию форы"]'%dogs)
        mks=', mk:%d'%mk if mk is not None else ''
        e=' {g:"%s", t:"%s"%s, pw:%d, pt:%.1f,\n  gk:"%s",\n  why:"%s",\n  p:[%s]%s}'%(gname,g['t'],mks,P,T,gk,why,','.join(picks),(',skip:[%s]'%','.join(skip)) if skip else '')
        games.append(e)
    return '{d:"%s", games:[\n%s\n]},\n'%(label,',\n'.join(games)),opp
if __name__=='__main__':
    f,label,c,dg=sys.argv[1:5]
    s=open(f).read(); blk,opp=build(label,open(c).read(),open(dg).read())
    i=s.index('const DAYS = [\n')+len('const DAYS = [\n'); s=s[:i]+blk+s[i:]
    i=s.index('const OPP = {\n')+len('const OPP = {\n')
    s=s[:i]+','.join('"%s":%g'%(k,v) for k,v in opp.items() if v)+',\n'+s[i:]
    open(f,'w').write(s); print(blk)
