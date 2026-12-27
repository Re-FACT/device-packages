import re,sys,json,html,collections
t=open(sys.argv[1],errors='replace').read()
strip=lambda s:html.unescape(re.sub('<[^>]+>','',s)).strip()
mux={}; kinds=collections.Counter()
for tb in re.findall(r'<table>(.*?)</table>',t,re.S):
    c=strip(re.search(r'<caption>(.*?)</caption>',tb,re.S).group(1)) if '<caption>' in tb else ''
    m=re.match(r'spartan6 (\S+) switchbox (\S+) (muxes|permanent buffers|programmable buffers|programmable inverters|pass transistors|bidirectional pass transistors|pairs muxes|pair muxes)\s*(.*)',c)
    if not m:
        if 'switchbox' in c: kinds['UNPARSED '+c]+=1
        continue
    tile,sb,kind,dst=m.groups(); kinds[(tile,kind)]+=1
    rows=[[strip(x) for x in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>',r,re.S)] for r in re.findall(r'<tr>(.*?)</tr>',tb,re.S)]
    if kind=='muxes':
        src=[r[-1] for r in rows[2:] if r[-1] not in('off','Source')]
        mux.setdefault(tile,{})[dst]=src
    elif tile=='INT': 
        for r in rows[1:]: mux.setdefault(tile+':'+kind,{})[r[0]]=r[1:]
print(kinds)
json.dump(mux,open(sys.argv[2],'w'))
M=mux['INT']
def cls(w):
    m=re.match(r'(SNG|DBL|QUAD)_([A-Z]+)(\d)',w)
    if m: return m.group(1)
    for p in ('IMUX_LOGICIN','IMUX_GFAN','IMUX_CLK','IMUX_SR','OUT','PULLUP','HCLK','GCLK'):
        if w.startswith(p): return p+('_BOUNCE' if 'BOUNCE' in w else '')
    return w
fan=collections.defaultdict(list); mat=collections.Counter()
for d,s in M.items():
    fan[cls(d)].append(len(s))
    for x in s: mat[(cls(x),cls(d))]+=1
for k,v in fan.items(): print('dst',k,'muxes',len(v),'fanin',min(v),max(v),sum(v))
srcs=sorted({a for a,b in mat}); dsts=['SNG','DBL','QUAD','IMUX_LOGICIN','IMUX_CLK','IMUX_SR','IMUX_GFAN']
print('src\\dst',dsts)
for s in srcs: print(s,[mat[(s,d)] for d in dsts])
print('total mux inputs',sum(len(s) for s in M.values()),'muxes',len(M))
print('sample', 'IMUX_LOGICIN[0]',M.get('IMUX_LOGICIN[0]'),'\nQUAD', [k for k in M if k.startswith('QUAD_EE4[0')], M.get('QUAD_EE4[0]'))
print(sorted(k for k in M if not k.startswith('IMUX_LOGICIN'))[:200])
