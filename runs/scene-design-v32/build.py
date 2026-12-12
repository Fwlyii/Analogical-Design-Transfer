"""Model-authored reconstruction of three scene plans. Coordinates in poster-width units / 10."""
from stage import *
from random import Random
import baseline, detail, json
from copy import deepcopy

def ring(name,x,z,r,t,m):
    bpy.ops.mesh.primitive_torus_add(major_segments=64,minor_segments=10,major_radius=r,minor_radius=t,location=(x,0,z))
    return finish(bpy.context.object,name,m)

def jar(p,x,h,colors,edited,refined):
    glass=mat('C7E8EB',.18,.16,alpha=.22)
    edge=mat('C5DBDC',.66,.19)
    fluid=mat(colors[0],.24,.22,alpha=.91,name='Liquid')
    # Thin transparent wall, open at both ends with a separate solid bottom.
    height=4.1 if refined else 4.46
    if refined:
        glass=mat('E6FBFF',.1,.13,alpha=.095)
        fluid=mat(colors[0],.14,.25,glow=.14,alpha=1,name='Water body')
    wall=cyl(p+'Glass',(x,0,height/2),.705,height,glass,n=96)
    import bmesh
    bm=bmesh.new()
    bm.from_mesh(wall.data)
    bmesh.ops.delete(bm,geom=[f for f in bm.faces if len(f.verts)>4],context='FACES_ONLY')
    bm.to_mesh(wall.data)
    bm.free()
    cyl(p+'Foot',(x,0,.04),.703,.08,edge,.015)
    ring(p+'Mouth',x,height,.704,.045 if edited else .018,edge)
    if h:
        liquid=cyl(p+'Liquid',(x,0,.08+h/2),.679,h,fluid,n=96)
        liquid.data.materials.append(mat(colors[1],.17,.2))
        liquid.data.polygons[1].material_index=1
    for dx in [-.67,.67]:
        rod(p+'Glint',(x+dx,-.217,.075),(x+dx,-.217,height-.02),.009,mat('FFFFFF',glow=.55))
    if refined: detail.glass(p,x,h)
    return .08

def lamp(p,x,h,colors,edited,refined):
    metal=mat(colors[0],.73,.26)
    black=mat('252638',.65,.3)
    if h:
        cyl(p+'Shaft',(x,0,h/2),.061,h,metal,r2=.047)
        b=min(.36,h*.72)
        cyl(p+'Plinth',(x,0,b*.12),.214,b*.24,black,.01)
        cyl(p+'PlinthRing',(x,0,b*.27),.176,b*.08,metal)
        cyl(p+'Flute',(x,0,b*.655),.134,b*.69,black,r2=.077)
    cyl(p+'Socket',(x,0,h+.035),.119,.07,metal,.009)
    cyl(p+'Globe',(x,0,h+.239),.117,.338,mat(colors[1],glow=3.3),r2=.19,n=8)
    for j in range(6):
        a=(j+.5)*pi/3
        rod(p+'Frame',(x+.12*sin(a),.12*cos(a),h+.061),(x+.197*sin(a),.197*cos(a),h+.413),.013,metal)
    cyl(p+'Brim',(x,0,h+.425),.24,.034,metal,.008)
    cyl(p+'Cap',(x,0,h+.501),.222,.118,black,r2=.032)
    ball(p+'Finial',(x,0,h+.59),(.085,)*3 if edited else (.044,)*3,metal)
    light((x,-.27,h+.24),8,.18,'FFB74C',point=True)
    if refined:detail.brass(p,x,h)
    return 0.

def mill(p,x,h,colors,edited,refined,w):
    cream=mat(colors[0],rough=.88)
    if h:
        block=box(p+'Cliff',(x,0,h/2),(w,1.12,h),cream,.008)
        thickness=min(.072,h*.26)
        grass=mat(colors[1],rough=.7,glow=.32) if refined else colors[1]
        patch=box(p+'Meadow',(x,0,h-thickness/2),(w,1.145,thickness),grass,min(.008,thickness*.2))
        if refined:
            # Split the solid rather than stacking coincident faces.
            block.scale.z=(h-thickness)/h
            block.location.z=(h-thickness)/2
    white=mat('FFF9E9',rough=.36,glow=.12)
    cyl(p+'Tower',(x,0,h+.389),.049,.778,white,r2=.023)
    ball(p+'Hub',(x,-.07,h+.778),(.062,.115,.062),white)
    for j in range(3):
        a=2*pi*j/3+(.76 if edited else .27)
        def point(s):return (x+sin(a)*s,-.152,h+.778+cos(a)*s)
        rod(p+'Blade',point(.029),point(.16),.014,white,.044)
        rod(p+'Blade',point(.16),point(.49),.044,white,.002)
    if refined:detail.strata(p,x,h,w)
    return 0.

