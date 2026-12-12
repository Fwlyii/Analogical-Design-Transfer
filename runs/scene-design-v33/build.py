"""One hand-authored scene adapter for archived P3. No input image or texture is loaded."""
from pathlib import Path
import json,sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'scene-design-v32'))
import stage as s
from stage import box,rod,cyl,mat,ball,bpy
def load(f):return json.loads((D/f).read_text('utf8'))
def save(f,x):(D/f).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
def scene(name,size,samples):
    spec=load('input.json')
    q=load('layout.json')
    assert [spec[k] for k in ['pattern','concept','design']]==q['from']
    rows=spec['rows']
    assert len(rows)==6 and all(0<=r['value']<=100 for r in rows)
    if name=='swap':
        for r,v in zip(rows,[0,100,2.2,99,50,25]):r['value']=v
    assert name in ['base','swap','pilot']
    s.reset(size,samples)
    s.world('C6DEEB',.38)
    s.camera(z=5,width=10)
    gain=1 if name=='pilot' else load('feedback.json')['gain']
    s.light((-4,-4,8),355*gain,4,'D9F4FF',target=(0,0,4))
    s.light((5,-3,4),265*gain,4,'FFEAD1',target=(0,0,3))
    s.light((0,-4,7.2),96*gain,5,'FFFFFF',target=(0,0,4))
    steel=mat('56616B',.82,.3)
    chrome=mat('9AA6B3',.85,.26)
    black=mat('14202A',.48,.34)
    dark=mat('091119',.12,.53)
    white=mat('C6D5DC',.15,.35,.17)
    aqua=mat(q['color'],.18,.3,.48)
    ice=mat('ACFAFF',.02,.3,3)
    tag=mat('D8DAD4',.35,.45,.26)
    def panel(n,x,y,z,w,d,h,m,b=0): return box(n,(x,y,z),(w,d,h),m,b)
    def screw(x,y,z,r=.043):
        rod('Rivet',(x,y,z),(x,y-.025,z),r,chrome)
        panel('Drive',x,y-.026,z,r*1.35,.009,.011,dark)
    panel('Wall',0,1.35,4.9,11,.4,11,dark)
    panel('Roof',0,.35,8.94,11,1.1,2.06,mat('101E2B',.16,.6))
    panel('Top rail',0,0,7.72,10,.85,.36,steel,.035)
    panel('Bottom rail',0,0,.63,10,.85,.22,steel,.03)
    panel('Plinth',0,0,.20,10,1.2,.68,black)
    for sign in (-1,1):
        panel('Pillar',4.78*sign,.1,4.12,.61,.8,6.8,steel,.06)
        panel('Vertical strip',4.62*sign,-.32,4.12,.07,.08,6.45,ice,.015)
        for z in [1,3,5,7.26]:screw(sign*4.91,-.31,z)
    for z in [7.89,.525]:
        panel('Profiling',0,-.46,z,10,.09,.035,chrome)
    entries=[]
    for i,row in enumerate(rows):
        prefix='Cable%02d.'%i
        x=(i-2.5)*q['pitch']
        panel(prefix+'Bay',x,.82,4.18,q['pitch']-.035,.43,6.9,mat('263441',.38,.5),.035)
        cyl(prefix+'Sheath',(x,0,4.14),.484,6.8,black,.018)
        for z,h,r,m in [(7.72,.34,.58,steel),(7.485,.13,.515,chrome),(7.33,.18,.501,dark),
            (6.44,.82,.52,steel),(6.87,.055,.529,chrome),(6.01,.055,.529,chrome),
            (.815,.15,.52,chrome),(.945,.11,.505,dark)]:
            cyl(prefix+'Clamp',(x,0,z),r,h,m,.014)
        for z0 in [7.37,.955]:
            for k in range(4):cyl(prefix+'Thread',(x,0,z0-.036*k),.512,.019,steel,.005)
        panel(prefix+'Collar',x,-.36,7.72,1.22,.27,.34,steel,.04)
        panel(prefix+'Plate',x,-.496,6.44,1.17,.17,.79,tag,.055)
        for dx in [-.492,.492]:
            screw(x+dx,-.498,7.72,.05)
            for z in [6.14,6.74]:screw(x+dx,-.582,z,.032)
        z0=q['bottom']
        h=q['height']
        mid=z0+h/2
        panel(prefix+'Inset',x,-.422,mid,.855,.21,h+.21,steel,.076)
        panel(prefix+'Lip',x,-.51,mid,.76,.095,h+.10,dark,.036)
        panel(prefix+'Window',x,-.557,mid,.663,.052,h,white,.009)
        for sign in [-1,1]:
            panel(prefix+'Edge',x+sign*.357,-.57,mid,.015,.012,h,chrome)
        v=row['value']
        dh=h*v/100
        if v>0:
            obj=panel(prefix+'Renewable',x,-.592,z0+dh/2,.663,.017,dh,aqua)
            obj['value']=v
            obj['label']=row['label']
            obj['rule']=spec['pattern']
        bpy.context.view_layer.update()
        def extent(part):
            ob=bpy.data.objects[prefix+part]
            return [ob.location.z-ob.dimensions.z/2,ob.location.z+ob.dimensions.z/2]
        a,b=extent('Window')
        start,end=extent('Renewable') if v else (a,a)
        assert abs(start-a)<1e-5 and end<=b+1e-5
        assert abs(extent('Sheath')[0]-.74)<1e-5 and abs(extent('Sheath')[1]-7.54)<1e-5
        entries.append(dict(**row,x=s.project((x,0,0))[0],top=s.project((x,0,b))[1],bottom=s.project((x,0,a))[1],
            plate=s.project((x,0,6.44))[1],geometry_percent=100*(end-start)/(b-a)))
    assert all(o.type!='MESH' or not o.data.materials or all(n.type!='TEX_IMAGE' for n in o.data.materials[0].node_tree.nodes) for o in s.scene.objects)
    save(name+'.json',dict(rows=entries,size=size,meshes=sum(o.type=='MESH' for o in s.scene.objects)))
    if name=='base':
        bpy.context.preferences.filepaths.save_version=0
        s.scene.render.filepath='//base.png'
        bpy.ops.wm.save_as_mainfile(filepath=str(D/'cables.blend'),compress=True)
    s.render(D/(name+'.png'))
if __name__=='__main__':
    for n in sys.argv[1:] or ['base','swap']:
        scene(n,720 if n=='pilot' else 1440,3 if n=='pilot' else 10)
