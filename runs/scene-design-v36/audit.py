"""Independently measure dimensions in Blender object-index passes, and check layout outputs."""
from prepare import *
import numpy as np
from PIL import Image
from math import *
T=read(D/'settings.json')
report={}
for k,s in T.items():
    data=read(D/k/'input.json')
    cases=read(D/k/'geometry.json')
    metrics={}
    n=len(data['values'])
    for tag,entry in cases.items():
        assert not entry['issues']
        plan=entry['layout']
        assert len(plan)==n
        expected={'zero':[0]*n,'max':[s['max']]*n,'edit':s['demo'],'both':s['demo']}.get(tag,data['values'])
        assert [a['v'] for a in plan]==expected
        for m in plan:
            f=m['v']/s['max']
            dist=m['h']
            if s['encoding']=='position':
                dist=abs(m['y']-s['offset']*m['h']-s['baseline'])
            assert abs(dist/s['scale']-f)<1e-7
            assert m['name']==data['labels'][m['i']]
        if tag in ('base','swap'):
            mask=np.asarray(Image.open(D/k/(tag+'-id.png')))
            errors=[];silhouette=[]
            for j,m in enumerate(plan):
                y,x=np.where(mask==1+j)
                assert len(x)
                if k=='moons':span=np.ptp(x)+1
                elif k=='deep':
                    # detect the common circular porthole centre via body geometry within both variants
                    mid=(y.min()+y.max()+1)/2-s['baseline']
                    silhouette.append(round(float(100*abs(mid/s['scale']-expected[j]/s['max'])),4))
                    glass=np.where(mask==101+j)[0]
                    span=(glass.min()+glass.max()+1)/2-s['baseline']
                elif k=='sky':span=s['baseline']-(y.max()+1)
                else:
                    a=j*pi/6
                    span=np.max((x+.5-500)*sin(a)-(y+.5-s['center'])*cos(a)) - s['root']
                err=100*abs(span/s['scale']-expected[j]/s['max'])
                errors.append(round(float(err),4))
            metrics[tag]={'error_pp_of_scale':errors,'max':max(errors)}
            if silhouette:metrics[tag]['outer_bbox_diagnostic']=silhouette
        if tag in ('swap','both'):
            ref=cases['base' if tag=='swap' else 'edit']['layout']
            for a,b in zip(ref,plan):
                assert a['asset']!=b['asset']
                assert all(a[f]==b[f] for f in ['x','y','h','w','v','a','tx','ty'])
    report[k]=metrics
    print(k,metrics)
save(D/'measure.json',report)
