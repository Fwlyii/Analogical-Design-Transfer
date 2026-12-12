from kit import *
def draw(d):
    lights(.48,275,93,4)
    gold=mat('F3B755',.733,.266,.207)
    bronze=mat('835028',.76,.266,.08)
    ivory=texture('Parchment',['EDCF9F','F4DEB3','FFF7D6'],58,.73,0,.033,em=.17)
    red=mat('B20912',.38,.27,.088)
    black=mat('071D1A',.13,.39)
    jade=texture('Patina',['022119','0B503D','2A625B','75462D'],5,.37,.53,.14)
    gleam=mat('FFDE88',glow=2.15)
    box('Vault',5,5,1.68,10.16,10.17,.22,gradient('Glass roof',[(0,'BFDCE8'),(.6,'FFDB98'),(1,'9A592E')]))
    for i in range(10):
        ring('Roof',5,5.39,1.42,5.8-i*.375,.064,bronze)
        ring('Trim',5,5.39,1.35,5.85-i*.375,.025,gold)
    for j in range(39):
        x,y=pos(5,5.39,7,j*pi/19.5)
        stick('Pane',(5,5.39,1.28),(x,y,1.28),.022,black)
    box('Partition',5,5.7,.89,7.99,9.29,.135,black)
    for j in range(18):
        for i in range(16):
            box('Tile',1.252+.5*i,1.302+.50*j,.764,.495,.495,.124,jade,.022)
    for x in [.21,1.06,5,8.94,9.79]:
        box('Pillar',x,5,.55,.276,10.33,.37,jade,.05)
        for u in [-.115,0,.115]:
            box('Flute',x+u,5,.37,.026,10.33,.066,gold,.01)
        for y in [2.047,5.34,8.02]:
            box('Lamp',x,y,.21,.215,.65,.214,gleam,.065)
            for t in [-.32,.32]:
                box('Base',x,y+t,.18,.336,.103,.26,bronze,.02)
            for t in [-.097,.097]:box('Bar',x+t,y,.054,.019,.622,.022,gold)
    for i,t in enumerate(d['values']):
        assert int(t)==t and 0<=t<1440
        x=3.037+i%2*3.926;y=3.51+i//2*3.535
        for r,z,m in [(1.425,.46,bronze),(1.389,.355,gold),(1.337,.244,black),(1.307,.133,gold),(1.263,.018,ivory)]:
            disk('Case',x,y,z,r,.16,m,.032,128)
        ring('Bezel',x,y,-.086,1.196,.006,bronze)
        for n in range(60):
            a=n*pi/30
            box('Index',*pos(x,y,1.126,a),-.082,.033 if n%5==0 else .016,.114 if n%5==0 else .056,.022,black,.004,a)
            if n%5==0:label(*pos(x,y,.939,a),n//5 or 12,.218,'0D241D',True)
        ah=(t%720)*pi/360;am=t%60*pi/30
        hour=bind(box('Hour',*pos(x,y,.307,ah),-.162,.098,.614,.067,black,.019,ah),i,t,'hour')
        minute=bind(box('Minute',*pos(x,y,.396,am),-.249,.045,.792,.047,red,.012,am),i,t,'minute')
        minute.pass_index=i+11
        disk('Hub',x,y,-.286,.093,.15,gold,.019)
        disk('Ruby',x,y,-.377,.046,.044,red,.012)
        box('Trim',x,y+1.685,.196,3.355,.597,.22,gold,.091)
        box('Label',x,y+1.685,.087,3.282,.522,.188,black,.072)
        label(x-.705,y+1.689,d['labels'][i],.289,'FFE6AF',True)
        label(x+.622,y+1.681,f'{t//60:02d}:{t%60:02d}',.333,'FFCF82',True)
    for y in [9.13,9.223,9.856]:
        box('Skirt',5,y,.37,10.32,.054,.252,gold,.011)
    for w,h,z,m in [(7.686,1.253,.086,gold),(7.594,1.143,-.036,black)]:
        box('Sign',5,.867,z,w,h,.224,m,.079)
    label(5,.804,d['title'],.674,'FFDA89',True)
    box('Board',5,1.661,-.103,5.968,.513,.155,ivory,.055)
    label(5,1.656,d['sub'],.226,'162C26',True)
    box('Source',5,9.535,.24,6.26,.527,.15,black,.031)
    label(5,9.531,d['source'],.208,'FFE7B6')
    for x in [1.571,8.429]:
        for j in range(7):
            a=j*pi/6
            stick('Sun',(*pos(x,9.785,.07,a-pi/2),.06),(*pos(x,9.785,.458,a-pi/2),.06),.023,gold)
