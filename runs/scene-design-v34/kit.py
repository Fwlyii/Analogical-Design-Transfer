"""Orthographic diorama kit. Coordinates across, down, and into the page. Width 10."""
from prepare import D,R,save,read
import sys,random
sys.path.insert(0,str(R/'runs/scene-design-v32'))
import stage as s
from stage import bpy,mat
from math import pi,sin,cos,sqrt,radians,atan2,hypot
from mathutils import Vector
def pt(x,y,z):return (x-5,z,10-y)
def pos(x,y,r,a):return x+r*sin(a),y-r*cos(a)
def box(n,x,y,z,w,h,t,m,b=0,a=0):
    o=s.box(n,pt(x,y,z),(w,t,h),m,b)
    o.rotation_euler.y=a
    return o
def disk(n,x,y,z,r,t,m,b=0,N=96):
    o=s.cyl(n,pt(x,y,z),r,t,m,b,n=N)
    o.rotation_euler.x=pi/2
    return o
def stick(n,p,q,r,m):return s.rod(n,pt(*p),pt(*q),r,m)
def curve(n,pts,r,m,loop=False):
    data=bpy.data.curves.new(n,'CURVE')
    data.dimensions='3D'
    data.bevel_resolution=2
    data.bevel_depth=r
    data.use_fill_caps=True
    path=data.splines.new('POLY')
    path.points.add(len(pts)-1)
    path.points.foreach_set("co",[v for p in pts for v in (*pt(*p),1.)])
    path.use_cyclic_u=loop
    o=bpy.data.objects.new(n,data)
    s.scene.collection.objects.link(o)
    o.data.materials.append(mat(m))
    return o
def ring(n,x,y,z,r,t,m,ry=None,start=0,end=2*pi,N=128):
    return curve(n,[(x+r*cos(a),y+(ry or r)*sin(a),z) for a in [start+(end-start)*i/N for i in range(N+1)]],t,m)
def sphere(n,x,y,z,r,m,ry=None,rz=None,N=48):
    k=(n.split('.')[0],N,mat(m).name)
    if k in balls:
        o=bpy.data.objects.new(n,balls[k]);s.scene.collection.objects.link(o)
        o.location=pt(x,y,z)
    else:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=N,ring_count=N//2,location=pt(x,y,z))
        o=bpy.context.object
        for p in o.data.polygons:p.use_smooth=True
        s.finish(o,n,m)
        balls[k]=o.data
    o.scale=(r,rz or r,ry or r)
    return o
def panel(n,points,z,t,m,b=.01):
    v=[pt(x,y,z+d) for d in (0,t) for x,y in points]
    c=len(points)
    f=[tuple(reversed(range(c))),tuple(range(c,2*c))]+[(i,(i+1)%c,(i+1)%c+c,i+c) for i in range(c)]
    return s.mesh(n,v,f,m,b)
def texture(n,cols,scale=4,rough=.5,metal=0,strength=.15,detail=5,stretch=(1,1,1),em=0):
    m=mat(cols[0],metal,rough,name=n)
    tr=m.node_tree
    add=tr.nodes.new;link=tr.links.new
    p=tr.nodes['Principled BSDF']
    uv=add('ShaderNodeTexCoord')
    mul=add('ShaderNodeVectorMath');mul.operation='MULTIPLY'
    mul.inputs[1].default_value=stretch
    link(uv.outputs['Generated'],mul.inputs[0])
    noise=add('ShaderNodeTexNoise')
    link(mul.outputs[0],noise.inputs[0])
    noise.inputs['Scale'].default_value=scale
    noise.inputs['Detail'].default_value=detail
    noise.inputs['Roughness'].default_value=.67
    ramp=add('ShaderNodeValToRGB')
    cr=ramp.color_ramp
    cr.elements.remove(cr.elements[-1])
    for i,c in enumerate(cols):
        t=.29+.42*i/(len(cols)-1)
        e=cr.elements.new(t) if i else cr.elements[0]
        e.position=t;e.color=s.rgb(c)
    link(noise.outputs['Fac'],ramp.inputs['Fac'])
    link(ramp.outputs['Color'],p.inputs['Base Color'])
    if em:
        link(ramp.outputs['Color'],p.inputs['Emission Color'])
        p.inputs['Emission Strength'].default_value=em
    if strength:
        bump=add('ShaderNodeBump')
        bump.inputs['Strength'].default_value=strength
        bump.inputs['Distance'].default_value=.048
        link(noise.outputs['Fac'],bump.inputs['Height'])
        link(bump.outputs['Normal'],p.inputs['Normal'])
    return m
