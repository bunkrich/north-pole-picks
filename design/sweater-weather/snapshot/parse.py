import json,re,html,os
S=json.load(open('sel.json')); idx=json.load(open('movies_index.json')); by={m['id']:m for m in idx}
def txt(s): return re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>','',s))).strip()
def one(p,h,g=1,fl=re.S):
    m=re.search(p,h,fl); return m.group(g) if m else None
out={}; need=set()
for i in S['sel']:
    f=f'mv/{i}.html'
    if not os.path.exists(f) or os.path.getsize(f)<5000: continue
    h=open(f).read(); h=h[h.find('<main'):]
    b=dict(by[i]); d={}
    meta=txt(one(r'<div class="mv-head">.*?<p class="meta">(.*?)</p>',h) or '')
    parts=[p.strip() for p in meta.split('·')]
    d['genres']=parts[-1] if parts and re.search('[A-Za-z]{4}',parts[-1]) and not re.match(r'^\d',parts[-1]) and len(parts)>1 else ''
    d['tagline']=txt(one(r'<p class="tagline">(.*?)</p>',h) or '')
    d['overview']=txt(one(r'<p class="overview">(.*?)</p>',h) or '')
    mut=[txt(x) for x in re.findall(r'<p class="muted">(.*?)</p>',h[:h.find('class="wrap two"')] if 'class="wrap two"' in h else h)]
    d['credits']=[x for x in mut if x.startswith(('Directed','Starring'))]
    tg=one(r'<div class="tags">(.*?)</div>',h) or ''
    d['tags']=[[html.unescape(b_),a] for a,b_ in re.findall(r'href="/best/([^/]+)/">(.*?)</a>',tg)]
    rb=one(r'<div class="ratebox">(.*?)</div></div>',h) or ''
    d['rate']=[[txt(a),txt(b_)] for a,b_ in re.findall(r'<li[^>]*><span>(.*?)</span><b>(.*?)</b></li>',rb)]
    d['badge']=txt(one(r'<span class="badge[^"]*">(.*?)</span>',rb) or '')
    d['cta']=txt(one(r'<a class="btn" href="#watch"[^>]*>(.*?)</a>',h) or '')
    w=one(r'<div id="watch">(.*?)</div>\s*<div class="picks-col">',h) or one(r'<div id="watch">(.*?)</section>',h) or ''
    d['moves']=[txt(x) for x in re.findall(r'<li class="[^"]*">(.*?)</li>',one(r'<ul class="moves">(.*?)</ul>',w) or '')]
    pr=[]
    for name,ul in re.findall(r'<div class="prow"><h3>(.*?)</h3><ul>(.*?)</ul></div>',w,re.S):
        items=[]
        for sp in re.findall(r'<span>(.*?)</span></a>',ul,re.S):
            sm=one(r'<small>(.*?)</small>',sp); nm=txt(re.sub(r'<small>.*?</small>','',sp))
            items.append([nm,txt(sm)] if sm else [nm])
        pr.append([txt(name),items])
    d['prov']=pr
    d['tmdb']=one(r'href="(https://www\.themoviedb\.org/movie/[^"]+)"',w) or ''
    sb=one(r'<div class="scorebox">(.*?)</div>',h) or ''
    d['picks']=txt(one(r'<b class="pnum">(.*?)</b>',sb) or '')
    d['sub']=[[txt(a),txt(b_)] for a,b_ in re.findall(r'<li><span>(.*?)</span><b>(.*?)</b></li>',sb)]
    d['conf']=txt((one(r'<p class="muted conf">(.*?)</p>',sb) or '').split('·')[0])
    d['scorenote']=txt(one(r'<div class="scorebox">.*?</div>\s*<p class="muted small">(.*?)</p>',h) or '')
    bts=one(r'id="behind-the-scenes">(.*?)</section>',h) or ''
    facts=[]
    for a,b_ in re.findall(r'<li><span>(.*?)</span><b>(.*?)</b></li>',one(r'<ul class="facts-kv">(.*?)</ul>',bts) or ''):
        b_=re.sub(r'<a class="sref".*?</a>','',b_); sm=one(r'<small>(.*?)</small>',b_); main=txt(re.sub(r'<small>.*?</small>','',b_))
        facts.append([txt(a),main,txt(sm) if sm else ''])
    d['facts']=facts
    d['fun']=[txt(re.sub(r'<a class="sref".*?</a>','',x)) for x in re.findall(r'<li>(.*?)</li>',one(r'<ul class="fun">(.*?)</ul>',bts) or '')][:3]
    d['src']=[txt(x) for x in re.findall(r'<li><a [^>]*>(.*?)</a></li>',one(r'<details class="srcl">(.*?)</details>',bts) or '')]
    rk=one(r'<ul class="rk">(.*?)</ul>',h) or ''
    d['ranks']=[[a,txt(b_),html.unescape(l),u] for a,b_,u,l in re.findall(r'<li><b>(#\d+)</b>(.*?)<a href="/([^"]+)/">(.*?)</a></li>',rk)]
    g=one(r'id="drinking-game">(.*?)</section>',h) or ''
    d['game']=[[c,txt(x)] for c,x in re.findall(r'<li class="(\w+)">(.*?)</li>',g)]
    al=h[h.find('More like this'):] if 'More like this' in h else ''
    d['like']=re.findall(r'<a class="card" href="/movie/([^/]+)/"',al)[:6]
    d['trailer']=one(r'href="(https://www\.youtube\.com/watch[^"]+)"',h) or ''
    d['ranks']=d['ranks'][:6]; d['facts']=d['facts'][:5]; d.pop('src',None); d.pop('scorenote',None)
    need.update(d['like'])
    b['d']=d; out[i]=b
