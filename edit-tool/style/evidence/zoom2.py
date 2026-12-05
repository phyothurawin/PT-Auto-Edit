import numpy as np
from scipy.ndimage import map_coordinates
W,H,FPS=180,320,10
cy,cx=H/2,W/2
Y,X=np.mgrid[60:260,30:150].astype(np.float32)
scales=np.round(np.arange(0.96,1.0401,0.001),4)
grids=[(np.stack([(Y-cy)/s+cy,(X-cx)/s+cx])) for s in scales]
for n in range(1,7):
    v=np.fromfile(f"g{n}.gray",np.uint8).reshape(-1,H,W).astype(np.float32)
    S=[];E=[]
    for t in range(len(v)-1):
        b=v[t+1][60:260,30:150]
        errs=[np.abs(map_coordinates(v[t],g,order=1)-b).mean() for g in grids]
        k=int(np.argmin(errs)); S.append(scales[k]); E.append(errs[k])
    S=np.array(S);E=np.array(E); ok=E<6; rate=(S-1)*FPS*100
    out=[];t=0
    while t<len(S):
        if ok[t] and abs(rate[t])>=1:
            sg=np.sign(rate[t]);u=t
            while u<len(S) and ok[u] and np.sign(rate[u])==sg and abs(rate[u])>=0.5: u+=1
            if u-t>=3: out.append(f"{t/FPS:5.1f}-{u/FPS:5.1f}s {'IN ' if sg>0 else 'OUT'} {100*(np.prod(S[t:u])-1):+5.1f}% peak {np.abs(rate[t:u]).max():4.0f}%/s")
            t=u
        else: t+=1
    still=(ok&(np.abs(rate)<1)).sum()/max(ok.sum(),1)
    print(f"E{n}: still {still*100:.0f}% of matched steps; runs:\n   "+"\n   ".join(out))
