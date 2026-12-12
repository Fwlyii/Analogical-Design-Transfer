from kit import *
def draw(d):
    lights(.48,280,43,3.6,'FFF6F1')
    paper=texture('Kozo paper',['DAC6AB','F0E5D3','FCF5DD'],62,.88,0,.59,5,(1,1,1.45))
    box('Washi',5,5,.72,10.2,10.2,.085,paper)
    ink='14294D'
    blues=[texture('Pigment'+str(i),c,7,.68,0,.24,6) for i,c in enumerate([
        ['707DB0','C1CBF2','F2F5FF'],['485C98','9CAEE0','DEE1FA'],['2C367C','627DC2','AECAEF'],['142C66','384D9B','859FDF'],['051753','2A3982','4C7BCC']])]
    gold=mat('EDA523',.24,.34,.26)
    dew=mat('D2EFF9',.35,.12,.06,.67)
    center=(5,5.49)
    def blade(x,y,z,a,l,w,m,petal=False):
        nx=35;ny=14
        def p(t,u):
            profile=(sin(pi*t)**.68)*(.454+.96*t) if t<1 else 0
            width=w*profile*u
            ht=z-.19*l*sin(t*2.61)*(.43+.42*abs(u)+.11*cos(u*pi*5))-.015*sin(27*t)*u*u
            return (x+l*t*sin(a)+width*cos(a),y-l*t*cos(a)+width*sin(a),ht)
        V=[pt(*p(i/nx,2*j/ny-1)) for i in range(nx+1) for j in range(ny+1)]
        F=[(a0,a0+1,a0+ny+2,a0+ny+1) for a0 in range(nx*(ny+1)) if a0%(ny+1)!=ny]
        ob=s.mesh('Petal' if petal else 'Leaf',V,F,m)
        mod=ob.modifiers.new('Paper thickness','SOLIDIFY');mod.thickness=.01
        def line(points,r):
            curve('Vein',[(a,b,c-.012) for a,b,c in points],r,mat('A7C3EC',glow=.03))
        if petal:
            line([p(i/64,0) for i in range(60)],.006)
            for i in range(1,7):
                for sgn in [-1,1]:
                    line([p(i*.105+u*.184,sgn*u*.84) for u in [j/10 for j in range(11)]],.0035)
            for u,t in [(-.385,.62),(.292,.74)]:
                x1,y1,z1=p(t,u)
                r=random.uniform(.025,.065)
                sphere('Rain',x1,y1,z1-r*.62,r,dew,N=16)
                sphere('Glint',x1-r*.31,y1-r*.4,z1-r*1.46,r*.26,mat('FFFFFF',glow=.5),N=10)
        return ob
    for x,y,w in [(1.08,1.18,1),(9.57,.36,-1),(.33,8.98,1),(9.35,9.09,-1)]:
        for j in range(5):
            blade(x,y,.4,w*(1.31+j*1.095),random.uniform(.62,1.49),.285,mat('415D68'))
        for i in range(6):
            x0,y0=pos(x,y,.575,i*pi/3)
            for j in range(4):blade(x0,y0,.19,i+j*pi/2,.409,.177,blues[(j+i)%4])
            sphere('Bud',x0,y0,.116,.066,gold,N=12)
    label(5,.55,d['title'],.78,ink,True)
    label(5,1.145,d['sub'],.25,'233B60',True)
    ring('Axis',*center,.51,3.319,.006,'AB997D')
    for i,v in enumerate(d['values']):
        assert 1<v<250
        angle=i*pi/6;h=v*.01182
        x,y=pos(*center,.354,angle)
        bind(blade(x,y,.29,angle,h,min(.524,.095+h*.165),blues[min(int(v//48),4)],True),i,v)
        x1,y1=pos(*center,.354+h,angle)
        x2,y2=pos(*center,3.299,angle)
        stick('Guide',(x1,y1,.17),(x2,y2,.17),.007,'435979')
        sphere('Anchor',x2,y2,.16,.031,ink,N=12)
        xx,yy=pos(*center,3.76,angle)
        label(xx,yy-.148,d['labels'][i],.205,'34507E')
        label(xx,yy+.145,f'{v:.1f}',.292,ink,True)
    disk('Seed',*center,.25,.36,.2,'B36D21',.032)
    ring('Rim',*center,.09,.354,.017,gold)
    for i in range(53):
        x,y=pos(*center,sqrt(i)*.042,2.39996*i)
        sphere('Pollen',x,y,.018,.047,random.choice([gold,mat('FFD362'),mat('C87C1A')]),N=12)
    label(5,9.772,d['source']+'   ·   从花心金边量至瓣尖',.166,'283E61')
