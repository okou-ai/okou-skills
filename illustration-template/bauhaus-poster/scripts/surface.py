"""Review the actual text backgrounds after the final contain/cover transform."""
from PIL import Image
import statistics
from functools import lru_cache
from math import ceil
@lru_cache(maxsize=256)
def lin(n):
    s=n/255
    return s/12.92 if s<=.04045 else ((s+.055)/1.055)**2.4
def tone(rgb):
    return .2126*lin(rgb[0])+.7152*lin(rgb[1])+.0722*lin(rgb[2])
def inspect_rows(path,image_box,clip,rows,paper):
    x0,y0,w,h=image_box
    lx,ly,cw,ch=clip
    bg=bytes.fromhex(paper[1:])
    results=[]
    with Image.open(path) as art:
        if art.mode not in ('RGB','RGBA'):return results
        px=art.load()
        for r in rows:
            if r['key'] not in ('headline','subheadline'):continue
            fg=tone(bytes.fromhex(r['color'][1:]))
            x,y,right,bottom=r['bounds']
            nx=min(360,max(2,ceil((right-x)/1.5)))
            ny=min(100,max(2,ceil((bottom-y)/1.5)))
            values=[];weak=0
            for j in range(ny):
                b=y+(j+.5)*(bottom-y)/ny
                v=int((b-y0)*art.height/h)
                for i in range(nx):
                    a=x+(i+.5)*(right-x)/nx
                    u=int((a-x0)*art.width/w)
                    rgb=bg
                    if lx<=a<lx+cw and ly<=b<ly+ch and x0<=a<x0+w and y0<=b<y0+h and u<art.width and v<art.height:
                        rgb=px[u,v]
                        if len(rgb)==4:
                            rgb=[(k*rgb[3]+l*(255-rgb[3]))//255 for k,l in zip(rgb,bg)]
                    s=tone(rgb)
                    values.append(s)
                    weak+=(max(fg,s)+.05)/(min(fg,s)+.05)<1.85
            values.sort()
            n=len(values)
            spread=values[int(.96*n)]-values[int(.04*n)]
            results.append(dict(key=r['key'],text=r['text'],low_pct=round(100*weak/n,1),spread=round(spread,3)))
    return results


def needs_review(row):
    return row['low_pct']>=2 or (row['key']=='subheadline' and row['spread']>=.45)
