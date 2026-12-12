"""Small generic Blender building blocks. World axes: x right, y into page, z up."""
from math import pi,sin,cos,radians
from pathlib import Path
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
ROOT=Path(__file__).resolve().parent
def reset(res=900,samples=6):
    global scene,materials
    bpy.ops.wm.read_factory_settings(use_empty=True)
    materials={}
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.samples=samples
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=4
    scene.cycles.transparent_max_bounces=12
    scene.cycles.seed=19
    scene.render.resolution_percentage=100
    scene.render.resolution_x=scene.render.resolution_y=res
    scene.render.image_settings.file_format='PNG'
    scene.render.film_transparent=True
    scene.view_settings.view_transform='Standard'
    scene.render.threads_mode='FIXED'
    scene.render.threads=12
def rgb(c):
    return tuple((int(c[i:i+2],16)/255)**2.2 for i in (0,2,4))+(1.,)
def world(c,strength):
    w=bpy.data.worlds.new('Skylight')
    w.use_nodes=True
    scene.world=w
    b=w.node_tree.nodes.get('Background')
    b.inputs[0].default_value=rgb(c)
    b.inputs[1].default_value=strength
def camera(angle=0,z=2.9,width=10,yaw=0):
    b=bpy.data.cameras.new('Poster')
    b.type='ORTHO'
    b.ortho_scale=width
    ob=bpy.data.objects.new('Poster',b)
    scene.collection.objects.link(ob)
    a=radians(angle)
    p=radians(yaw)
    ob.location=(20*cos(a)*sin(p),-20*cos(a)*cos(p),z+20*sin(a))
    ob.rotation_euler=(pi/2-a,0,p)
    scene.camera=ob
    bpy.context.view_layer.update()
def project(loc):
    pos=world_to_camera_view(scene,scene.camera,Vector(loc))
    return (pos.x,1-pos.y)
def light(loc,power,size,color='FFFFFF',target=(0,0,2),point=False):
    b=bpy.data.lights.new('Lamp','POINT' if point else 'AREA')
    ob=bpy.data.objects.new('Lamp',b)
    scene.collection.objects.link(ob)
    ob.location=loc
    b.energy=power
    b.color=rgb(color)[:3]
    if point: b.shadow_soft_size=size
    else:
        b.shape='DISK'
        b.size=size
        ob.rotation_euler=(Vector(target)-ob.location).to_track_quat('-Z','Y').to_euler()
    return ob
def mat(c,metal=0,rough=.45,glow=0,alpha=1,name=None):
    if not isinstance(c,str): return c
    key=(c,metal,rough,glow,alpha,name)
    if key in materials: return materials[key]
    m=bpy.data.materials.new(name or c)
    m.use_nodes=True
    m.diffuse_color=rgb(c)[:3]+(alpha,)
    p=m.node_tree.nodes.get('Principled BSDF').inputs
    p['Base Color'].default_value=rgb(c)
    p['Metallic'].default_value=metal
    p['Roughness'].default_value=rough
    p['Alpha'].default_value=alpha
    if glow:
        p['Emission Color'].default_value=rgb(c)
        p['Emission Strength'].default_value=glow
    materials[key]=m
    return m
def finish(o,name,m,bevel=0):
    o.name=name
    o.data.materials.append(mat(m))
    if bevel:
        mod=o.modifiers.new('Soft edge','BEVEL')
        mod.width=bevel
        mod.segments=3
    return o
def mesh(name,verts,faces,m,bevel=0):
    data=bpy.data.meshes.new(name)
    data.from_pydata(verts,[],faces)
    data.update()
    ob=bpy.data.objects.new(name,data)
    scene.collection.objects.link(ob)
    return finish(ob,name,m,bevel)
def box(name,loc,dim,m,bevel=0):
    a,b,c=[r/2 for r in dim]
    v=[(x,y,z) for z in (-c,c) for x,y in [(-a,-b),(a,-b),(a,b),(-a,b)]]
    f=[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    o=mesh(name,v,f,m,bevel)
    o.location=loc
    return o
def cyl(name,loc,r,h,m,bevel=0,r2=None,n=48):
    verts=[(rr*cos(2*pi*i/n),rr*sin(2*pi*i/n),z) for rr,z in [(r,-h/2),(r if r2 is None else r2,h/2)] for i in range(n)]
    faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    o=mesh(name,verts,faces,m,bevel)
    for p in list(o.data.polygons)[2:]: p.use_smooth=True
    o.location=loc
    return o
def rod(name,v1,v2,r,m,r2=None):
    v=Vector(v2)-Vector(v1)
    o=cyl(name,(Vector(v2)+Vector(v1))*.5,r,v.length,m,r2=r2,n=16)
    o.rotation_euler=v.to_track_quat('Z','Y').to_euler()
    return o
def ball(name,loc,dim,m):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16,location=loc)
    o=bpy.context.object
    o.scale=dim
    for p in o.data.polygons:p.use_smooth=True
    return finish(o,name,m)
def render(path,blend=None):
    bpy.context.view_layer.update()
    scene.render.filepath=str(path)
    if blend:
        scene.render.filepath='//E-geometry.png'
        bpy.ops.file.pack_all()
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.wm.save_as_mainfile(filepath=str(blend),compress=True)
    scene.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)

def render_ids(path):
    """An occlusion-aware object-index pass, before the typography layer."""
    layer=scene.view_layers[0]
    layer.use_pass_object_index=True
    layer.pass_alpha_threshold=.5
    scene.use_nodes=True
    tree=scene.node_tree
    tree.nodes.clear()
    src=tree.nodes.new('CompositorNodeRLayers')
    scale=tree.nodes.new('CompositorNodeMath')
    scale.operation='DIVIDE'
    scale.inputs[1].default_value=255
    tree.links.new(src.outputs['IndexOB'],scale.inputs[0])
    target=tree.nodes.new('CompositorNodeComposite')
    tree.links.new(scale.outputs[0],target.inputs[0])
    scene.render.image_settings.color_mode='BW'
    scene.view_settings.view_transform='Raw'
    scene.render.dither_intensity=0
    scene.cycles.samples=1
    scene.cycles.use_denoising=False
    scene.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)
