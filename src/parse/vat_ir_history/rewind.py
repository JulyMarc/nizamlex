import json,re,sys,difflib
sys.path.insert(0,'/home/rumen/projects/nizamlex/src/parse')
import vat_ir_tenth_edition as v
from cmp2 import W,words
P=json.load(open('pairs.json')); F=json.load(open('foot.json'))['foot']; T=v.parse()
canon={'7-2-20':'2020-07','2-3-20':'2020-07','1-5-20':'2020-10a','6-5-20':'2020-10b','06-02-21':'2021-11','7-2-21':'2021-12','05-09-22':'2022-12','1-4-23':'2023-06','23-4-2':'2023-06','01-06-24':'2025-04','9-3-19':'2019-07','2-4-17':'2018-01'}
def R(k):
    r=re.findall(r'\)\s*([\d]+(?:\s*-\s*[\d]+){2})\s*\(',F[str(k)][1]); return canon[re.sub(r'\s','',r[0])]
OV={50:'2022-12',**dict.fromkeys((3,4,5,8,43,56,58,59,62,69,75,111,132,134,169),'2023-06'),**dict.fromkeys((55,57,60),'2022-12'),81:'2020-10a',168:'2020-10a',87:'2021-12',92:'2021-12',125:'2021-12',104:'2020-07',9:'2020-07',10:'2020-10a'}
EXTRA={'الثالثة عشر':'13','الرابعة عشر':'14','الخامسة عشر':'15','السابعة عشر':'17'}
ords={re.sub(r'[^ء-ي]','',a['ordinal']):k for k,a in T.items()}
def key(o):
    s=o['art'].replace('المادة','',1).strip(); n=re.sub(r'[^ء-ي]','',s)
    if 'مكر' in s: return '32bis' if 'الثلاثون' in s and 'الثانية' in s else ('36bis2' if '2' in s else '36bis')
    if s in EXTRA: return EXTRA[s]
    c=difflib.get_close_matches(n,ords,1,.6); return ords[c[0]] if c else '?'+s
for i,o in enumerate(P):
    o['i']=i; o['key']=key(o); o['when']=OV.get(i) or (R(o['marks'][-1]) if o['marks'] else R(o['head']) if o['head'] else None)
    o['b']=' '.join(o['before']).strip(); o['a']=' '.join(o['after']).strip()
    o['new']=bool(re.search(r'جديدة',o['b'][:40])) and len(o['b'])<40
    o['del']=bool(re.match(r'^(تحذف|حذف)',o['a'])) and len(o['a'])<40
def apply_back(art,o,log):
    """art: list of words; returns art before the change"""
    a=W(o['a']); b=W(o['b'])
    if o['del']:
        art=art+['§']+b; log.append((o['i'],'reinsert',1)); return art
    m=difflib.SequenceMatcher(None,art,a,autojunk=False); bl=[x for x in m.get_matching_blocks() if x.size>=2]
    if not bl: log.append((o['i'],'NOT FOUND',0)); return art
    s,e=bl[0].a-bl[0].b,bl[-1].a+bl[-1].size+(len(a)-bl[-1].b-bl[-1].size); s=max(0,s); e=min(len(art),e)
    r=difflib.SequenceMatcher(None,art[s:e],a,autojunk=False).ratio()
    log.append((o['i'],'new' if o['new'] else 'swap',round(r,3)))
    return art[:s]+([] if o['new'] else b)+art[e:]
if __name__=='__main__':
    print('no date',[o['i'] for o in P if not o['when']],'bad key',[o['key'] for o in P if o['key'][0]=='?'])
    art={k:W(T[k]['body']) for k in v.KEYS}; log=[]
    def back(limit):
        for o in sorted([o for o in P if o['when']>=limit and not o.get('done')],key=lambda o:(o['when'],o['i']),reverse=True):
            o['done']=1
            if 'عنوان المادة' in o['b'][:40]+o['a'][:40] : continue
            if o['new'] and o['b'].startswith('مادة'): art[o['key']]=[]; continue
            art[o['key']]=apply_back(art[o['key']],o,log)
    for lim,f in (('2021-12','ed7.txt'),('2020-10','ed4.txt')):
        back(lim); B=[x[0] for x in words(f)]
        print('==',lim,f,'weak matches',[l for l in log if l[2]<.93]); log.clear()
        A=[(w,k) for k in v.KEYS for w in sorted([0]) or [0] for w in art[k]]
        a=[x[0] for x in A]; m=difflib.SequenceMatcher(None,a,B,autojunk=False); res={}
        for t,i1,i2,j1,j2 in m.get_opcodes():
            if t=='equal': continue
            res.setdefault(A[min(i1,len(A)-1)][1],[]).append((' '.join(a[i1:i2])[:110],' '.join(B[j1:j2])[:110]))
        n=sum(len(x) for x in res.values()); print(len(a),len(B),'articles differing',len(res),'places',n)
        json.dump(res,open('rw-'+f+'.json','w'),ensure_ascii=False,indent=0)
        print({k:len(x) for k,x in res.items()})
