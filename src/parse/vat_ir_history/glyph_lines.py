"""Rebuild RTL lines from glyph positions. usage: geo.py pdf first last"""
import sys,re,unicodedata,fitz
MARK=re.compile('[\u064b-\u0652\u0670]')
def lines(page):
    cs=[]
    for b in page.get_text('rawdict')['blocks']:
        for l in b.get('lines',[]):
            for s in l['spans']:
                ch=[(c['bbox'][0],c['bbox'][2],c['origin'][1],c['c'],s['size']) for c in s['chars']]
                LIG={'ا':'\ufefb','أ':'\ufef7','إ':'\ufef9','آ':'\ufef5'}
                skip=set()
                for i,c in enumerate(ch):
                    if c[3] in LIG and c[1]-c[0]<0.01:
                        for j in (i+1,i-1):
                            if 0<=j<len(ch) and ch[j][3]=='ل' and min(abs(ch[j][1]-c[0]),abs(ch[j][0]-c[0]))<0.3:
                                ch[j]=(ch[j][0],ch[j][1],ch[j][2],LIG[c[3]],ch[j][4]); skip.add(i); break
                cs+=[c for i,c in enumerate(ch) if i not in skip]
    rows=[]
    for c in sorted(cs,key=lambda c:c[2]):
        if rows and abs(rows[-1][0]-c[2])<3.5: rows[-1][1].append(c)
        else: rows.append([c[2],[c]])
    return rows
def rebuild(row):
    cs=[c for c in row if c[3]!='\u0640']
    # marks sort by centre; bases by right edge
    ink=[c for c in cs if not c[3].isspace()]
    ink.sort(key=lambda c:-(c[0]+c[1])/2)
    base=[c for c in ink if not MARK.match(c[3])]
    kash=[c for c in row if c[3]=='\u0640']
    out=[]
    for i,c in enumerate(base):
        if i:
            p=base[i-1]; gap=p[0]-c[1]
            cov=sum(max(0,min(k[1],p[0])-max(k[0],c[1])) for k in kash)
            if gap-cov>c[4]*0.13: out.append((' ',c[1],p[0]))
        out.append((c[3],c[0],c[1]))
    # attach marks to the nearest base letter
    marks={}
    for m in ink:
        if MARK.match(m[3]):
            x=(m[0]+m[1])/2
            ks=[k for k in range(len(out)) if out[k][0]!=' ']
            if not ks: continue
            j=min(ks,key=lambda k:abs((out[k][1]+out[k][2])/2-x))
            marks.setdefault(j,[]).append(m[3])
    t=''.join(o[0]+''.join(marks.get(j,[])) for j,o in enumerate(out))
    t=unicodedata.normalize('NFKC',t)
    t=re.sub(r'[0-9A-Za-z][0-9A-Za-z./,:-]*[0-9A-Za-z]',lambda m:m[0][::-1],t)
    return t.translate(str.maketrans('()[]',')(]['))
if __name__=='__main__':
    d=fitz.open(sys.argv[1])
    for n in range(int(sys.argv[2])-1,int(sys.argv[3])):
        print('=== page',n+1)
        for y,r in lines(d[n]):
            t=rebuild(r).strip()
            if t: print(t)
