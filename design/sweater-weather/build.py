import json, os, base64
B=os.path.dirname(os.path.abspath(__file__))
rd=lambda f: open(os.path.join(B,f),encoding='utf-8').read()
meta=json.load(open(os.path.join(B,'obj/meta.json')))
obj=[];tot=0
for n,m in meta.items():
    b=open(os.path.join(B,'obj',n+'.webp'),'rb').read(); tot+=len(b)
    obj.append('.o-%s{background-image:url(data:image/webp;base64,%s)}'%(n,base64.b64encode(b).decode()))
kb=str(round(tot/1024))
fab=json.load(open(os.path.join(B,'fabrics.json')))
css=rd('style.css').replace('/*OBJECTS*/','\n'.join(obj)).replace('/*FABRICS*/',':root{'+';'.join('--f-%s:%s'%(k,v) for k,v in fab.items() if not k.startswith('_'))+'}')
data=json.dumps(json.loads(rd('data.json')),separators=(',',':'),ensure_ascii=False).replace('</','<\\/')
html=rd('shell.html').replace('/*CSS*/',css).replace('/*DATA*/',data).replace('/*JS*/',rd('app.js').replace('/*TOYKB*/',kb))
os.makedirs(os.path.join(B,'dist'),exist_ok=True)
open(os.path.join(B,'dist','index.html'),'w',encoding='utf-8').write(html)
print(len(html),'toys KB',kb)
