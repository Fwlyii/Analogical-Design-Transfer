"""Render labels as a separate editable SVG and check the flattened RGB output."""
from pathlib import Path
import json,numpy as np
from PIL import Image,ImageDraw,ImageFont
from html import escape
from feedback import measure
D=Path(__file__).resolve().parent
R=D.parents[1]
SERIF=R/'runs/scene-design-v31/resources/NotoSerifCJKsc-Bold.otf'
SANS=R/'archive/2026-10-prototype/experiments/analogy-transfer/assets/fonts/NotoSansCJKsc-Regular.otf'
def get(file):return json.loads((D/(file+'.json')).read_text('utf8'))
def render(name):
    data=get('input')
    rows=get(name)['rows']
    im=Image.open(D/(name+'.png')).convert('RGB')
    assert im.size==(1440,1440)
    draw=ImageDraw.Draw(im)
    svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1440 1440">']
    def text(x,y,t,size,c='#F5F6EF',bold=False):
        f=ImageFont.truetype(str(SERIF if bold else SANS),size)
        l,b,r,u=draw.textbbox((0,0),t,font=f,anchor='ms')
        y=round(y-(b+u)/2)
        draw.text((x,y),t,fill=c,font=f,anchor='ms')
        svg.append(f'<text x="{x}" y="{y}" text-anchor="middle" fill="{c}" font-family="{f.getname()[0]}" font-size="{size}" font-weight="{700 if bold else 400}">{escape(t)}</text>')
        return r-l
    def rect(x,y,w,h,color):
        draw.rectangle((x,y,x+w-1,y+h-1),fill=color)
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}"/>')
    text(720,88,data['title'],103,bold=True)
    text(720,192,data['metric']+'（%）' if name=='base' else '换数测试 · 模拟占比（%）',42,'#DCE7ED')
    for x,t,c in [(446,'可再生能源','#1BD5DB'),(776,'其他来源','#DAE6EA')]:
        rect(x,242,25,25,c)
        text(x+140,254,t,29)
    for r in rows:
        x,y=round(r['x']*1440),round(r['plate']*1440)
        assert text(x,y-25,r['label'],31 if len(r['label'])<=3 else 24,'#0A1A26',True)<142
        assert text(x,y+23,f"{r['value']:g}",43,'#07151F',True)<142
    foot='Ember  /  Our World in Data     ·     '+data['context'] if name=='base' else '仅供验证编辑功能，数值为模拟数据'
    text(720,1403,foot,26,'#C8D6DA')
    svg.append('</svg>')
    (D/(name+'-type.svg')).write_text('\n'.join(svg),'utf8',newline='\n')
    path=D/(name+'-poster.png')
    im.save(path)
    a=np.asarray(Image.open(path),dtype=float)
    errors=[]
    for r in rows:
        x=round(r['x']*1440)
        lo,hi=round(r['top']*1440),round(r['bottom']*1440)
        region=a[lo:hi,x-15:x+15].mean(1)
        positive=(region[:,1]-region[:,0]>65)&(region[:,2]-region[:,0]>65)
        read=100*float(np.mean(positive))
        errors.append(dict(label=r['label'],target=r['value'],estimated=round(read,4),error_pp=round(abs(read-r['value']),4),transitions=int(np.count_nonzero(np.diff(positive)))))
    return dict(plate_clip=measure(name),rgb=errors,mae_pp=round(float(np.mean([e['error_pp'] for e in errors])),4),
        max_geometry_error_pp=max(abs(r['geometry_percent']-r['value']) for r in rows))
if __name__=='__main__':
    report={k:render(k) for k in ('base','swap')}
    (D/'checks.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n','utf8',newline='\n')
    for k,v in report.items():
        print(k,v)
        assert max(v['plate_clip'])<get('feedback')['limit']
        assert v['max_geometry_error_pp']<.001
        assert all(x['error_pp']<.35 and x['transitions']<=1 for x in v['rgb'])
    assert [x['target'] for x in report['base']['rgb']]==[x['value'] for x in get('input')['rows']]
    assert [x['target'] for x in report['swap']['rgb']]==[0,100,2.2,99,50,25]
