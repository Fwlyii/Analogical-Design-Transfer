"""Reusable orthographic assets, locally centred at (5,5). No external image textures."""
from prepare import *
import kit as g
from kit import *
from math import exp
def start(size=420):
    s.reset(size,8)
    s.camera(z=5,width=2.32)
    bpy.context.preferences.filepaths.save_version=0
    lights(.49,245,58,3.45,'FFF2E2')
    s.light((3,3,7),240,2.68,'FFDAAC',target=(0,0,5))
    s.scene.cycles.max_bounces=3
def create(model,i=0):
    random.seed(431+i)
    g.balls.clear()
    gold=mat('E7AA4F',.64,.32,.15)
    iv=mat('FFEBC4',.05,.42,.13)
    ink=mat('101D2B',.24,.4)
    if model in ['mac','sandwich']:
        colors=[['B82951','F96189','FFA0AF'],['527622','93BF4C','DEE890'],['F29417','FECF33','FFF385']]
        seq=colors[i%3]
        m=texture('Sugar'+str(i),seq,33,.78,0,.52,3,em=.065)
        for sign in [-1,1]:
            if model=='mac':
                # Flat contact end, gently curved outer wall.
                s.cyl('Biscuit',pt(5,5+.23*sign,0),.988,.30,m,.133,n=72)
                for j in range(38):
                    x=1.052*(j/19-1)
                    if abs(x)>.97:continue
                    sphere('Crumb',5+x,5+.142*sign,-sqrt(max(0,.928-x*x)),random.uniform(.027,.058),m,random.uniform(.028,.052),.053,N=10)
            else:box('Cake',5,5+sign*.244,0,1.874,.272,1.372,m,.051)
        if model=='mac':s.cyl('Cream',pt(5,5,0),.931,.197,iv,.072)
        else:
            box('Filling',5,5,0,1.814,.243,1.297,iv,.04)
            box('Jam',5,5,-.01,1.831,.078,1.34,seq[0],.014)
    elif model in ['book','tome']:
        m=mat(['A43923','1A6761','315080','97632B'][i%4],.09,.52)
        box('Spine',5,5,0,1.98,.45,1.272,m,.098)
        for sign in [-1,1]:
            box('Cover',5,5+sign*.202,-.04,2,.056,1.324,m,.017)
            for a in [.74,.82]:
                box('Foil',5+sign*a,5,-.638,.027,.34,.02,gold,.006)
            box('Rule',5,5+.133*sign,-.649,1.33,.014,.017,gold)
        if model=='book':
            box('Stamp',5,5,-.645,.15,.15,.028,gold,.009,pi/4)
            for x in [-.36,.36]:box('Stamp',5+x,5,-.65,.365,.021,.034,gold)
        else:
            for j in range(8):
                x=4.412+j*.159
                box('Stitch',x,5,-.668,.034,.147,.045,iv,.008,(-1)**j*.61)
    elif model in ['bamboo','basket']:
        a=model=='bamboo'
        m=texture('Woven',['92401F','CD8344','EFBD70'] if a else ['6E160C','9D3114','D67832'],3,.77,0,.135,4,(1,1,17))
        s.cyl('Basket',pt(5,5,0),.971,.62,m,.032,n=64)
        for q in [-.25,.25]:s.cyl('Band',pt(5,5+q,0),1,.091,m if a else gold,.018,n=72)
        for j in [-1,1]:
            box('Braid',5+.48*j,5,-.855,.113,.351,.051,iv if a else ink,.012)
            for u in [-.114,0,.114]:box('Weave',5+.48*j,5+u,-.893,.119,.026,.04,'A0522F',a=.26)
        disk('Mark',5,5,-.98,.141,.054,'9D2D19' if a else gold,.009,32)
        box('Stamp',5,5,-1.018,.112,.112,.024,iv,.011,.785)
    elif model in ['fruit','wedges']:
        rind,center,tint=[('528328','94BF19','D9EE69'),('E56A04','F99B08','FFD837'),('ECAA38','EB423C','FF8365')][i%3]
        enamel=model=='wedges'
        disk('Rind',5,5,0,1,.28,mat(rind,.22 if enamel else 0,.4),.018,128)
        disk('Pith',5,5,-.15,.928,.082,gold if enamel else iv,.015,108)
        m=texture('Pulp'+str(i),[center,tint,center,tint],21,.35,.43 if enamel else .02,.1 if enamel else .67,4,em=.15)
        for j in range(10):
            t=j*pi/5
            poly=[pos(5,5,.097,t+.282)]+[pos(5,5,.852,t+.025+n*.578/13) for n in range(14)]
            panel('Segment',poly,-.226,.056,m,.015)
            for n in range(4):
                a=t+.106+.12*n
                stick('Fibre',(*pos(5,5,.204,a),-.23),(*pos(5,5,.782,a),-.23),.006,mat(tint,glow=.3))
            if j%3==i%3:
                ob=sphere('Seed',*pos(5,5,.406,t+.25),-.245,.031,iv,.071,.027,N=14)
                ob.rotation_euler.y=t+.25
    elif model in ['coin','ring']:
        money=mat(['C5703E','B9B7AB','C8C9CB','CAC8B9'][i%4],.75,.25,.106)
        disk('Medallion',5,5,0,1,.118,money,.016,144)
        for r in [.78,.911,.978]:ring('Rim',5,5,-.063,r,.016,money)
        for j in range(48):
            t=TAU*j/48
            sphere('Pearl',*pos(5,5,.849,t),-.073,.023,money,N=8)
        for j in range(10 if model=='coin' else 16):
            a=j*TAU/(10 if model=='coin' else 16)
            b=sphere('Mint',*pos(5,5,.498,a),-.076,.076,money,.21,.057,N=14);b.rotation_euler.y=a
        if model=='coin':
            panel('Star',[pos(5,5,.388 if j%2==0 else .172,j*pi/5) for j in range(10)],-.142,.094,money)
        else:
            disk('Recess',5,5,-.081,.247,.068,ink)
            ring('Rim',5,5,-.11,.256,.018,gold)
    elif model in ['lp','disc']:
        base=mat('091225' if model=='lp' else ['A33210','005C67','64235E'][i%3],.365,.31)
        disk('Vinyl',5,5,0,1,.078,base,.01,144)
        for j in range(34):
            ring('Groove',5,5,-.04,.349+.01876*j,.006,base)
        disk('Label',5,5,-.069,.335,.057,['F86438','F6B120','38929B'][i%3],.01,80)
        for y,w in [(-.17,.34),(-.123,.46),(.132,.35),(.177,.279)]:box('Printed',5,5+y,-.1,w,.02,.008,iv)
        disk('Hole',5,5,-.11,.056,.05,ink)
    elif model in ['ray','needle','wave','pearl','arrow','plume']:
        colors={'ray':['CD630D','FFB51B','FFE58C'],'needle':['BB5120','FF9827','FDEBAA'],'wave':['02577B','0096AD','82E5C4'],'pearl':['152C63','6560B2','D0EDFF'],'arrow':['036665','349B91','DFCB81'],'plume':['9B530E','DC974A','FFE599']}[model]
        m=texture('Flute',colors,3,.36,.286,.18,4,(4,1,.41),.17)
        point=model in ['needle','arrow','plume']
        def p(t,u):
            w=sin(pi*t)**(.75 if point else .54)*(.55+.96*t)
            if model=='arrow':w=.244 if t<.652 else (1-t)*2.83
            if model=='needle':w=1-abs(1-2*t)
            return 5+u*w,6-2*t,-(.165+.062*cos(u*5*pi)+.11*(1-abs(u)))*sin(t*pi)
        rows=38;cols=18
        v=[pt(*p(j/rows,2*u/cols-1)) for j in range(rows+1) for u in range(cols+1)]
        faces=[(j,j+1,j+cols+2,j+cols+1) for j in range(rows*(cols+1)) if j%(cols+1)<cols]
        ob=s.mesh('Blade',v,faces,m)
        ob.modifiers.new('Vellum','SOLIDIFY').thickness=.012
        for u in [0,-.829,.829]:
            curve('Ridge',[(x,y,z-.013) for x,y,z in [p(j/38,u) for j in range(39)]],.013,iv if u==0 else m)
        if model in ['pearl','wave']:
            for t,u in [(.62,.358),(.49,-.293)]:
                x,y,z=p(t,u);sphere('Drop',x,y,z-.033,.076,mat('95D7EF',.33,.096,.22),.045,.069,N=18)
    elif model in ['kite','bow']:
        off=-.19 if model=='kite' else -.34
        m=mat(['CE3420','145088','FFAB15','328756'][i%4],.18,.39,.138)
        hh=.81 if model=='kite' else .66
        for j in range(4):
            ext=[(5,5+off-hh),(5.92,5+off),(5,5+off+hh),(4.08,5+off)]
            if model=='bow':ext[1]=(5.97,5+off+.46);ext[3]=(4.03,5+off+.46)
            s.mesh('Silk',[pt(x,y,0) for x,y in (ext[j],ext[(j+1)%4])]+[pt(5,5+off,-.22)],[(0,1,2)],m if j%2==0 else iv)
            stick('Spar',(*ext[j],-.015),(*ext[(j+1)%4],-.015),.021,gold)
        curve('Ribbon',[(5+.1*sin(t*.33),5+off+hh+(1-off-hh)*t/27,0) for t in range(28)],.027,m)
        disk('Anchor',5,5+off,-.266,.09,.079,gold)
    elif model in ['lift','cage']:
        off=.16 if model=='lift' else .28
        hh=1-off; w=.749 if model=='lift' else .96
        box('Cab',5,5+off,0,w*2,hh*2,.8,'164643' if model=='lift' else '752E26',.115)
        for p in [-1,1]:
            box('Door',5+p*w*.394,5+off,-.407,w*.711,hh*1.58,.056,gold,.028)
            box('Window',5+p*w*.394,5+off-.184,-.448,w*.533,hh*.624,.035,'214053')
            stick('Suspension',(5,4,0),(5+.511*p,5+off-hh,0),.039,gold)
        disk('Anchor',5,5+off,-.518,.091,.081,iv)
    elif model in ['dive','rov']:
        from assets import sub
        sub(i,model=='rov')
    else:raise ValueError(model)
TAU=pi*2
def variants(s):
    return len(s['labels']) if s['family']!='radial' and s['id'] not in ['steam','lift','reef'] else 1
if __name__=='__main__':
    folder=D/'assets';folder.mkdir(exist_ok=True)
    for k,t in read(D/'manifest.json').items():
        if len(sys.argv)>1 and k not in sys.argv[1:]:continue
        for m in t['asset']:
            for i in range(variants(t)):
                start()
                create(m,i)
                s.render(folder/f'{m}{i}.png')