def gradient(n,stops):
    m=mat(stops[0][1],name=n);tr=m.node_tree;add=tr.nodes.new;link=tr.links.new
    t=add('ShaderNodeTexCoord');sep=add('ShaderNodeSeparateXYZ');r=add('ShaderNodeValToRGB')
    link(t.outputs['Generated'],sep.inputs[0]);link(sep.outputs[2],r.inputs['Fac'])
    cr=r.color_ramp;cr.elements.remove(cr.elements[-1])
    for i,(v,c) in enumerate(stops):
        e=cr.elements.new(1-v) if i else cr.elements[0];e.position=1-v;e.color=s.rgb(c)
    p=tr.nodes['Principled BSDF']
    link(r.outputs[0],p.inputs['Base Color']);link(r.outputs[0],p.inputs['Emission Color'])
    p.inputs['Emission Strength'].default_value=.46
    return m
def label(x,y,text,size,c,bold=False):
    words.append([x,y,str(text),size,c,bold])
def bind(o,i,v,key='carrier'):
    o['index']=i;o['data_value']=v;o['type_role']=key
    o['data_label']=meta['labels'][i];o['design_rule']=task['pattern']
    o.pass_index=i+1
    return o
def start(k,kind,size,samples):
    global task,meta
    task=read(D/'tasks.json')[k]
    meta=read(D/k/'input.json')
    assert read(D/'lineage.json')['cases'][k]['pattern']==task['pattern']
    v=meta['values']
    assert len(meta['labels'])==len(v)==len(task['values'])
    if kind=='edit':
        v=([0,13,24] if k=='tennis' else [(t+157)%1440 for t in v] if k=='clocks' else v[2:]+v[:2] if k=='rain' else v[::-1])
        meta['title']='模拟换数'
        meta['source']='编辑测试 · 数值为模拟数据'
        meta['sub']='同一场景 · 保持量程与类别'
    meta['values']=v
    random.seed(3403)
    words.clear();balls.clear()
    s.reset(size,samples);s.camera(z=5,width=10)
    bpy.context.preferences.filepaths.save_version=0
    s.scene.cycles.max_bounces=3
    s.scene.render.image_settings.color_mode='RGB'
    return meta
balls={};words=[]
def lights(ambient=.64,power=315,fill=76,size=4,shade='FFF7ED'):
    s.world('FFFAF6',ambient)
    s.light((-4,-6,10),power,size,shade,target=(0,0,5))
    if fill:s.light((5,-4,4),fill,5,'CFE5FF',target=(0,0,5))
def finish(k,kind):
    folder=D/k
    bpy.context.view_layer.update()
    scene=s.scene
    assert not any(i.source=='FILE' and i.filepath for i in bpy.data.images)
    if kind=='base':
        scene.render.filepath='//base.png'
        bpy.ops.wm.save_as_mainfile(filepath=str(folder/'scene.blend'),compress=True)
    save(folder/(kind+'.json'),dict(input=meta,text=words,objects=len(scene.objects),
        carriers=sum(1 for o in scene.objects if 'index' in o)))
    s.render(folder/(kind+'.png'))
    s.render_ids(folder/(kind+'-id.png'))
