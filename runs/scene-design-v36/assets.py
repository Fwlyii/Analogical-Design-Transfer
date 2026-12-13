"""Parametric 3D components. Each master has a 2.4 unit orthographic viewport.
Model planes are X-Z, centre (0, 0, 5) in Blender or (5,5) in the drawing helpers."""
from prepare import *
import kit as g
from kit import *
from math import exp
def planet(i,alt):
    if alt:
        dark=mat('083553',.21,.25)
        gold=mat('E6AF50',.71,.3,.18)
        sphere('Globe',5,5,0,1,dark,N=96)
        for axis in [0,1]:
            for t in [-.88,-.65,-.35,0,.35,.65,.88]:
                r=sqrt(1-t*t)
                pts=[(5+(r*sin(a) if axis else t),5+(t if axis else r*sin(a)),-r*cos(a)) for a in [(j-32)*pi/64 for j in range(65)]]
                curve('Meridian',pts,.008,gold)
        ring('Rim',5,5,0,.989,.011,gold)
        return
    colors=[['481411','883107','D97A0C','FFC34D','FFE2A1','803107'],
    ['913917','CC8B5C','FAD4A9','FDF3E3','CDDDDD'],
    ['361F1C','69534B','B1A19A','62504C','CBC8CF','A29286'],
    ['091122','352C2A','5A473F','322526','837766','B9A686']]
    m=texture('Moon'+str(i),colors[i],[4,6,5,12][i],.7,.04,.5,8,(1,1,1.4),.085)
    sphere('Satellite',5,5,0,1,m,N=104)
    if i==1:
        for j in range(21):
            a=random.random()*pi;h=random.uniform(-.91,.91);points=[]
            for t in range(48):
                w=(t-24)/25*sqrt(1-h*h);hh=h+.013*sin(t*.55+j)+random.uniform(-.007,.007)
                points.append((5+cos(a)*w+sin(a)*hh,5+sin(a)*w-cos(a)*hh,-sqrt(max(0,1-w*w-hh*hh))-.004))
            curve('Crack',points,random.uniform(.0015,.006),'A46234')
    else:
        for j in range([104,0,132,254][i]):
            a=random.random()*pi*2;t=random.uniform(.08,1.45)
            r=.006+random.random()**4*.053
            x=sin(t)*cos(a);y=sin(t)*sin(a)
            sphere('Crater',5+x,5+y,-cos(t)+.74*r,r,mat(random.choice(colors[i]),rough=.95),N=10)
def sub(i,alt):
    yellow=mat('F2A011',.44,.28,.23) if not alt else mat('D64024',.28,.25,.23)
    chrome=mat('818888',.75,.24)
    dark=mat('0B2234',.46,.33)
    glass=mat('054875',.28,.105,.21)
    glow=mat('FFF1BC',glow=3)
    if alt:
        box('Hull',5,5,0,1.363,1.025,1.2,yellow,.23)
        for side in [-1,1]:
            box('Outrigger',5+side*.808,5.02,0,.22,1.42,.56,chrome,.095)
            disk('Prop',5+side*.812,4.63,-.33,.217,.25,dark,.035)
            for j in range(3):box('Rotor',5+side*.812,4.63,-.483,.331,.066,.043,'CCCCB0',a=j*pi/3)
    else:
        sphere('Hull',5,5,0,.75,yellow,N=64)
        for u in [-1,1]:
            disk('Thruster',5+u*.688,5,-.118,.234,.624,chrome,.047)
            disk('Side lamp',5+u*.707,5,-.474,.143,.13,glow,.04)
            stick('Landing leg',(5+u*.29,5.51,0),(5+u*.342,5.86,0),.043,dark)
        box('Landing rail',5,5.86,0,1.026,.07,.522,dark,.03)
    for rad,z,m in [(.407,-.59,dark),(.353,-.696,chrome),(.314,-.761,dark)]:
        disk('Seal',5,5,z,rad,.13,m,.018)
    sphere('Glass',5,5,-.786,.293,glass,rz=.151)
    sphere('Reflection',4.888,4.9,-.912,.068,glow,.043,.018)
    for j in range(10):sphere('Bolt',*pos(5,5,.334,j*pi/5),-.794,.019,chrome,N=12)
    box('Hatch',5,4.32,0,.45,.246,.55,chrome,.037)
    ring('Tie',5,4.12,0,.123,.034,yellow)