for n in need:
    if n not in out and n in by: out[n]=dict(by[n])
# catalog facts from the full public index (real counts)
main=[m for m in idx if not m.get('x')]
import collections
tagc=collections.Counter(t for m in main for t in m.get('v',[])); svc=collections.Counter(t for m in main for t in m.get('w',[]))
dec=collections.Counter((m['y']//10)*10 for m in main if m.get('y'))
cat={'total':len(main),'secret':len(idx)-len(main),'new':sum(1 for m in main if m.get('nw')),'y2026':sum(1 for m in main if m['y']==2026),'tags':dict(tagc),'svc':dict(svc),'dec':{str(k):v for k,v in sorted(dec.items())},'oldest':min(m['y'] for m in main if m.get('y')),'scored':sum(1 for m in main if m.get('s')),'toppick':sum(1 for m in main if m.get('tp')),'rt':round(sum(m['rt'] for m in main if m.get('rt'))/60)}
data={'movies':list(out.values()),'order':{'pop':[i for i in S['pop'] if i in out],'hallmark':[i for i in S['hall'] if i in out],'hulu':[i for i in S['hulu'] if i in out],'new':[[i,w] for i,w in S['new'] if i in out]},'cat':cat}
json.dump(data,open('../build/data.json','w'),separators=(',',':'),ensure_ascii=False)
EMO=re.compile('[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F\u23F3\u25B6]+ ?')
def clean(o):
    if isinstance(o,str): return EMO.sub('',o).replace('★','★').strip()
    if isinstance(o,list): return [clean(x) for x in o]
    if isinstance(o,dict): return {k:clean(v) for k,v in o.items()}
    return o
data=clean(data)
json.dump(data,open('../build/data.json','w'),separators=(',',':'),ensure_ascii=False)
print(len(out),sum(1 for m in out.values() if 'd' in m),os.path.getsize('../build/data.json'))
print(json.dumps(out['elf-2003'],ensure_ascii=False)[:3500])
print(cat['total'],cat['secret'],cat['new'],cat['y2026'],cat['svc'],cat['oldest'],cat['scored'],cat['toppick'],cat['rt'])
print(sorted(cat['tags'].items(),key=lambda x:-x[1])[:60])
print(json.dumps(out['christmas-in-canterbury-2026'],ensure_ascii=False)[:1500])
