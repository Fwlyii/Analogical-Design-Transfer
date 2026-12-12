from kit import *
def draw(d):
    lights(.37,500,100,3,'FFDBA6')
    s.light((2,1.4,7.4),620,3,'FAD9BA',target=(0,0,4.9))
    gold=mat('E8AB53',.68,.29,.24)
    hot=mat('FFD278',.34,.25,1.5)
    brass=mat('895124',.53,.35,.09)
    ink=mat('081323',.16,.55)
    sky=texture('Starfield',['020615','07142C','1D2B53','554C5F'],5,.94,0,.05,7,(1,1,1),.24)
    box('Night',5,5,3.5,10.1,10.1,.08,sky)
    for j in range(400):
        x=random.uniform(0,10);y=random.uniform(0,9.7);r=random.random()**4*.018+.006
        sphere('Star',x,y,3.36,r,hot if j%3 else mat('BBDCFF',glow=1.3),N=8)
        if j%17==0:
            for a in [0,pi/2]:
                box('Rays',x,y,3.3,.009,r*10,.01,hot,a=a)
    for j in range(3):
        ring('Orbit',5,5.15,2.85,5.8-j*.7,.006,brass,1.78-j*.38)
    for j in range(3):
        ring('Arch',5,5.6,.06,6.45-j*.105,[.07,.035,.022][j],brass if j==0 else gold,5.42-j*.095,pi,2*pi)
    for i in range(13):
        x=5+(i-6)*.38
        if i==6:continue
        y=.48+.056*(i-6)**2/4
        sphere('Phase',x,y,-.1,.043 if i%2 else .025,gold,N=16)
    def star(x,y,r,z):
        panel('Compass',[pos(x,y,r*(1 if i%4==0 else .62 if i%2==0 else .21),i*pi/8) for i in range(16)],z,.042,gold)
        sphere('Jewel',x,y,z-.03,r*.14,hot,N=16)
    star(5,.46,.29,-.1)
    for x in [.96,9.04]:
        star(x,1.84,.32,-.1)
        ring('Frame',x,1.84,-.15,.405,.014,gold)
    label(5,1.29,d['title'],.75,'FFDA91',True)
    box('Legend',5,2.08,.07,5.85,.5,.1,ink,.04)
    label(5,2.08,d['sub'],.267,'FFECCB')
    colors=[['3E1809','AB3908','F09519','FFE78A','57260D'],['81412B','EAC791','F2DBC3','FFF1DF'],['2D2232','594B4B','A39693','DFD4C1','5C6573'],['12131B','26232A','574839','A89D94','C3C1B3']]
    for j in range(3):
        curve('Gantry',[(x,2.55+.013*(x-5)**2+j*.047,.25) for x in [i/10 for i in range(101)]],.042 if j==1 else .013,[gold,brass,hot][j])
    for i,v in enumerate(d['values']):
        x=1.37+i*2.42;y=4.68;r=v/4800
        assert .05<r<1.17
        z=2.60+.013*(x-5)**2
        stick('Suspension',(x,z,0),(x,y-r,0),.017,gold)
        disk('Pivot',x,z,0,.159,.55,brass,.015)
        ring('Crown',x,z,-.28,.138,.018,gold)
        star(x,z,.128,-.3)
        ring('Hook',x,y-r-.067,0,.072,.017,gold)
        sphere('Cap',x,y-r,0,.087,gold,.038)
        m=texture('Regolith'+str(i),colors[i],[5,6,4,10][i],.66,.05,.53,7,(1,1,1.25),.08)
        bind(sphere('Moon.'+str(i),x,y,0,r,m,N=96),i,v)
        for j in range([54,0,41,98][i]):
            a=random.random()*2*pi;b=random.uniform(0,1.45)
            rr=random.uniform(.012,.063)*r
            dx=r*cos(a)*sin(b);dy=r*sin(a)*sin(b)
            sphere('Dust',x+dx,y+dy,-r*cos(b)+rr*.62,rr,mat(random.choice(colors[i]),rough=.9),N=10)
        if i==1:
            for j in range(14):
                a=random.random()*pi;h=random.uniform(-.8,.8);p=[]
                for t in range(36):
                    w=(t-18)/19*sqrt(1-h*h);hh=h+.019*sin(t*.6+j)
                    p.append((x+r*(cos(a)*w+sin(a)*hh),y+r*(sin(a)*w-cos(a)*hh),-r*sqrt(max(0,1-w*w-hh*hh))-.004))
                curve('Ice fissure',p,.006,'AC7652')
        stick('Drop',(x,y+r,0),(x,6.1,0),.011,brass)
        for w,h,z,m in [(1.99,1.09,.05,gold),(1.93,1.03,-.025,ink)]:
            box('Cartouche',x,6.61,z,w,h,.10,m,.05)
        star(x,6.06,.127,-.13)
        label(x,6.36,d['labels'][i],.247,'FDEAC4',True)
        label(x,6.84,v,.465,'FFD484',True)
    jup=texture('Jovian bands',['784329','D1844B','E2B286','F9E1C1','975235'],2.8,.6,0,.24,7,(1,1,10),.14)
    sphere('Jupiter',5,12.17,1.76,4.81,jup,4.81,1.53,N=128)
    for x in [.69,9.31]:
        disk('Armillary',x,8.14,0,.648,.25,ink)
        for w in [.22,.53,.66]:ring('Meridian',x,8.14,-.26,w,.022,gold,.66)
        ring('Ecliptic',x,8.14,-.32,.78,.03,gold,.125)
        star(x,8.14,.205,-.36)
        box('Column',x,8.97,0,.24,.55,.55,brass,.022)
    box('Base',5,9.55,0,10.2,1,.3,ink,.035)
    for y in [9.05,9.13,9.86]:box('Trim',5,y,-.22,10,.026,.045,gold)
    label(5,9.48,d['source'],.20,'FADAB0')
    label(5,9.73,'直径同比例 · 间距与下方木星均为示意',.14,'E7D5B5')
