import re,sys,difflib,json
sys.path.insert(0,'/home/rumen/projects/nizamlex/src/parse')
import vat_ir_tenth_edition as v
W=lambda s:[w for w in re.findall('[ء-ي]+',re.sub('[\u064b-\u0652\u0640]','',s)) if len(w)>1]
def words(f):
    out=[];page=0;foot=False
    for l in open(f):
        l=l.strip()
        if l.startswith('=== page'): page=int(l.split()[-1]); foot=False; continue
        if re.match(r'^(الصفحة\s*\d*|\d+)$',l) or '....' in l: continue
        if re.search(r'بموجب قرار مجلس|بناء على قرار مجلس|والدخل رقم|الموافق \d{4}/|^\W*(الموافق|وتاريخ) ',l) and re.search(r'14[34]\d|رقم',l): continue
        out+=[(w,page) for w in W(l)]
    return out
T=v.parse()
A=[]; 
for k in v.KEYS:
    A+=[(w,k) for w in W(T[k]['body'])]
if __name__=='__main__':
    for f in ('ed4.txt','ed7.txt'):
        B=words(f); a=[x[0] for x in A]; b=[x[0] for x in B]
        m=difflib.SequenceMatcher(None,a,b,autojunk=False); 
        # diff per article
        res={}
        for t,i1,i2,j1,j2 in m.get_opcodes():
            if t=='equal': continue
            k=A[min(i1,len(A)-1)][1]; r=res.setdefault(k,[0,0,[]]); r[0]+=i2-i1; r[1]+=j2-j1; r[2].append((' '.join(a[i1:i2])[:70],' '.join(b[j1:j2])[:70]))
        print('==',f,len(a),len(b),'articles with differences',len(res)); json.dump(res,open(f+'.diff.json','w'),ensure_ascii=False)
        print({k:(r[0],r[1]) for k,r in res.items()})