def petal(i,alt):
    pal=[['314583','4F70C6','98A6E0','CCD6FF'],['112862','344798','7385CE','A8BDEB'],['041444','1C3378','324298','6976B6'],['772045','CD5265','FF9387','FBD3B3']]
    m=texture('Ink',pal[3 if alt else i],8,.72,.04,.36,7,(1,1,1.1),.18)
    def p(t,u):
        w=(sin(pi*t)**(.88 if alt else .55))*(.282+.90*t)*u
        z=-.36*sin(pi*t*.83)*(.66+.31*abs(u)+.124*cos(u*pi*5))-.04*sin(27*t)*u*u
        return 5+w,6-2*t,z
    n=56;q=24
    V=[pt(*p(j/n,2*k/q-1)) for j in range(n+1) for k in range(q+1)]
    F=[(a,a+1,a+q+2,a+q+1) for a in range(n*(q+1)) if a%(q+1)!=q]
    ob=s.mesh('Petal',V,F,m)
    ob.modifiers.new('Edge','SOLIDIFY').thickness=.006
    def line(A,r):curve('Vein',[(x,y,z-.008) for x,y,z in A],r,mat('F9C183' if alt else 'B9C9E1',alpha=.63))
    line([p(t/72,0) for t in range(70)],.007)
    for j in range(1,15):
        for side in [-1,1]:
            line([p(.038+j*.055+.138*t,side*t*.943) for t in [k/22 for k in range(22)]],.0038)
    for t,u,r in [(.55,-.42,.069),(.74,.366,.039),(.672,-.188,.021)]:
        x,y,z=p(t,u)
        sphere('Droplet',x,y,z-r*.56,r,mat('BAC9F8',.24,.12,.08,.57),N=20)
        sphere('Dew',x-r*.31,y-r*.42,z-r*1.39,r*.26,mat('FEFFFF',glow=.55),N=12)
def balloon(i,alt):
    colors=['BD2930','175598','008674','EF6A1F','63385C']
    mats=[mat(colors[i],.13,.46,.168),mat('FFE3A5',.05,.48,.19),mat('FFAB25',.1,.43,.23)]
    n=128;l=46
    def env(a,t):
        r=.693*(sin(t*pi)**.79)*(.757+.40*t)*(1+.045*cos(16*a))+.096*(1-t)
        return (5+r*cos(a),5.501-1.501*t,r*sin(a))
    vertices=[pt(*env(2*pi*k/n,j/l)) for j in range(l+1) for k in range(n)]
    faces=[(j*n+k,j*n+(k+1)%n,(j+1)*n+(k+1)%n,(j+1)*n+k) for j in range(l) for k in range(n)]
    ob=s.mesh('Silk',vertices,faces,mats[0])
    for m in mats[1:]:ob.data.materials.append(m)
    for j,p in enumerate(ob.data.polygons):
        t=j//n
        p.material_index=2 if t in [3,4,11,12,36,37] else ((j%n)//8+(t//7 if alt else 0))%2
        p.use_smooth=True
    for j in range(16):
        a=(j+.5)*pi/8
        curve('Stitch',[env(a,t/l) for t in range(l+1)],.004,'834425')
    for sign in [-1,1]:
        stick('Cord',(5+sign*.112,5.448,0),(5+sign*.106,5.812,0),.013,'432131')
    box('Basket',5,5.893,0,.28,.214,.261,mat('692916',glow=.15),.024)
    for j in range(3):box('Reed',5,5.813+j*.062,-.135,.28,.022,.022,'D98941')
    sphere('Burner',5,5.652,0,.038,mat('FF9521',glow=3),.10,.04)
models={'moon'+str(i):(planet,i,False) for i in range(4)}
models.update(globe=(planet,0,True),sub=(sub,0,False),rov=(sub,0,True),lotus=(petal,0,True),check=(balloon,4,True))
models.update({'petal'+str(i):(petal,i,False) for i in range(3)})
models.update({'silk'+str(i):(balloon,i,False) for i in range(4)})
def setup(size=512):
    s.reset(size,10)
    s.camera(z=5,width=2.4)
    s.scene.cycles.max_bounces=3
    bpy.context.preferences.filepaths.save_version=0
    lights(.47,267,68,3.46,'FFEDD4')
    s.light((2,2,7),255,2.4,'FFE2AF',target=(0,0,5))
def build(k):
    g.balls.clear()
    random.seed(102)
    fn,i,b=models[k];fn(i,b)
if __name__=='__main__':
    (D/'assets').mkdir(exist_ok=True)
    for k in sys.argv[1:] or models.keys():
        setup()
        build(k)
        s.render(D/'assets'/(k+'.png'))
