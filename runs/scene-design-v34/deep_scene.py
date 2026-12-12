from kit import *
def draw(d):
    lights(.48,245,24,3)
    sky=gradient('Sky',[(0,'A4DEF0'),(.7,'E0FBF9'),(1,'7DCFD9')])
    box('Sky',5,1,3.3,10.3,2.6,.12,sky)
    sea=gradient('Deep sea',[(0,'00BACA'),(.15,'04759A'),(.5,'002857'),(1,'000D2B')])
    box('Water',5,6.11,3,10.4,8,.15,sea)
    ice=mat('EAFFF6',glow=.24)
    for j in range(29):
        x=random.choice([.12,9.92])+random.uniform(-1.37,1.37)
        sphere('Cloud',x,.9+.28*sin(x*6),2.3,.4,ice,.18,.072,N=24)
    for x in [1.3,1.81,8.37,8.8]:
        y=random.uniform(.78,1.52)
        curve('Gull',[(x+t*.18,y-.09*sin(abs(t)*1.6),1.8) for t in [i/12 for i in range(-12,13)]],.018,'206381')
    for i in range(9):
        x=1.35+i*.45
        panel('Light',[(x,2.21),(x+.32,2.21),(x+.67+random.random(),5.1+random.random()*1.45)],2.7,.004,mat('8AE7FB',glow=.18,alpha=.055),0).visible_shadow=False
    for j,color in enumerate(['01648B','054569','083258','062047','07122B']):
        m=texture('Ocean paper'+str(j),[color,'002346',color],32,.8,0,.12,em=.16)
        points=[]
        for i in range(101):
            x=i*.102-.1
            y=4.85+4.2*sin(.222*x)+j*.55+.24*sin(x*1.7+j)+random.uniform(-.095,.095)
            points.append((x,y))
        panel('Canyon',points+[(10.1,10.3),(-.1,10.3)],2.25-j*.26,.11,m,.008)
        curve('Stratum',[(x,y,2.23-j*.26) for x,y in points],.013,mat(['3392A7','197FA1','167997','125070','142646'][j],glow=.2))
    for j in range(4):
        c=['EBFDFF','13C5D8','00758D','E9FFFF'][j]
        curve('Surf',[(i/30,2.1+j*.034+.026*sin(.21*i+j)+.016*sin(.47*i),.6+j*.08) for i in range(302)],.024,mat(c,glow=.33))
    for j in range(83):
        x=random.uniform(.1,9.9)
        y=random.uniform(2.44,8.9)
        ring('Bubble',x,y,.91,.008+.029*random.random()**3,.004,mat('4FA5BB',glow=.18),N=14)
    for j in range(57):
        x=random.uniform(0,9.95)
        y=3.82+.41*sin(.82*x)+random.uniform(-.29,.32)
        if j>39:x=random.uniform(.1,5.8);y=8.26+.43*sin(1.1*x)+random.uniform(-.22,.22)
        a=random.uniform(.045,.117)
        m=mat(random.choice(['6DBFD4','488FAB','BCDBD9']),glow=.18)
        sphere('Shoal',x,y,.64,a,m,a*.29,.025,14)
        panel('Fin',[(x-a*.7,y),(x-a*1.53,y-a*.43),(x-a*1.53,y+a*.43)],.64,.01,m,0)
    label(5,.78,d['title'],.82,'072952',True)
    label(5,1.50,d['sub'],.281,'0B3A55',True)
    orange=mat('FF5512',.2,.3,.23)
    steel=mat('3F5255',.72,.24)
    lemon=mat('FFB600',.38,.3,.33)
    for i,v in enumerate(d['values']):
        x=1.14+i*1.93;y=2.15+v/1940
        assert 3.3<y<8.05
        sphere('Buoy',x,2.15,-.08,.154,orange,.141)
        ring('Life ring',x,2.15,-.08,.167,.021,ice,.025)
        stick('Mast',(x,2.15,-.07),(x,1.784,-.07),.012,steel)
        panel('Pennant',[(x,1.78),(x+.25,1.845),(x,1.9)],-.067,.022,orange)
        stick('Line',(x,2.15,-.01),(x,y,-.01),.012,mat('C0E5E7',glow=.63))
        box('Hook',x,y-.214,0,.14,.12,.13,steel,.015)
        bind(sphere('Probe',x,y,-.06,.234,lemon),i,v)
        disk('Porthole',x,y,-.27,.124,.055,steel,.009)
        disk('Glass',x,y,-.30,.091,.027,mat('003C5C',.32,.15))
        sphere('Glint',x-.036,y-.037,-.321,.024,ice)
        for side in [-1,1]:
            sphere('Floodlight',x+side*.22,y+.054,-.14,.064,mat('FFF2AF',glow=3))
            panel('Cone',[(x+side*.22,y+.05),(x+side*.61,y+.48),(x+side*.33,y+.54)],-.09,.004,mat('FFF6AD',alpha=.18,glow=.36),0)
        box('Nameplate',x,y+.526,-.17,1.27,.396,.085,mat('FFE8B5',glow=.38),.04)
        label(x,y+.526,d['labels'][i],.255,'0C243F',True)
        label(x,y+1.03,v,.386,'FFF1CB',True)
    for j in range(5):
        x=.23+j*.38
        for l in range(3):
            pts=[(x+.04*sin(t*.31)+t*.006*(l-1),10.1-t*.027,-.35) for t in range(random.randrange(15,43))]
            curve('Coral',pts,.029,mat(['5084A9','71B3B8','BD8FA9'][j%3],glow=.25))
    box('Caption',5,9.65,-.2,5.96,.49,.08,mat('041932',glow=.15),.03)
    label(5,9.64,d['source'],.20,'C0ECFF')
