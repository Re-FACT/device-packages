import re,sys,html,json,collections
t=open(sys.argv[1],errors='replace').read()
M=json.load(open(sys.argv[2]))['INT']
strip=lambda s:html.unescape(re.sub('<[^>]+>','',s)).strip()
STEP={'PASS_W':(1,0),'PASS_E':(-1,0),'PASS_S':(0,1),'PASS_N':(0,-1)}
parent={}; term={}
for tb in re.findall(r'<table>(.*?)</table>',t,re.S):
    rows=[[strip(x) for x in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>',r,re.S)] for r in re.findall(r'<tr>(.*?)</tr>',tb,re.S)]
    if len(rows[0])==3 and rows[0][1] in STEP:
        for w,p,tm in rows[1:]:
            if p.startswith('→'): parent[w]=(p[1:].strip(),STEP[rows[0][1]])
            if tm: term.setdefault(rows[0][2],{})[w]=tm[1:].strip()
def root(w):
    x=y=0
    while w in parent:
        w,(dx,dy)=parent[w]; x+=dx;y+=dy
    return w,x,y
reach=collections.defaultdict(list)
for w in parent:
    if re.match(r'(SNG|DBL|QUAD)_',w):
        r,x,y=root(w); reach[r].append((w,x,y))
# one representative per class/direction
for cl in ('SNG','DBL','QUAD'):
    print('==',cl)
    for d in ('E','N','W','S','EE','NN','WW','SS','NE','NW','SE','SW'):
        r=f'{cl}_{d}0[0]'
        if r not in M: continue
        for i in range(8 if cl=='SNG' else 4):
            r=f'{cl}_{d}0[{i}]'
            pts=sorted(reach[r],key=lambda p:abs(p[1])+abs(p[2]))
            sig=' '.join(f'{p[0].split("_",1)[1]}@({p[1]},{p[2]})' for p in pts)
            if i==0 or (cl=='SNG' and i in(3,4,7)) or (cl!='SNG' and i==3): print(f'{r}: {sig}')
# which taps feed muxes
use=collections.Counter()
for d,s in M.items():
    for w in s:
        if re.match(r'(SNG|DBL|QUAD)_',w):
            r,x,y=root(w); use[(w.split('_')[0],abs(x)+abs(y),'to '+('IMUX' if d.startswith('IMUX') else d.split('_')[0]))]+=1
for k,v in sorted(use.items()): print('tap',k,v)
# drivers of each routing mux by source class, one example per wire type
for d in ('SNG_E0[0]','DBL_EE0[0]','QUAD_EE0[0]','DBL_NE0[0]','IMUX_CLK[0]','IMUX_SR[0]','IMUX_GFAN[0]'):
    print(d,M[d])
# turn statistics
dirv={'E':(1,0),'W':(-1,0),'N':(0,1),'S':(0,-1),'EE':(1,0),'WW':(-1,0),'NN':(0,1),'SS':(0,-1),'NE':(1,1),'NW':(-1,1),'SE':(1,-1),'SW':(-1,-1)}
ang=collections.Counter()
import math
for d,s in M.items():
    md=re.match(r'(SNG|DBL|QUAD)_([NSEW]+)0',d)
    if not md: continue
    for w in s:
        ms=re.match(r'(SNG|DBL|QUAD)_([NSEW]+)',w)
        if ms:
            a,b=dirv[ms.group(2)],dirv[md.group(2)]
            ang[round(abs(math.degrees(math.atan2(a[0]*b[1]-a[1]*b[0],a[0]*b[0]+a[1]*b[1]))))]+=1
print('turn angle histogram',sorted(ang.items()))
io=collections.Counter()
for d,s in M.items():
    for w in s:
        if w.startswith('OUT'): io[w]+=1
print('OUT fanout',sorted(set(io.values())),len(io))
print('terms',{k:len(v) for k,v in term.items()})
