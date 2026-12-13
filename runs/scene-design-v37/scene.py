"""Assemble real 3D counterparts of the foreground layers from the shared layout output."""
from masters import *
import subprocess
def build_scene(k,scene,tag,savefile=True):
    start(1000)
    t=read(D/'manifest.json')[k]
    s.scene.camera.data.ortho_scale=10
    s.scene.cycles.samples=6
    for j,m in enumerate(scene['marks']):
        i=m['i']
        before=set(s.scene.objects)
        create(m['s'],i%variants(t));bpy.context.view_layer.update()
        children=set(s.scene.objects)-before
        root=bpy.data.objects.new(f'Mark_{i:02d}_{j:02d}',None)
        s.scene.collection.objects.link(root)
        root.empty_display_type='CIRCLE';root.empty_display_size=.57
        root['label']=scene['captions'][i]['name']
        root['value']=m['v'];root['index']=i;root['asset']=m['s']
        for o in children:
            o.parent=root;o.location.z-=5
            o.pass_index=(j+1 if t['family']=='count' else i+1)
            if t['family']=='position' and o.name.split('.')[0] in ('Anchor','Glass','Reflection'):
                o.pass_index=101+i
        w=m['w']/200;h=m['h']/(100*t['height'])
        root.scale=(w,min(w,h),h)
        root.location=pt(m['x']/100,m['y']/100,0);root.rotation_euler.y=m['a']
    if t['family']=='count':
        for a in scene['captions']:box('Support',a['x']/100,7.46,0,1.96,.14,1.6,'BF8744',.028)
    for x,y,u,v,i,role in scene['links']:
        if hypot(x-u,y-v)>.02:stick('Link',(x/100,y/100,.28),(u/100,v/100,.28),.009,'B48B51')
    bpy.context.view_layer.update()
    if savefile:
        s.scene.render.filepath='//foreground.png'
        p=D/k/(tag+'.blend')
        bpy.ops.wm.save_as_mainfile(filepath=str(p),compress=True)
        bpy.ops.wm.open_mainfile(filepath=str(p))
        s.scene=bpy.context.scene
        assert sum(o.get('asset') is not None for o in s.scene.objects)==len(scene['marks'])
    if tag!='custom':s.render_ids(D/k/(tag+'-id.png'))
    print('PASS',k,tag,len(scene['marks']),flush=True)
if __name__=='__main__':
    tasks=read(D/'manifest.json')
    if '--custom' in sys.argv:
        req=read(Path(sys.argv[-1]));k=req['k']
        assert k in tasks and req['alt'] in (0,1)
        js="let q=JSON.parse(require('fs').readFileSync(0,'utf8')),t=require('./manifest.json')[q.k]; t.labels=q.labels; console.log(JSON.stringify(require('./layout.js')(t,q.values,q.alt)))"
        spec=json.loads(subprocess.check_output(['node','-e',js],input=json.dumps(req).encode(),cwd=D))
        build_scene(k,spec,'custom')
    else:
        proof='--proof' in sys.argv
        for k,t in tasks.items():
            if '--only' in sys.argv and t['family']!=sys.argv[-1]:continue
            rec=read(D/k/('proof.json' if proof else 'placements.json'))
            for tag in (['D'] if proof else ['D','swap','edit','both']):
                build_scene(k,rec[tag]['scene'],'first' if proof else tag,savefile=not proof and tag in ['D','swap'])
