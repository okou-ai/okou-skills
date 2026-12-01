"""Final state must equal the original layout (motion only changes WHEN things appear).
usage: python pptx_check.py ORIG_PAGES_DIR OUT_PAGES_DIR report.json
Pages come from `okou presentation screenshot`; highlight overlays listed in report.json are the only allowed change."""
import sys, json, glob, os
import numpy as np
from PIL import Image
orig,out,rep=sys.argv[1:4]; report=json.load(open(rep)); W,H=1600,900
allowed={}
for o in report.get('overlays',[]): allowed.setdefault(o['slide'],[]).append(o['box'])
fail=0
for p in sorted(glob.glob(f'{orig}/page-*.png')):
    n=int(os.path.basename(p)[5:8]); q=f'{out}/page-{n:03d}.png'
    a=np.asarray(Image.open(p).convert('L').resize((W,H)),dtype=np.int16); b=np.asarray(Image.open(q).convert('L').resize((W,H)),dtype=np.int16)
    d=np.abs(a-b)>24
    for x,y,w,h in allowed.get(n,[]): d[max(0,int(y)-6):int(y+h)+6,max(0,int(x)-6):int(x+w)+6]=False
    cnt=int(d.sum())
    if cnt>50:
        ys,xs=np.where(d); fail+=1
        print(f'slide {n}: DIFFERENT, {cnt} px in x{xs.min()}-{xs.max()} y{ys.min()}-{ys.max()}')
    else: print(f'slide {n}: same' + (' (outside highlights)' if n in allowed else ''))
sys.exit(1 if fail else 0)
