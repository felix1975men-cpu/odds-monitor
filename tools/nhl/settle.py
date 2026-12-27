import re,sys,csv,unicodedata
def norm(x): return unicodedata.normalize('NFKD',x).encode('ascii','ignore').decode().replace('NY ','New York ').replace('St. ','St ').replace('St Louis','St Louis')
def full_of(short,names):
    s=norm(short).replace('.','')
    for n in names:
        m=norm(n).replace('.','')
        if m.startswith(s) or m==s: return n
    raise KeyError(short)
def settle(html,day,results_csv,mov_txt):
    res=[r for r in csv.reader(open(results_csv))]
    mov=open(mov_txt).read()
    blocks={b.split('\n')[0].strip():b for b in mov.split('\n\n')}
    names=set(); [names.update([r[3],r[4]]) for r in res]
    i=html.index('{d:"%s"'%day); j=html.find('\n{d:"',i+5); j=len(html) if j<0 else j
    seg=html[i:j]; out=[]
    MON=['янв','фев','мар','апр','мая','июн','июл','авг','сен','окт','ноя','дек']
    dd,mm=day.split(); import datetime as _d
    d0=_d.date(2028,MON.index(mm)+1,int(dd)); okd={(d0+_d.timedelta(k)).strftime('%m-%d') for k in (0,1)}
    for g in re.split(r'(?=\n \{g:")',seg):
        m=re.match(r'\n \{g:"([^"]+) - ([^"]+)"',g)
        if not m or 'sc:"' in g: out.append(g); continue
        H=full_of(m.group(1),names); A=full_of(m.group(2),names)
        rr=[x for x in res if x[3]==H and x[4]==A and x[2][5:10] in okd]
        if not rr: out.append(g); continue
        r=rr[-1]; hs,as_=int(r[5]),int(r[6])
        mb=blocks.get('%s - %s'%(H,A),'')
        g=re.sub(r'(t:"[^"]*", )',r'\1sc:"%d:%d", '%(hs,as_),g,count=1)
        def fix(mm):
            cat,sel,odd=mm.group(2),mm.group(3),mm.group(4)
            clv=None
            if cat=='ML':
                T=full_of(sel,[H,A]); win=(T==H)==(hs>as_); res_='W' if win else 'L'
                l=re.search(r'ML %s\s+[\d.]+>[\d.]+ ([+-][\d.]+)%%'%re.escape(T),mb)
            elif cat=='T':
                side,ln=sel.split(); ln=float(ln); tot=hs+as_
                res_='W' if (tot>ln)==(side=='Over') else 'L'
                l=re.search(r'T %s %s\s+[\d.]+>[\d.]+ ([+-][\d.]+)%%'%(side,('%g'%ln)),mb)
            else:
                t,ln=sel.rsplit(' ',1); T=full_of(t,[H,A]); ln=float(ln)
                mar=(hs-as_) if T==H else (as_-hs)
                res_='W' if mar+ln>0 else 'L'
                l=re.search(r'F %s %s\s+[\d.]+>[\d.]+ ([+-][\d.]+)%%'%(re.escape(T[:12]),re.escape('%+g'%ln)),mb)
            clv=l.group(1).lstrip('+') if l else 'null'
            return '%s,%s,"%s"]'%(mm.group(1),clv,res_)
        g=re.sub(r'(\["(ML|T|F)","([^"]*)",([\d.]+)),undefined,null\]',fix,g)
        out.append(g)
    return html[:i]+''.join(out)+html[j:]
if __name__=='__main__':
    f,day,rc,mv=sys.argv[1:5]; s=open(f).read(); open(f,'w').write(settle(s,day,rc,mv))
