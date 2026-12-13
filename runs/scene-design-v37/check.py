"""Measure Blender's visible object-ID passes. Units for continuous channels are percentage points of full scale."""
from prepare import *
from PIL import Image
import numpy as np
from math import *
def check(k,t,tag):
    first=tag=='first'
    x=read(D/k/('proof.json' if first else 'placements.json'))['D' if first else tag]
    mask=np.asarray(Image.open(D/k/(tag+'-id.png')))
    assert mask.shape==(1000,1000)
    target=t['demo'] if tag in ('edit','both') else t['values']
    assert target==[e['v'] for e in x['scene']['captions']]
    readout=[];outer=[];err=[];family=t['family']
    for i,v in enumerate(target):
        yy,xx=np.where(mask==i+1)
        if family=='count':
            cx=500+(i-(len(target)-1)/2)*(274 if len(target)==3 else 213)
            win=mask[:,round(cx)-48:round(cx)+48]
            ids,counts=np.unique(win,return_counts=True)
            m=int(((ids>0)&(counts>180)).sum())
        elif not len(xx):m=0
        elif family=='diameter':m=(int(np.ptp(xx))+1)*t['max']/(258 if len(target)==3 else 203)
        elif family=='radial':
            a=2*pi*i/len(target)
            span=((xx+.5-500)*sin(a)-(yy+.5-544)*cos(a)).max()-47
            m=span*t['max']/257
        else:
            glass=np.where(mask==i+101)[0]
            base=229 if t['dir']>0 else 753
            assert len(glass)>0
            value=lambda y:((y.max()+y.min()+1)/2-base)*t['dir']*t['max']/454
            m=value(glass)
            # Counterfactual: translating this same rigid object to align the midpoint of
            # its projected silhouette would shift the actual mark by this distance.
            all_y=np.where((mask==i+101)|(mask==i+1))[0]
            outer.append(round(float(abs(value(all_y)-m)*100/t['max']),4))
        readout.append(round(float(m),5))
        err.append(round(float(abs(m-v)*(1 if family=='count' else 100/t['max'])),4))
    return dict(target=target,observed=readout,errors=err,worst=max(err),bbox_shift_pp=outer,passed=max(err)<=(0 if family=='count' else 1))
def overlap(k,trace):
    import cv2
    from PIL import Image
    # Independent visible-area test at 1000 px. Sum projected alpha silhouettes before occlusion.
    cover=np.zeros((1000,1000),np.uint8)
    for m in trace['marks']:
        a=np.array(Image.open(D/'assets'/(m['s']+'0.png')).convert('RGBA'))[:,:,3]
        c=cos(m['a']);s=sin(m['a'])
        mat=np.array([[c,-s],[s,c]])@np.diag([1.16*m['w']/a.shape[1],1.16*m['h']/a.shape[0]])
        shift=np.array([m['x'],m['y']])-mat@np.array(a.shape)/2
        cover+=(cv2.warpAffine(a,np.column_stack([mat,shift]),(1000,1000))>127)
    return {'overlap_pixels':int((cover>1).sum()),'occupied':int((cover>0).sum())}
if __name__=='__main__':
    report={}
    for k,t in read(D/'manifest.json').items():
        row={}
        for tag in ['first'] if '--proof' in sys.argv else ['first','D','edit','swap','both']:
            row[tag]=check(k,t,tag)
            if t['family']=='radial':
                trace=read(D/k/('proof.json' if tag=='first' else 'placements.json'))['D' if tag=='first' else tag]['scene']
                row[tag].update(overlap(k,trace))
        print(k,[(a,r['worst'],r.get('overlap_pixels','')) for a,r in row.items()],row['first']['bbox_shift_pp'])
        report[k]=row
    save(D/('proof-checks.json' if '--proof' in sys.argv else 'checks.json'),report)
