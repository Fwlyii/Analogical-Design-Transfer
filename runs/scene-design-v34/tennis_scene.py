from kit import *
def draw(d):
    lights(.43,0,37,2)
    s.light((-4.5,-5.6,10.5),435,1.18,'FFF0D5',target=(0,0,5))
    green=texture('Velvet',['041D14','062F20','23412A'],45,.92,0,.37)
    clay=texture('Court clay',['93380D','CD5428','E57939'],97,.95,0,.63)
    felt=texture('Felt',['B4BA00','DFEA04','F7FF35'],36,.93,0,.39,em=.16)
    gold=mat('F7C86F',.53,.36,.24)
    ivory=mat('FFF1DC',glow=.13)
    box('Green',5,5,.59,10.4,10.4,.22,green)
    for i,v in enumerate(d['values']):
        assert v==int(v) and 0<=v<=24
        x=1.936+i*3.064
        box('Clay',x,5.91,.36,2.947,6.86,.194,clay,.03)
        for u in [-1.303,-1.099,1.099,1.303]:
            box('Side line',x+u,5.82,.246,.025,6.134,.01,ivory)
        for y in [2.77,4.76,7.666,8.881]:
            box('Baseline',x,y,.245,2.635,.023,.01,ivory)
        box('Centre',x,6.208,.24,.027,2.884,.01,ivory)
        for j in range(24):
            a=x+(j%4-1.5)*.541;b=3.202+j//4*.597
            if j>=v:
                ring('Vacancy',a,b,.204,.204,.009,'853A20',N=48)
                continue
            r=.228
            bind(sphere('Ball',a,b,.035,r,felt,N=40),i,v,'unit')
            phi=random.uniform(-.92,.92)
            pts=[]
            for k in range(96):
                t=k*pi/48
                angle=.58*cos(2*t)
                dx=r*cos(t)*cos(angle);dy=r*sin(angle)
                pts.append((a+dx*cos(phi)+dy*sin(phi),b-dx*sin(phi)+dy*cos(phi),.035-r*sin(t)*cos(angle)))
            seam=curve('Seam',pts,.011,ivory,True)
            seam.pass_index=i+1
        for dx in [-1.377,1.377]:
            stick('Post',(x+dx,7.145,.252),(x+dx,7.417,-.154),.035,'222518')
            sphere('Cap',x+dx,7.417,-.154,.049,gold,N=16)
        for j in range(35):
            a=x-1.36+.08*j
            stick('Net',(a,7.145,.223),(a,7.417,-.154),.006,'181609')
        for j in range(6):
            y=7.145+j*.054;z=.22-j*.075
            stick('Cord',(x-1.38,y,z),(x+1.38,y,z),.005 if j!=5 else .013,'181609' if j!=5 else ivory)
        for w,h,z,m in [(2.56,1.265,-.1,gold),(2.495,1.2,-.156,green)]:
            box('Plaque',x,8.447,z,w,h,.095,m,.039)
        label(x,8.16,d['labels'][i],.30,'FFEDBE',True)
        label(x,8.701,v,.543,'FFDA83',True)
        for side in [-1,1]:
            for j in range(5):
                ob=sphere('Laurel',x+side*(.709+.086*sin(.79*j)),8.9-j*.103,-.25,.039,gold,.097,.018,16)
                ob.rotation_euler.y=(-1)**j*side*.71
    label(5,.993,d['title'],.796,'FFEAB0',True)
    box('Caption',5,2.001,.14,6.78,.51,.122,gold,.036)
    label(5,2,d['sub'],.264,'102C1F',True)
    label(5,9.666,d['source'],.207,'FFEDC3')
    for i in range(27):
        x=random.random()*1.51-.18;y=random.uniform(-.3,1.88)*(1-x/2)
        ob=sphere('Ivy',x,y,-.27,.128,mat(random.choice(['4C620F','638531','759344','1B4212'])),.251,.042,N=16)
        ob.rotation_euler.y=random.uniform(-1.4,1.4)
    for j in range(-6,7):
        t=j/7
        h=sqrt(1-t*t)
        stick('String',(9.67+.762*t,.38-1.176*h,-.5),(9.67+.762*t,.38+1.176*h,-.5),.009,gold)
        stick('String',(9.67+.762*h,.38-1.176*t,-.5),(9.67-.762*h,.38-1.176*t,-.5),.009,gold)
    ring('Racket',9.67,.38,-.51,.762,.069,'D68D41',1.176)
    for x in [9.21,10.13]:
        stick('Stem',(x,1.321,-.51),(9.70,1.882,-.51),.048,'C27E36')
    stick('Grip',(9.7,1.878,-.51),(9.838,2.9,-.51),.092,'39170D')
