"""B: text-only design, no reference image or reference assets."""
from stage import *

def build(topic, data):
    world('EAE6DB', .6)
    camera(6)
    light((-4,-5,10),900,6)
    light((5,1,6),440,4)
    box('back',(0,3,4),(18,.1,16),'DFE5E1')
    box('deck',(0,0,-.19),(16,8,.38),'B4B9B3',.05)
    n=len(data['values'])
    for i,v in enumerate(data['values']):
        x=(i-(n-1)/2)*8.4/n
        h=4.75*v/data['maximum']
        if topic=='water':
            cyl('rim',(x,0,5.02),.51,.12,'355564')
            cyl('base',(x,0,.04),.51,.08,'355564')
            for s in [-1,1]: cyl('side',(x+s*.48,0,2.5),.025,5,'879A9E')
            if h: cyl('liquid',(x,0,.08+h/2),.45,h,'167F99')
        elif topic=='electricity':
            if h: cyl('post',(x,0,h/2),.048,h,'203C4A')
            cyl('socket',(x,0,h+.05),.155,.10,'1B3B45')
            ball('light',(x,0,h+.29),(.24,.24,.24),'FFBA53')
            cyl('cap',(x,0,h+.53),.27,.045,'1B3B45')
        else:
            if h: box('terrain',(x,0,h/2),(8.4/n,1.5,h),'246E67',.012)
            cyl('tower',(x,0,h+.34),.025,.68,'FAFAF4')
            for j in range(3):
                a=j*2*pi/3
                rod('blade',(x,-.07,h+.68),(x+.34*sin(a),-.07,h+.68+.34*cos(a)),.025,'356372')
            ball('hub',(x,-.07,h+.68),(.07,)*3,'F8AF55')
    return [(project(((i-(n-1)/2)*8.4/n,0,0))[0],.19) for i in range(n)]
