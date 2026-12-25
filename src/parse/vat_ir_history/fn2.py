import json,re,collections
A=json.load(open('/tmp/claude-1002/s/581415614052/scratchpad/vatir/small.json'))
RES=re.compile(r'\)\s*([\d]+(?:\s*-\s*[\d]+){2})\s*\(')
foot={}; marks=[]; other=[]
for n,sm in A.items():
    n=int(n); rows={}
    for y,x0,x1,h,t in sm: rows.setdefault(round(y),[]).append((x1,x0,h,t))
    ys=sorted(rows); cur=None
    # merge near rows
    lines=[]
    for y in ys:
        if lines and y-lines[-1][0]<4: lines[-1][1].extend(rows[y])
        else: lines.append([y,list(rows[y])])
    started=False
    for y,r in lines:
        r.sort(reverse=True); s=' '.join(q[3] for q in r)
        m=re.match(r'(\d{1,3}) (?=\S)',s)
        if len(s)>25 and m and r[0][0]>530 and abs(int(m[1])-max(foot,default=0))<=3: cur=int(m[1]); foot[cur]=[n,s[m.end():]]; started=True
        elif started and cur: foot[cur][1]+=' '+s
        else:
            for x1,x0,h,t in r:
                (marks if re.fullmatch(r'\d{1,3}',t) else other).append((n,y,x0,x1,t))
print('footnotes',len(foot),'range',min(foot),max(foot),'missing',[k for k in range(1,max(foot)+1) if k not in foot])
M=collections.Counter(int(m[4]) for m in marks); print('markers',len(marks),'without footnote',[k for k in M if k not in foot][:40]); print('footnotes without marker',[k for k in foot if k not in M])
print('other small',len(other),other[:12])
c=collections.Counter()
for k,(n,s) in foot.items():
    r=[re.sub(r'\s','',x) for x in RES.findall(s)]; c[len(r)]+=1
    if not r: print('NO RES',k,n,s[:200])
print(c); print(collections.Counter(re.sub(r'\s','',x) for n,s in foot.values() for x in RES.findall(s)))
json.dump({'foot':foot,'marks':marks},open('/tmp/claude-1002/s/581415614052/scratchpad/vatir/foot.json','w'),ensure_ascii=False)
print('body fn',sum(1 for n,_ in foot.values() if n<84),'annex fn',sum(1 for n,_ in foot.values() if n>=84),'annex marks',sum(1 for m in marks if m[0]>=84))
