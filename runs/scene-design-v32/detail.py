"""E only. Preserve a fixed data datum when adding glass, paper or brass."""
from stage import *
from random import Random
def glass(p,x,h):
    white=mat('FFFDF9',glow=.91,alpha=.76)
    low=mat('047279',.26,.25,alpha=.55)
    for dx,r,m in [(-.614,.018,white),(-.561,.006,white),(.624,.011,white),(.688,.011,low),(-.69,.009,low)]:
        y=-(.708**2-dx**2)**.5
        rod(p+'Reflection',(x+dx,y,.095),(x+dx,y,4.08),r,m)
    # Thin bright meniscus inside the data volume. Skip it if thinner than itself.
    if h>.08:
        bpy.ops.mesh.primitive_torus_add(major_segments=64,minor_segments=8,major_radius=.66,minor_radius=.011,location=(x,0,h+.069))
        finish(bpy.context.object,p+'Meniscus',white)
    if h>.16:
        rng=Random(281+int(p[4:6]))
        vs=[];fs=[]
        for j in range(round(h*24)):
            dx=rng.uniform(-.59,.59)
            y=-(.679**2-dx**2)**.5
            z=rng.uniform(.139,h+.04)
            r=rng.uniform(.004,.021)
            n=len(vs)
            vs.extend([(x+dx+r*a,y+r*b,z+r*c) for a,b,c in [(1,0,0),(0,1,0),(-1,0,0),(0,-1,0),(0,0,1),(0,0,-1)]])
            fs.extend([(n+l,n+(l+1)%4,n+4) for l in range(4)])
            fs.extend([(n+(l+1)%4,n+l,n+5) for l in range(4)])
        mesh(p+'Air',vs,fs,mat('ADF7F8',.33,.22,glow=.4,alpha=.55))
def brass(p,x,h):
    gold=mat('DF9A42',.66,.2,glow=.11)
    iron=mat('2F1D27',.49,.3)
    if h>.2:
        b=min(.36,h*.72)
        for z,r in [(b,.104),(.031,.222),(b*.36,.154)]:
            cyl(p+'Collar',(x,0,z),r,.022,gold,.004)
        rod(p+'Spine',(x+.026,-.041,b),(x+.022,-.041,h),.008,gold)
    for dz,r in [(.047,.134),(.096,.146),(.395,.203),(.45,.198)]:
        cyl(p+'Bronze',(x,0,h+dz),r,.016,gold,.004)
    cyl(p+'Hat',(x,0,h+.53),.129,.06,iron,r2=.06)
    ball(p+'Bulb',(x,-.137,h+.233),(.068,.048,.128),mat('FFFBCB',glow=3))
def strata(p,x,h,w):
    # Contoured sheets are inset within each face. Leave the datum and upper edge clear.
    if h<.06:return
    for j,(shade,fraction) in enumerate([('DDA664',.91),('F1C481',.84),('B6B75E',.50),('87A953',.39),('3D8774',.22),('176673',.13)]):
        y=-.57-.012*j
        rng=Random(19+j+int(p[4:6])*7)
        contour=[(-w/2,0),(w/2,0)]
        for step in range(12,-1,-1):
            u=step/12
            height=h*(fraction+min(.053,.11/h)*(sin(u*pi*1.6+j)+rng.uniform(-.35,.35)))
            contour.append(((u-.5)*w,height))
        vs=[(x+u,yy,v) for yy in [y,y+.011] for u,v in contour]
        m=len(contour)
        fs=[tuple(range(m)),tuple(reversed(range(m,m*2)))]
        fs.extend([(l,m+l,m+(l+1)%m,(l+1)%m) for l in range(m)])
        o=mesh(p+'Paper',vs,fs,mat(shade,rough=.94),min(.002,h/80))
        o.pass_index=int(p[4:6])+1
    for sign in [-1,1]:
        rod(p+'Fold',(x+w*.475*sign,-.566,.005),(x+w*.475*sign,-.566,h*.95),.004,'C1995E')