def read(f):return json.loads((ROOT/f).read_text(encoding='utf8'))
def change(data,variant):
    values=data['values']
    if variant=='rotate': data['values']=values[-1:]+values[:-1]
    if variant=='half': values[values.index(max(values))]/=2
    if variant=='tiny': values[values.index(min(values))]=data['maximum']*.001
    if variant=='zero': data['values']=[0]*len(values)
    return data

def run(topic,arm,variant,res,samples,dest):
    data=change(read('data.json')[topic],variant)
    cfg=read('scene.json')[topic]
    if arm=='E': cfg.update(cfg.get('revised',{}))
    colors=cfg['palette']
    if variant=='material':colors[0]={'electricity':'60CEEC','wind':'7EDAC8','water':'5655C1'}[topic]
    reset(res,samples)
    result={'topic':topic,'arm':arm,'variant':variant,'data':data,'res':res,'samples':samples,'items':[]}
    result['scale_height']=cfg['depth']
    if arm=='B':
        baseline.build(topic,data)
    else:
        refined=arm=='E'
        a,z=cfg['camera']
        camera(a,z,yaw=9 if variant=='camera' else 0)
        if topic=='electricity':
            world('BBD8FF',.32)
            light((-4,-4,5),630,4,'FBD89A')
            light((5,2,6),850,3,'FFB044')
        else:
            world('FFF9ED',.49)
            light((-5,-4,8),750,5,'FFF3DD')
            light((5,2,5),690,3,'C8F1FF')
        n=len(data['values'])
        w=cfg['span']/(n-1)
        for i,v in enumerate(data['values']):
            x=w*(i-(n-1)/2)
            h=cfg['depth']*v/data['maximum']
            p='Mark%02d.'%i
            args=(p,x,h,colors,variant=='object' and i==1,refined)
            if topic=='water': bottom=jar(*args)
            elif topic=='wind': bottom=mill(*args,w)
            else:bottom=lamp(*args)
            bpy.context.view_layer.update()
            carrier=bpy.data.objects.get(p+cfg['carrier'])
            if carrier:
                carrier.pass_index=i+1
                carrier['data_value']=float(v)
                carrier['data_label']=data['labels'][i]
                if topic=='wind': bpy.data.objects[p+'Meadow'].pass_index=i+1
                if topic=='electricity':
                    for suffix in ('Plinth','PlinthRing','Flute'): bpy.data.objects[p+suffix].pass_index=i+1
            def bounds(obj):
                if obj is None:return [bottom,bottom]
                zs=[(obj.matrix_world@Vector(c)).z for c in obj.bound_box]
                return [min(zs),max(zs)]
            lo,hi=bounds(carrier)
            if topic=='wind' and carrier:
                hi=bounds(bpy.data.objects[p+'Meadow'])[1]
            other=bpy.data.objects[p+{'water':'Foot','wind':'Tower','electricity':'Socket'}[topic]]
            obs=bounds(other)
            error=abs(obs[1]-lo) if topic=='water' else abs(obs[0]-hi)
            result['items'].append(dict(label=data['labels'][i],value=v,observed=[lo,hi],delta=error,
                start=project((x,0,lo)),end=project((x,0,hi)),zero=not bool(v),parts=sum(o.name.startswith(p) for o in bpy.data.objects)))
    folder=dest/topic
    folder.mkdir(parents=True,exist_ok=True)
    filename=arm if variant=='original' else variant
    blend=folder/'scene.blend' if arm=='E' and variant=='original' else None
    render(folder/(filename+'-geometry.png'),blend)
    (folder/(filename+'.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    if arm in 'DE':
        render_ids(folder/(filename+'-id.png'))

if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument('--topics',nargs='+',default=['water','electricity','wind'])
    ap.add_argument('--arms',default='BD')
    ap.add_argument('--variants',nargs='+',default=['original'])
    ap.add_argument('--dest',type=Path,default=ROOT)
    ap.add_argument('--size',type=int,default=1200)
    ap.add_argument('--samples',type=int,default=8)
    opts=ap.parse_args()
    for arm in opts.arms:
        for topic in opts.topics:
            for variant in opts.variants:
                run(topic,arm,variant,opts.size,opts.samples,opts.dest.resolve())
