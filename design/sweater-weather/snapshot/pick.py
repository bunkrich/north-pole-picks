import json,re,html
idx=json.load(open('movies_index.json'))
by={m['id']:m for m in idx}
def ids_from(page,limit,section=None):
    h=open(page).read()
    if section:
        i=h.find(section); h=h[i:]
    out=[]
    for m in re.finditer(r'<a class="card" href="/movie/([^/]+)/"',h):
        if m.group(1) not in out: out.append(m.group(1))
        if len(out)>=limit: break
    return out
home=open('home_.html').read()
# new strip
i=home.find('newstrip'); j=home.find('id="grid"')
new=[]
for m in re.finditer(r'<a class="card" href="/movie/([^/]+)/".*?<p class="meta">(.*?)</p>',home[i:j],re.S):
    new.append((m.group(1),html.unescape(m.group(2))))
print(len(new),new[:14])
pop=ids_from('home_.html',60,'id="grid"')
hall=ids_from('home_best_hallmark_.html',20)
hulu=ids_from('home_streaming_hulu_.html',20)
sel=[]
for x in pop[:54]+hall+hulu+[n[0] for n in new[:10]]:
    if x not in sel: sel.append(x)
print(len(sel), sum(1 for s in sel if s in by))
print('hallmark tag count',sum(1 for m in idx if 'hallmark' in m.get('v',[])),'hulu',sum(1 for m in idx if 'hulu' in m.get('w',[])), 'total',len(idx),'y2026',sum(1 for m in idx if m['y']==2026))
print([m for m in idx if not m.get('s')][:2])
json.dump({'sel':sel,'pop':pop,'hall':hall,'hulu':hulu,'new':new},open('sel.json','w'))
# what is in index beyond 3143?
import collections
print(collections.Counter(tuple(sorted(k for k in m.keys())) for m in idx).most_common(6))
