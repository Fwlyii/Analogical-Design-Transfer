from kit import *
def draw(d):
    lights(.59,255,79,3.2,'FFEDD1')
    orange=mat('DE4C26',.35,.46)
    steel=mat('123147',.54,.33)
    ink=mat('03182D',.32,.36)
    pale=mat('FFF0C7',glow=.23)
    glow=mat('FFAE47',glow=2)
    sky=gradient('Dawn',[(0,'5D3B5B'),(.32,'C15F56'),(.69,'FE985D'),(1,'FFE390')])
    box('Sky',5,2.353,3.57,10.23,4.97,.11,sky)
    disk('Sun',3.335,2.955,2.54,.344,.05,mat('FFFDA7',glow=2.7))
    for j in range(42):
        x=random.uniform(0,10);y=random.uniform(2.4,4.21)
        sphere('Cloud',x,y,2.64,.49,mat(random.choice(['FFCB91','FFF1C6']),alpha=.216),.043,.083,N=16)
    for j in range(37):
        x=random.uniform(0,10)
        h=random.uniform(.163,1.10)
        box('Port',x,4.87-h/2,2.028,.23,h,.082,random.choice(['814C43','B8644D','473349']))
        for a in range(4):box('Light',x,4.86-h+.071+a*.123,1.97,.043,.026,.025,glow)
    for x,y,w in [(.237,3.04,.93),(4.515,3.01,.71),(7.12,2.605,1.085),(9.563,2.299,1.15)]:
        for side in (-1,1):
            stick('Leg',(x+side*.39,4.8,1.82),(x,y-.04,1.82),.052,orange)
            stick('Brace',(x,y-.435,1.82),(x+side*w,y+.183,1.82),.019,'573347')
            stick('Stay',(x,y-.435,1.82),(x+side*w*.615,y+.183,1.82),.012,'573347')
        box('Beam',x,y+.17,1.823,w*2,.075,.126,orange)
        box('Head',x,y-.139,1.823,.119,.639,.186,orange)
        box('Gondola',x-.608,y+.249,1.796,.329,.168,.172,steel)
        sphere('Beacon',x,y-.493,1.823,.034,glow,N=12)
    for x,y in [(.77,1.436),(8.993,.776),(.324,1.049)]:
        curve('Tern',[(x+.23*t,y-.093*sin(abs(t)*pi*.7),1) for t in [j/10 for j in range(-10,11)]],.015,pale)
    box('Water',5,7.431,1.63,10.18,5.31,.12,texture('Ripples',['013143','036474','208985','FFC585'],7,.46,.15,.306,6,(1,1,11)))
    for j in range(344):
        x=random.uniform(0,10);y=random.uniform(4.86,10.04)
        h=random.uniform(.004,.032)
        box('Glitter',x,y,1.31,random.uniform(.017,.301),h,.013,random.choice([pale,glow]) if abs(x-3.37)<.485 else random.choice(['085269','7CB6AE','037980']))
    label(5,.723,d['title'],.855,'FFDD83',True)
    box('Scale',5,1.639,.45,8.037,.463,.085,pale,.04)
    label(5,1.637,d['sub'],.223,'451F13',True)
    colors=['E34B28','EFEAD7','026E94','FFAB0B','12877D','B7191A','24437F']
    for i,value in enumerate(d['values']):
        assert 0<=value<=50
        x=1.774+3.226*i
        y=5.59
        units=int(value+.5)
        cabin=3.05+(.196 if i else 0)+(.35 if i==2 else 0)
        box('Cabin block',x,(cabin+y)/2,.898,1.57,y-cabin,.358,pale,.035)
        box('Cabin',x,cabin+.029,.717,1.952,.243,.322,'F3DAB7',.033)
        box('Roof',x,cabin-.091,.672,2.062,.051,.39,steel,.01)
        for k in range(-5,6):
            box('Window',x+k*.16,cabin+.006,.534,.13,.114,.08,ink)
        stick('Aerial',(x,cabin-.07,.763),(x,cabin-.828,.763),.013,steel)
        for j in range(3):
            box('Radar',x,cabin-.227-j*.212,.72,.62-j*.15,.033,.041,pale)
        sphere('Beacon',x,cabin-.826,.751,.032,glow,N=12)
        for row in range(6):
            ty=cabin+.35+row*.32
            if ty>y-.077:break
            box('Railing',x,ty+.101,.437,1.6,.025,.05,'976A44')
            for j in range(-3,4):
                box('Porthole',x+j*.213,ty,.441,.097,.094,.09,steel,.014)
        for j in [-1,1]:
            stick('Bow line',(x+j*1.1,5.88,-.83),(x+j*1.257,6.47,-.83),.016,'D9A563')
            ring('Fairlead',x+j*1.183,5.95,-.856,.054,.014,pale,N=24)
        deck=box('Deck'+str(i),x,y+.044,0,3.013,.088,.842,'F8DC98',.01)
        for j in range(units):
            row,col=divmod(j,10)
            dx=x+(col-4.5)*.288
            dy=y-.16-row*.32
            tone=colors[(col*4+row*3+i+(j//7))%7]
            n=f'Container_{i}_{row}_{col}'
            m=mat(tone,.22,.468,.058)
            ob=bind(box(n,dx,dy,0,.27,.32,.692,m,.012),i,value,'container')
            ob['support']='Deck'+str(i) if row==0 else f'Container_{i}_{row-1}_{col}'
            for u in range(-2,3):
                f=box('Rib',dx+u*.047,dy,-.355,.024,.246,.026,mat(tone,.71,.38),.005)
                f.pass_index=i+1
            for delta in [-.131,.131]:
                f=box('Lock',dx,dy+delta,-.351,.229,.014,.025,steel,.004)
                f.pass_index=i+1
        def hull(z1,z2,u,b,m):
            V=[pt(x+side*w,yy,z) for yy,w in [(z1,u),(z2,b)] for side,z in [(-1,-.36),(0,-.868),(1,-.36),(1,.43),(-1,.43)]]
            return s.mesh('Bow',V,[(0,1,2,3,4),(9,8,7,6,5)]+[(a,a+5,(a+1)%5+5,(a+1)%5) for a in range(5)],m,.012)
        hull(y+.085,6.764,1.536,1.159,ink)
        hull(6.76,7.016,1.159,1.028,orange)
        for side in [-1,1]:
            for n in range(3):
                disk('Port',x+side*(1.04-.151*n),6.45,-.705,.037,.04,pale)
        label(x,6.116,d['labels'][i],.305,'FFF2CB',True)
        for n in range(36):
            dx=random.uniform(-1.21,1.21)
            sphere('Foam',x+dx,7-.098*abs(dx)+random.uniform(0,.112),-.577,.099,random.choice([pale,'75C9BF','4F9389']),.025,.038,N=12)
        box('Value frame',x,8.259,-.406,2.80,1.742,.146,'E39E42',.072)
        box('Plate',x,8.259,-.494,2.719,1.66,.132,pale,.065)
        label(x,7.911,f'{value:.3f}',.499,'801C12',True)
        label(x,8.385,'百万标准箱',.212,'412522')
        box('Count',x,8.825,-.605,2.214,.381,.066,steel,.022)
        label(x,8.821,str(units)+' 个模型箱',.199,'FFF1D1',True)
    box('Foot',5,9.627,-.27,10.35,.767,.17,ink)
    label(5,9.626,d['source']+'  ·  箱数按百万标准箱四舍五入',.172,'FFEDD0')
