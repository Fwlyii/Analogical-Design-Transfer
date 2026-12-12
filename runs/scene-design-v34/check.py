"""Check the actual object-index renders and saved Blender geometry, not human perception."""
from prepare import *
from poster import paint
import numpy as np
from PIL import Image
import bpy
from math import *
from mathutils import Vector
def angular(a,b):return abs((a-b+180)%360-180)
def check(k,mode):
    part=D/k
    expected=read(part/'input.json')['values']
    if mode=='edit':
        if k=='clocks':expected=[(n+157)%1440 for n in expected]
        elif k=='tennis':expected=[0,13,24]
        elif k=='rain':expected=expected[2:]+expected[:2]
        else:expected=list(reversed(expected))
    actual=read(part/(mode+'.json'))
    assert expected==actual['input']['values']
    texts=[s[2] for s in actual['text']]
    for label,v in zip(actual['input']['labels'],expected):
        val=f'{v//60:02d}:{v%60:02d}' if k=='clocks' else f'{v:.1f}' if k=='rain' else f'{v:g}'
        assert label in texts and val in texts,(label,val)
    assert not paint(k,mode)
    mask=np.array(Image.open(part/(mode+'-id.png')))
    unit=mask.shape[0]/10
    readout=[];errors=[]
    for i,v in enumerate(expected):
        ys,xs=np.where(mask==i+1)
        y=(ys+.5)/unit;x=(xs+.5)/unit
        if k=='moons':m=(np.ptp(xs)+1)/unit*2400
        if k=='deep':m=((y.min()+y.max())/2-2.15)*1940
        if k=='flute':m=(y.max()+.5/unit-2.078)/.209
        if k=='rain':
            a=i*pi/6
            m=(np.max((x-5)*sin(a)-(y-5.49)*cos(a))-.354)/.01182
        if k=='tennis':
            m=0
            for j in range(24):
                cx=1.936+i*3.064+(j%4-1.5)*.541
                cy=3.202+j//4*.597
                n=np.count_nonzero((x-cx)**2+(y-cy)**2<.15**2)
                m+=int(n>.038*unit**2)
            assert m==v
        if k=='clocks':
            cx=3.037+i%2*3.926;cy=3.51+i//2*3.535
            def pointer(index):
                r,c=np.where(mask==index)
                dx=(c+.5)/unit-cx;dy=cy-(r+.5)/unit
                return degrees(atan2(dx.mean(),dy.mean()))%360
            h,m=pointer(i+1),pointer(i+11)
            err=max(angular(h,v*.5),angular(m,v*6))
            readout.append([round(h,2),round(m,2)])
            errors.append(round(err,3))
        else:
            errors.append(round(float(abs(m-v)),4))
            readout.append(round(float(m),3))
    return dict(target=expected,mask_readout=readout,error=errors,max_error=max(errors),
        error_unit=dict(moons='km',deep='m',rain='mm',flute='cm',tennis='balls',clocks='degrees')[k],text_boxes_overlap=False)
def reopen(k):
    bpy.ops.wm.open_mainfile(filepath=str(D/k/'scene.blend'))
    objects=bpy.context.scene.objects
    assert not any(i.source=='FILE' and i.filepath for i in bpy.data.images)
    marks=[o for o in objects if 'index' in o]
    vals=read(D/k/'input.json')['values']
    def edges(o,axis):
        q=[(o.matrix_world@Vector(x))[axis] for x in o.bound_box]
        return min(q),max(q)
    def find(n):return sorted([o for o in objects if o.name.split('.')[0]==n],key=lambda o:o.location.x)
    for i,v in enumerate(vals):
        a=[o for o in marks if o['index']==i]
        assert all(o['data_value']==v for o in a)
        if k=='tennis':
            assert len(a)==v
            court=find('Clay')[i]
            assert all(abs(edges(o,1)[1]-edges(court,1)[0])<.001 for o in a)
            assert all((o.location-p.location).length>=.456 for o in a for p in a if o!=p)
        elif k=='clocks':
            assert len(a)==2
            for hand in a:
                angle=v*.5 if hand['type_role']=='hour' else v*6
                assert angular(degrees(hand.rotation_euler.y),angle)<.001
            assert all(abs(hand.location.x-(3.037+i%2*3.926-5)-sin(hand.rotation_euler.y)*hand.dimensions.z/2)<.0001 for hand in a)
        else:
            assert len(a)==1
            o=a[0]
            if k=='deep':
                assert abs((10-o.location.z-2.15)*1940-v)<.01
                line=find('Line')[i]
                assert abs(line.location.x-o.location.x)<.0001
                assert abs(edges(line,2)[0]-o.location.z)<.0001
                assert abs(edges(line,2)[1]-7.85)<.0001
            if k=='moons':
                assert abs(o.dimensions.x*2400-v)<.01
                assert abs(edges(o,2)[1]-edges(find('Suspension')[i],2)[0])<.0001
            if k=='flute':
                assert abs(o.dimensions.z/.209-v)<.0001
                assert abs(edges(o,2)[1]-7.922)<.0001
            if k=='rain':
                a=i*pi/6
                r=max((pt.co.x)*sin(a)+(pt.co.z-4.51)*cos(a) for pt in o.data.vertices)
                assert abs((r-.354)/.01182-v)<.001
    return dict(objects=len(objects),bound_objects=len(marks),external_texture_count=0,local_constraints=True)
if __name__=='__main__':
    report={}
    for k in read(D/'tasks.json'):
        tests={m:check(k,m) for m in ('base','edit')}
        tests['geometry']=reopen(k)
        report[k]=tests
        print(k,tests['base']['max_error'],tests['edit']['max_error'],tests['geometry'])
    save(D/'checks.json',report)
