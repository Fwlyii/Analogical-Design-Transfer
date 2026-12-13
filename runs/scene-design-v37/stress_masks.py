"""Use the same overlap measurement as check.py, cache alpha channels across edits."""
from check import *
import functools, cv2
assets={}
for t in read(D/'manifest.json').values():
    if t['family']=='radial':
        for name in t['asset']:
            with Image.open(D/'assets'/(name+'0.png')) as img:
                assets[name]=np.array(img.convert('RGBA'))[:,:,3].copy()
def measure(scene):
    canvas=np.zeros((1000,1000),np.uint8)
    for m in scene['marks']:
        a=assets[m['s']]
        c,s=cos(m['a']),sin(m['a'])
        mat=np.array([[c,-s],[s,c]])@np.diag([1.16*m['w']/a.shape[1],1.16*m['h']/a.shape[0]])
        center=np.array([m['x'],m['y']])
        pad=int(.59*hypot(m['w'],m['h']))+3
        x,y=center.astype(int)-pad
        x=max(0,x);y=max(0,y)
        roi=canvas[y:y+2*pad,x:x+2*pad]
        shift=center-mat@np.array(a.shape)/2-[x,y]
        roi+=(cv2.warpAffine(a,np.column_stack([mat,shift]),roi.shape[::-1])>127)
    return int(np.count_nonzero(canvas>1))
if __name__=='__main__':
    cv2.setNumThreads(1)
    stats={}
    for k,t in read(D/'manifest.json').items():
        if t['family']!='radial':continue
        cases=read(OUT/('trace-'+k+'.json'))
        stats[k]=[dict(index=c['index'],alt=c['alt'],values=c['values'],before=measure(c['old']),after=measure(c['scene'])) for c in cases]
        for tag in ['before','after']:
            nums=[c[tag] for c in stats[k]]
            print(k,tag,sum(n>0 for n in nums),max(nums),nums[:8])
    save(D/'stress-masks.json',stats)
