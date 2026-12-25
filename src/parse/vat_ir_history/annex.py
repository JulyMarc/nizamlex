import fitz,re,json,html,subprocess,sys
sys.path.insert(0,'/home/rumen/projects/nizamlex/src/parse')
import vat_ir_tenth_edition as v
O='/tmp/claude-1002/s/581415614052/scratchpad/vatir/'
doc=fitz.open(str(v.PDF))
xml=subprocess.run(["pdftotext","-bbox","-f","84","-l","160",str(v.PDF),"-"],capture_output=True,text=True).stdout.split('<page ')[1:]
def lines(ws):
    rows=[]
    for w in sorted(ws,key=lambda w:w[1]):
        if rows and w[1]-rows[-1][0][1]<8: rows[-1].append(w)
        else: rows.append([w])
    out=[]
    for r in rows:
        r.sort(key=lambda w:-w[2]); j=[]
        for w in r:
            if j and re.search(r"[ء-ي\u064b-\u0652]$",j[-1][3]) and re.match(r"[ء-ي]",w[3]) and (j[-1][0]-w[2]<1.0 or re.match(r"ا(?![ء-ي])",w[3])): j[-1][0]=w[0]; j[-1][3]+=w[3]
            else: j.append(list(w))
        s=' '.join(w[3] for w in j)
        for a,b in v.SPACING: s=re.sub(rf"(?<![ء-ي]){a}(?![ء-ي])",b,s)
        out.append((r[0][1],max(w[2] for w in r),s))
    return out
rows=[]; art=None; last=139; foot={}; log=[]
for n,px in enumerate(xml,84):
    big=[];small=[];mk=[]
    for x0,y0,x1,y1,raw in v.WORD.findall(px):
        x0,y0,x1,y1=map(float,(x0,y0,x1,y1)); t=v.logical(html.unescape(raw)).strip()
        if not t or y0>v.FOOTER_TOP: continue
        if y1-y0<v.BODY_MIN_HEIGHT and not re.fullmatch('[–.-]',t): small.append([x0,y0,x1,t])
        elif not re.fullmatch(rf"[{v.MARKS}]+",t): big.append([x0,y0,x1,t])
    V=[];hdr=[];rule=None
    for g in doc[n-1].get_drawings():
        for it in g['items']:
            r=it[1] if it[0]=='re' else fitz.Rect(it[1],it[2]).normalize() if it[0]=='l' else None
            if r is None: continue
            if r.width>100 and 15<r.height<70: hdr.append((r.y0,r.y1))
            elif r.height>8 and r.width<3: V.append((r.x0,r.y0,r.y1))
            elif r.height<3 and 130<r.width<160 and r.x1>535: rule=max(rule or 0,r.y0)
    hdr=sorted({(round(a),round(b)) for a,b in hdr})
    segs=sorted({(round(a),round(b)) for x,a,b in V if x>520}) 
    segs=[s for s in segs if not any(abs(s[0]-h[0])<4 for h in hdr)]
    mids=[x for x,a,b in V if 200<x<420]; mid=sum(mids)/len(mids) if mids else 310
    # footnotes below the rule
    fl=[w for w in small if rule and w[1]>rule-2]; mk=[w for w in small if not(rule and w[1]>rule-2)]
    evs=[(s[0],'row',s) for s in segs]+[(h[0],'hdr',h) for h in hdr]
    inside=lambda y:any(a-3<=y<b-1 for a,b in segs+hdr)
    out=[w for w in big if not inside(w[1]+6) and not(rule and w[1]>rule-2)]
    evs+=[(y,'txt',s) for y,xr,s in lines(out)]
    first=True; seen_h=False
    for y,k,x in sorted(evs,key=lambda e:e[0]):
        if k=='txt':
            if x.startswith('المادة'): art=x; seen_h=True
            else: log.append(('text outside',n,round(y),x[:90]))
        elif k=='hdr': seen_h=True
        else:
            a,b=x; W=[w for w in big if a-3<=w[1]+6<b-1]
            B=[w for w in W if (w[0]+w[2])/2>mid]; A=[w for w in W if (w[0]+w[2])/2<=mid]
            M=[(int(w[3]),'B' if (w[0]+w[2])/2>mid else 'A',round(w[1])) for w in mk if a-3<=w[1]<b+2 and re.fullmatch(r'\d{1,3}',w[3])]
            rows.append({'page':n,'y':[a,b],'art':art,'top':first and not seen_h,'before':[l[2] for l in lines(B)],'after':[l[2] for l in lines(A)],'marks':M}); first=False
    for w in mk:
        if not any(a-3<=w[1]<b+2 for a,b in segs): log.append(('stray small',n,round(w[1]),w[3],[round(q) for q in w[:3]]))
json.dump({'rows':rows,'foot':foot},open(O+'rows.json','w'),ensure_ascii=False,indent=0)
print(len(rows),'rows')
for l in log: print(l)
print('top rows',sum(r['top'] for r in rows))
for r in rows:
    if r['top']: print(r['page'],'|',' '.join(r['before'])[:60],'|',' '.join(r['after'])[:60],r['marks'])
