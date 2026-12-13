from kit import *
def draw(d):
    lights(.57,157,66,3.6,'FFF4E6')
    cream=mat('FFF0C0',glow=.21)
    gold=mat('F5B752',.24,.42,.24)
    dark=mat('06304A',rough=.8)
    box('Header',5,.82,.3,10.3,1.84,.26,texture('Paper',['032036','003453','074C5D'],48,.8,0,.34))
    label(5,.624,d['title'],.876,'FFECB5',True)
    label(5,1.316,d['sub'],.231,'FFE5B6')
    for a in [1.70,8.30]:box('Flourish',a,.662,-.05,1.236,.027,.03,gold)
    def edge(y):
        curve('Deckle',[(j/25,y+.029*sin(j*.097)+random.uniform(-.012,.012),-.75) for j in range(251)],.033,cream)
    for i,v in enumerate(d['values']):
        assert 360<=v<=2110
        y=1.645+2.627*i
        edge(y)
        road=y+1.292
        sea=road+.406
        x1=5-v/500;x2=5+v/500
        sky=gradient('Sky'+str(i),[(0,['3780AB','FF8163','3487B3'][i]),(1,['FFE5B5','FFE9B9','D4F8F6'][i])])
        box('Sky',5,y+.86,2.77,10.2,1.82,.15,sky)
        water=texture('Water'+str(i),['0A3E57','08677F','269DAF'],6,.56,.06,.17,5,(1,1,8),.15)
        box('Sea',5,sea+.472,2.69,10.2,.994,.128,water)
        for j in range(38):
            x=random.uniform(0,10)
            box('Reflections',x,sea+random.uniform(.01,.93),1.62,random.uniform(.046,.559),.013,.021,mat(random.choice(['80B9BE','07627A','5EA8B7'])))
        for j in range(7):
            x0=random.uniform(-.3,10.3);b=y+random.uniform(.196,.675)
            for u in range(4):
                sphere('Cloud',x0+u*.131,b-.055*sin(u),2.285,.205,cream,.042+.032*sin(u),.032,16)
        if i:
            for j,c in enumerate((['8F7683','656576','344B54'] if i==1 else ['6B9CAE','397797','1D5978'])):
                pts=[]
                for a in range(102):
                    x=a*.1-.045
                    h=.62+.25*sin(x*1.6+i+.45*j)+random.uniform(-.075,.075)-j*.15
                    if i==2 and j==0:h=max(h,1.51-abs(x-5.39)*.561)
                    pts.append((x,sea-h))
                panel('Hills',pts+[(10.06,sea),(-.05,sea)],2.2-j*.16,.06,c,.003)
            if i==2:
                panel('Snowcap',[(4.68,y+.588),(5.39,y+.191),(6.1,y+.587),(5.51,y+.424),(5.59,y+.553),(5.26,y+.394),(5.15,y+.526),(5.12,y+.419)],2.164,.022,cream,.002)
        for j in range(48 if not i else 10):
            x=random.uniform(.03,9.97)
            if i:x=x*.154 if j%2 else 10-x*.165
            h=random.uniform(.34,1.38)*([.74,.70,.35][i])
            if i==0 and x1-.39 < x < x2+.39:h*=.32
            w=random.uniform(.108,.344)
            c=random.choice(['6A8191','F3AB6F','577284','E9BE8A','A87861'])
            box('City',x,sea-h/2,1.65-.012*j,w,h,.13,c,.015)
            for m in range(int(h/.091)):
                box('Window',x,sea-.046-.09*m,1.574-.012*j,w*.54,.024,.018,random.choice([dark,cream]))
        steel=mat(['8B411C','C82209','F9E1AB'][i],.21,.48,.16)
        deck=box('Road'+str(i),5,road,.20,10.3,.12,.281,steel,.012)
        box('Front girder',5,road,-.05,10.26,.075,.242,steel,.009)
        box('Trim',5,road-.053,.053,10.26,.021,.03,cream)
        for side,x in enumerate([x1,x2]):
            tower=bind(box('Tower'+str(i)+str(side),x,road-.319,.09,.249 if not i else .158,1.506,.334,steel,.012),i,v,'tower')
            box('Saddle',x,road-.995,-.116,.19,.074,.186,steel)
            box('Pier',x,sea-.047,-.002,.346,.143,.472,cream,.016)
            for m in range(3):
                box('Aperture',x,road-.186-m*.311,-.087,.123 if not i else .071,.206,.028,'352C2B',.013)
            if not i:box('Stone',x,road-1.001,-.025,.374,.073,.373,steel,.012)
        def height(x):
            if x1<=x<=x2:return road-.164-.831*((x-5)/(x2-5))**2
            t=max(0,1-abs(abs(x-5)-(x2-5))/min(x1,2.523))
            return road-.074-.921*t*t
        for j,(left,right) in enumerate([(0,x1),(x1,x2),(x2,10)]):
            n=max(4,round((right-left)/.157))
            path=[(x,height(x),-.136) for x in [left+(right-left)*t/(n*3) for t in range(n*3+1)]]
            curve('Cable'+str(i)+str(j),path,.023,steel)
            for m in range(1,n):
                x=left+(right-left)*m/n
                if height(x)<road-.087:
                    ob=stick('Hanger',(x,height(x),-.136),(x,road,-.136),.0094,steel)
                    ob['cable']='Cable'+str(i)+str(j);ob['point']=3*m
                    ob['road']=road
        for x in [1.229,8.87]:
            b=sea+.39+random.uniform(-.081,.164)
            panel('Boat',[(x-.239,b),(x+.24,b),(x+.16,b+.064),(x-.159,b+.064)],-.307,.061,'351A18')
            stick('Mast',(x,b,-.318),(x,b-.346,-.318),.009,dark)
            panel('Sail',[(x,b-.345),(x-.176,b-.019),(x,b-.022)],-.33,.022,cream,.005)
            panel('Sail',[(x+.018,b-.245),(x+.154,b-.029),(x+.018,b-.03)],-.33,.022,'F39D52',.004)
        for h,w,z,m in [(.55,4.38,-.231,gold),(.499,4.31,-.32,cream)]:
            box('Plate',5,y+2.182,z,w,h,.102,m,.047)
        label(4.144,y+2.182,d['labels'][i],.265,'312A23',True)
        label(6.046,y+2.182,f'{v} 米',.342,'421F0E',True)
    edge(9.525)
    box('Footer',5,9.833,-.08,10,.608,.16,dark)
    label(5,9.76,d['source']+'   ·   仅主跨同比例，背景为示意',.159,'FFE6BB')
