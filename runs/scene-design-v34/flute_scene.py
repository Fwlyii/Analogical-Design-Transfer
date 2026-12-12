from kit import *
def draw(d):
    lights(.44,436,95,3,'FFEDD2')
    red=texture('Vermilion',['480506','830709','AF1C0A'],14,.87,0,.41)
    box('Silk',5,5,.92,10.2,10.2,.12,red)
    gold=mat('EFA945',.78,.26,.16)
    sun=mat('FFE39C',.47,.3,.28)
    green=mat('014744',.2,.46)
    cord=mat('007071',.29,.31)
    reed=texture('Bamboo',['733408','D48835','F4B65B','FFCE80'],3,.38,.05,.145,5,(9,9,.37))
    inlay=mat('071F25',.4,.37)
    label(5,.74,d['title'],.842,'FFDD8F',True)
    label(5,1.47,d['sub'],.262,'FFE5B3')
    for side in [-1,1]:
        x=5+side*3.46
        box('Line',x,1.49,.4,1.12,.016,.02,sun)
        box('Gem',x+side*.54,1.49,.39,.1,.1,.028,sun,a=.785)
    def blossom(x,y,z,r,m):
        for j in range(5):
            a=j*2*pi/5
            f=sphere('Blossom',*pos(x,y,.58*r,a),z,r*.44,m,r*.6,r*.19,16)
            f.rotation_euler.y=a
        sphere('Pollen',x,y,z-.03,r*.32,gold,N=16)
    for j in range(14):
        a=-.24-j*.105;b=a-.1
        pts=[pos(10.1,9.55,r,w) for r,w in [(1.07,a),(2.75,a),(2.75,b),(1.07,b)]]
        panel('Fan',pts,.56,.047,gold if j%2 else inlay)
        stick('Ribs',(10.1,9.55,.555),(*pts[1],.555),.018,sun)
    for x,y,z in [(0,0,.06),(10,9.24,.17)]:
        pts=[(x+(1 if x==0 else -1)*t*.09,y+.14+.18*sin(.33*t)+t*.014,z) for t in range(25)]
        curve('Plum branch',pts,.047,'381410')
        for t in [1,4,9,13,18,22]:
            a,b,c=pts[t]
            blossom(a,b,c-.12,random.uniform(.117,.295),'FFE5C9')
    for j in range(6):
        pts=[(1.04+.131*sin(.19*i+j*pi/3)+.049*sin(.052*i),2.33+.029*i,-.08+.113*cos(.19*i+j*pi/3)) for i in range(77)]
        curve('Braid',pts,.044,cord if j%2 else green)
    ring('Ring',1.417,2.49,-.065,.366,.057,gold)
    for y,r,m in [(4.58,.21,gold),(4.86,.14,'C4E7CA'),(5.16,.15,gold)]:
        sphere('Bead',1.05,y,-.08,r,m)
    for i in range(49):
        a=i*2*pi/49
        curve('Tassel',[(1.05+(.09+.22*t)*cos(a)+.044*sin(5*t),5.26+t*3.12,.05+(.089+.17*t)*sin(a)) for t in [k/24 for k in range(25)]],.029,cord if i%3==0 else green)
    s.cyl('Knot',pt(1.05,5.41,0),.161,.29,gold,.018)
    for i,v in enumerate(d['values']):
        x=2.18+i*.859;top=2.078;h=v*.209
        assert 3.32<=h<7.09
        bind(s.cyl('Tube',pt(x,top+h/2,0),.411,h,reed,.026,n=64),i,v)
        s.cyl('Rim',pt(x,top+.132,0),.425,.246,gold,.009)
        sphere('Mouth',x,top+.035,-.262,.365,'31180C',.064,.202,32)
        ring('Lip',x,top+.035,-.485,.368,.015,sun,.067)
        for a in [top+h-.49,top+h-.16,top+.255]:
            s.cyl('Inlay',pt(x,a,0),.422,.04,gold,.005)
        s.cyl('Enamel',pt(x,top+h-.325,0),.417,.28,inlay)
        for j in [-1,0,1]:
            box('Lozenge',x+j*.215,top+h-.319,-.424,.135,.135,.014,gold,.004,pi/4)
        y=top+.86+.38*(h-.86)
        for w,l,m,z in [(.713,1.48,gold,-.444),(.657,1.428,mat('FFDA99',glow=.15),-.477)]:
            box('Inscription',x,y,z,w,l,.066,m,.032)
        label(x,y-.323,d['labels'][i],.314,'381B12',True)
        label(x,y+.298,f'{v:g}',.265,'381B12',True)
        box('Fine line',x,y,-.513,.38,.014,.008,'813809')
        box('Inlay',x,y,-.524,.066,.066,.007,'813809',a=pi/4)
    box('Bridge',5.185,2.612,-.46,6.95,.496,.142,inlay,.041)
    for h in [2.36,2.86]:box('Trim',5.185,h,-.53,6.99,.062,.1,gold,.016)
    for j in range(19):
        x=1.988+j*.355
        if j%2:box('Diamond',x,2.61,-.57,.185,.185,.056,sun,.01,pi/4)
        else:blossom(x,2.61,-.62,.151,gold)
    box('Border',5,9.63,-.4,10.3,.76,.16,mat('38120C',.25,.57))
    box('Stripe',5,9.257,-.5,10,.03,.035,gold)
    label(5,9.62,d['source'],.211,'FFE2A7')
