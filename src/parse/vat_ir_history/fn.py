import re,html,subprocess,sys,json
sys.path.insert(0,'/home/rumen/projects/nizamlex/src/parse')
import vat_ir_tenth_edition as v
out=subprocess.run(["pdftotext","-bbox","-f","7","-l","160",str(v.PDF),"-"],capture_output=True,text=True).stdout
pages=out.split('<page ')[1:]
allf={}; mk={}
for n,p in enumerate(pages,7):
    small=[]
    for x0,y0,x1,y1,raw in v.WORD.findall(p):
        x0,y0,x1,y1=map(float,(x0,y0,x1,y1))
        if y1-y0<v.BODY_MIN_HEIGHT and y0<v.FOOTER_TOP: small.append((round(y0,1),round(x0,1),round(x1,1),round(y1-y0,1),v.logical(html.unescape(raw)).strip()))
    allf[n]=small
json.dump(allf,open('/tmp/claude-1002/s/581415614052/scratchpad/vatir/small.json','w'),ensure_ascii=False)
for n in (10,84,95,120):
    print('== page',n)
    rows={}
    for y,x0,x1,h,t in sorted(allf[n]): rows.setdefault(round(y/4),[]).append((x1,x0,h,t,y))
    for k in sorted(rows): r=sorted(rows[k],reverse=True); print(r[0][4],r[0][2],int(r[0][0]),' '.join(q[3] for q in r)[:190])
