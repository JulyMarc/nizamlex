import json,re
O='/tmp/claude-1002/s/581415614052/scratchpad/vatir/'
d=json.load(open(O+'rows.json')); rows=d['rows']; foot={int(k):v for k,v in json.load(open(O+'foot.json'))['foot'].items()}
RES=re.compile(r'\)\s*([\d]+(?:\s*-\s*[\d]+){2})\s*\(')
heads=[(85,104,142),(90,334,149),(91,573,150),(94,77,151),(99,214,161),(100,233,166),(105,251,176),(105,484,177),(106,74,178),(108,74,179),(114,74,183),(118,504,194),(122,260,196),(124,74,197),(134,103,218),(138,260,227),(139,74,228),(143,188,233),(143,361,234),(152,348,257),(157,74,261)]
START=re.compile(r'^(\d{1,2}\s*-|\d{1,2}\s*\.|[()]?\s*(?:هـ|[أ-ي])\s*[()-]|.{0,6}جديدة|تحذف|حذف|.{0,12}جديدة|إضافة|المادة)')
out=[]
for r in rows:
    b,a=' '.join(r['before']).strip(),' '.join(r['after']).strip()
    if not b and not a: continue
    join=r['top'] and not(START.match(b) and START.match(a))
    if join: o=out[-1]; o['before']+=r['before']; o['after']+=r['after']; o['marks']+=[m[0] for m in r['marks']]; o['pages'].append(r['page'])
    else: out.append({'art':r['art'],'pages':[r['page']],'y':r['y'][0],'before':list(r['before']),'after':list(r['after']),'marks':[m[0] for m in r['marks']]})
arts=[]
for o in out:
    if o['art'] not in arts: arts.append(o['art'])
    h=[k for p,y,k in heads if (p,y)<=(o['pages'][0],o['y'])]; o['head']=None
    if h:
        p,y,k=next(x for x in heads if x[2]==h[-1])
        # the heading marker belongs to this article only if no other heading lies between
        o['head']=k if o.get('art')==next((q['art'] for q in out if (q['pages'][0],q['y'])>=(p,y)),None) else None
json.dump(out,open(O+'pairs.json','w'),ensure_ascii=False,indent=0)
print(len(out),'pairs',len(arts),'articles')
res=lambda k: [re.sub(r'\s','',x) for x in RES.findall(foot[k][1])]
n0=0
for i,o in enumerate(out):
    t=sum(o['marks']==[] for _ in [0]); n0+=bool(t and not o['head'])
    print(i,o['pages'],o['art'][:28],'|',' '.join(o['before'])[:38],'|',' '.join(o['after'])[:38],'|',o['marks'],[res(k) for k in o['marks']],('H',o['head'],res(o['head'])) if o['head'] else '')
print('no marker',n0)
