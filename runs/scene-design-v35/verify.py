"""Geometric relation tests and projected readback. Use the same camera as the poster."""
from prepare import *
from poster import paint
from PIL import Image
import kit as g
import numpy as np,importlib,math
from mathutils import Vector
def audit(k,mode,p):
    f=D/k
    d=read(f/(mode+'.json'))['input']
    values=d['values']
    assert values==(p['edit'] if mode=='edit' else read(f/'input.json')['values'])
    assert not paint(k,mode)
    if mode=='base':g.bpy.ops.wm.open_mainfile(filepath=str(f/'scene.blend'))
    else:
        m=g.start(k,'base',960,5)
        m.update(d)
        importlib.import_module(k+'_scene').draw(m)
    g.bpy.context.view_layer.update()
    scene=g.bpy.context.scene
    objs=scene.objects
    assert not any(x.source=='FILE' and x.filepath for x in g.bpy.data.images)
    a=np.array(Image.open(f/(mode+'-id.png')))
    scale=len(a)/10
    text=[s[2] for s in read(f/(mode+'.json'))['text']]
    out={'objects':len(objs),'data':values,'projection':[]}
    marks=[o for o in objs if 'index' in o]
    for i,v in enumerate(values):
        b=[o for o in marks if o['index']==i]
        assert all(o['data_value']==v for o in b)
        assert d['labels'][i] in text
        if k=='eclipse':
            assert f'{v:g}%' in text
            count=np.count_nonzero(a==i+11)
            m=100*count/(count+np.count_nonzero(a==i+1))
            assert abs(m-v)<.11
        elif k=='bridges':
            assert f'{v} 米' in text
            assert len(b)==2 and abs(abs(b[0].location.x-b[1].location.x)*250-v)<.001
            xs=np.where(a==i+1)[1]
            mid=a.shape[1]/2
            def center(x):return (int(x.min())+int(x.max()))/2
            m=(center(xs[xs>mid])-center(xs[xs<mid]))/scale*250
            assert abs(m-v)<3
        else:
            assert f'{v:.3f}' in text
            occupied=0
            for j in range(50):
                x=1.774+3.226*i+(j%10-4.5)*.288
                y=5.59-.16-(j//10)*.32
                y0,x0=round(y*scale),round(x*scale)
                if (a[y0-4:y0+4,x0-4:x0+4]==i+1).mean()>.75:occupied+=1
            m=occupied
            assert m==int(v+.5)==len(b)
            for o in b:
                other=objs[o['support']]
                assert abs((o.location.z-o.dimensions.z/2)-(other.location.z+other.dimensions.z/2))<1e-5
                assert abs(o.location.x-other.location.x)+o.dimensions.x/2<other.dimensions.x/2+.00001
        out['projection'].append(round(m,4))
    if k=='bridges':
        hangers=[o for o in objs if 'cable' in o]
        for o in hangers:
            c=objs[o['cable']]
            top=c.data.splines[0].points[o['point']].co.xyz
            p=o.matrix_world@Vector((0,0,o.dimensions.z/2))
            q=o.matrix_world@Vector((0,0,-o.dimensions.z/2))
            assert min((p-top).length,(q-top).length)<1e-5
            assert abs(min(p.z,q.z)-(10-o['road']))<1e-5
        out['hangers_checked']=len(hangers)
    if k=='eclipse':
        def visible(d):
            return (2*math.acos(d/2)-.5*d*math.sqrt(max(0,4-d*d)))/math.pi*100
        out['linear_offset_baseline']=[round(visible(2*(1-v/100)),3) for v in values]
    return out
if __name__=='__main__':
    report={}
    for k,p in read(D/'tasks.json').items():
        report[k]={mode:audit(k,mode,p) for mode in ['base','edit']}
        print(k,report[k])
    save(D/'checks.json',report)
