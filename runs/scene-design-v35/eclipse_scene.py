from kit import *
from math import acos
def separation(f):
    if f in (0,1):return 2*(1-f)
    lo,hi=0.,2.
    for _ in range(55):
        d=(lo+hi)/2
        ratio=(2*acos(d/2)-.5*d*sqrt(4-d*d))/pi
        if ratio>f:lo=d
        else:hi=d
    return (lo+hi)/2
def draw(data):
    lights(.34,72,21,4)
    black=mat('0D0617',rough=.94)
    hot=mat('FFAD41',glow=3.7)
    copper=mat('D87E48',.5,.32,.45)
    sky=gradient('Sunset',[(0,'0F0822'),(.34,'1B0C26'),(.63,'321533'),(.74,'68324F'),(.798,'FF8A49'),(.93,'2E1930'),(1,'09132A')])
    box('Sky',5,5,3.55,10.1,10.1,.1,sky)
    for j in range(490):
        x=random.uniform(0,10);y=random.uniform(0,7)
        r=.003+random.random()**7*.015
        sphere('Star',x,y,3.17,r,mat('FFE5D2',glow=1.26),N=8)
    curve('Orbit',[(x,.38+.055*(x-5)**2,1) for x in [2.6+.06*i for i in range(81)]],.006,copper)
    for i in range(-2,3):
        x=5+i*.61;y=.38+.055*(x-5)**2;r=.192-.04*abs(i)
        disk('Phase',x,y,.46,r,.05,hot)
        disk('Phase mask',x+.027*i,y,.3,r*.96,.05,black)
    label(5,1.238,data['title'],.895,'FFCA83',True)
    label(5,2.104,data['sub'],.244,'FFE5CA',True)
    for i,v in enumerate(data['values']):
        assert 0<=v<=100
        x=1.763+3.237*i;y=4.017;r=1.321
        fire=texture('Photosphere'+str(i),['8F1B00','E73400','FF7106','FFB115','FFD25E'],10,.75,0,.28,8,em=1.98)
        shadow=texture('Umbra'+str(i),['040415','0F0A15','2D1724'],7,.96,0,.25,7,em=.15)
        sun=bind(disk('Sun',x,y,0,r,.11,fire,N=320),i,v,'sun')
        for t in range(17):
            ring('Glow',x,y,.19,r+.047+t*.012,.009,mat('FB5F12',glow=.35,alpha=.3*(1-t/17)**2),N=220)
        for j in range(94):
            a=random.uniform(0,2*pi)
            p=random.uniform(.012,.086)
            curve('Corona',[(*pos(x,y,r+p*sin(u*pi/18),a+u*.003),.156) for u in range(19)],.005,mat('FF7F0A',glow=.69,alpha=.45))
        ring('Solar limb',x,y,.086,r+.040,.008,hot,N=272)
        ratio=v/100
        sep=separation(ratio)
        sun['center_distance_over_radius']=sep
        if ratio==1:
            shade=disk('Shadow',x,y,-.10,r,.07,shadow,N=320)
        elif ratio:
            a=-pi/4
            w=acos(sep/2)
            pts=[]
            for u,cy,b in [(x,y,a),(x+sep*r*cos(a),y+sep*r*sin(a),a+pi)]:
                for j in range(193):
                    t=b-w+2*w*j/193
                    pts.append((u+r*cos(t),cy+r*sin(t)))
            shade=panel('Shadow',pts,-.117,.043,shadow,0)
        if ratio:
            shade.pass_index=11+i
            shade['fraction']=ratio
        for z,w,h,m in [(.3,1.886,.452,copper),(.23,1.845,.413,black)]:
            box('City plate',x,5.897,z,w,h,.079,m,.036)
        for sgn in [-1,1]:
            box('Diamond',x+sgn*.933,5.897,.126,.092,.092,.035,copper,.01,pi/4)
            box('Hairline',x+sgn*1.119,5.897,.135,.344,.013,.027,copper)
        label(x,5.891,data['labels'][i],.276,'FFE0AE',True)
        label(x,6.65,f'{v:g}%',.634,'FFCB83',True)
    for j,col in enumerate(['864158','532E50','332446','211937','120E25']):
        pts=[]
        for n in range(165):
            x=n/16-.12
            y=7.984+.388*j-.27*cos(.76*x+2*j)-.182*sin(x*2.3+j)+random.uniform(-.083,.087)
            pts.append((x,y))
        panel('Ridge',pts+[(10.15,10.2),(-.18,10.2)],2.85-.422*j,.06,mat(col,glow=.22),.002)
    for x,y,a in [(1.23,8.711,1),(8.858,9.01,.63)]:
        panel('Cliff',[(x-1.24,10.2),(x-.81,y),(x+.84,y),(x+1.7,10.2)],.68,.17,'100E23')
        box('Observatory',x,y-.18*a,.12,1.01*a,.44*a,.65,'342139',.022)
        sphere('Dome',x,y-.4*a,.14,.467*a,mat('71516B',.44,.39),N=64)
        box('Slit',x+.074*a,y-.636*a,-.34,.052*a,.405*a,.045,hot)
        for j in range(-3,4):box('Window',x+j*.124*a,y-.18*a,-.26,.051*a,.116*a,.04,hot)
        box('Balcony',x,y-.4*a,-.15,1.11*a,.068*a,.61,black)
    for j in range(68):
        x=random.uniform(0,10)
        y=8.65+.62*min(abs(x-1.23),abs(x-8.86))
        if min(abs(x-1.23),abs(x-8.86))<.62 or y>10.15:continue
        h=random.uniform(.18,.51)
        for t in range(3):
            q=y-t*h*.19
            panel('Pine',[(x-.16*h,q),(x,q-.61*h),(x+.16*h,q)],.48-j*.001,.028,black,0)
    box('Caption',5,9.664,-.16,5.46,.505,.162,black,.043)
    label(5,9.56,data['source'],.16,'F2C795')
    label(5,9.77,'等视径示意 · 遮挡方向统一',.14,'F9DABA')
