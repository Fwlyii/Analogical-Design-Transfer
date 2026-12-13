"""Reassemble the same normalized masters as editable objects, using the browser's placement plan."""
from assets import *
from mathutils import Matrix
import subprocess
def assemble(k,items,tag):
    setup(1000)
    s.scene.camera.data.ortho_scale=10
    s.scene.cycles.samples=6
    for m in items:
        i=m['i']
        x,y=m['x']/100,m['y']/100
        w,h=m['w']/200,m['h']/200
        if h<=0:continue
        before=set(s.scene.objects)
        build(m['asset'])
        bpy.context.view_layer.update()
        children=set(s.scene.objects)-before
        root=bpy.data.objects.new('Mark_%02d_%s'%(i,m['name']),None)
        s.scene.collection.objects.link(root)
        root.empty_display_type='CIRCLE'
        root.empty_display_size=.4
        root['value']=m['v'];root['label']=m['name'];root['asset']=m['asset']
        root['index']=i
        for obj in children:
            obj.parent=root
            obj.location.z-=5
            obj.pass_index=i+1
            if m['asset'] in ('sub','rov') and obj.name.split('.')[0] in ('Glass','Reflection'):
                obj.pass_index=i+101
        root.location=pt(x,y,0)
        root.scale=(w,min(w,h),h)
        root.rotation_euler.y=m['a']
        X,Y,U,V=[a/100 for a in m['line']]
        if hypot(X-U,Y-V)>.0001:
            stick('Link%02d'%i,(X,Y,0),(U,V,0),.008,'B47B42')
    s.scene.render.filepath='//carriers.png'
    dest=D/k/('scene.blend' if tag=='base' else tag+'.blend')
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(dest))
    roots=[o for o in bpy.context.scene.objects if o.get('asset')]
    assert len(roots)==sum(m['h']>0 for m in items)
    for r in roots:
        m=items[r['index']]
        assert abs(r['value']-m['v'])<.001
        for delta in [-1,1]:
            p=r.matrix_world@Vector((0,0,delta))
            sx,sy=(p.x+5)*100,(10-p.z)*100
            expected=(m['x']+delta*sin(m['a'])*m['h']/2,m['y']-delta*cos(m['a'])*m['h']/2)
            assert hypot(sx-expected[0],sy-expected[1])<.001
    print('Checked',k,tag,len(roots),flush=True)
    if tag in ['base','swap']:
        s.scene=bpy.context.scene
        s.render_ids(D/k/(tag+'-id.png'))
if __name__=='__main__':
    if len(sys.argv)>1:
        user=read(Path(sys.argv[1]))
        k=user['k']
        assert k in read(D/'settings.json')
        # Node consumes JSON via stdin. The data file is never run as script.
        prog="let u=JSON.parse(require('fs').readFileSync(0,'utf8'));console.log(JSON.stringify(require('./layout.js')(require('./settings.json')[u.k],u.data,u.alt)))"
        plan=json.loads(subprocess.check_output(['node','-e',prog],input=json.dumps(user).encode(),cwd=D))
        assemble(k,plan,'custom')
    else:
        for k in read(D/'settings.json'):
            plans=read(D/k/'geometry.json')
            for tag in ['base','swap']:assemble(k,plans[tag]['layout'],tag)
