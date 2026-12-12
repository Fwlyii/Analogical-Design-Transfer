from prepare import D,R,read,save
from PIL import Image,ImageFont,ImageDraw
from html import escape
import sys
serif=R/'runs/scene-design-v31/resources/NotoSerifCJKsc-Bold.otf'
sans=R/'archive/2026-10-prototype/experiments/analogy-transfer/assets/fonts/NotoSansCJKsc-Regular.otf'
def paint(k,mode):
    f=D/k
    data=read(f/(mode+'.json'))
    raw=Image.open(f/(mode+'.png')).convert('RGB')
    w=raw.width
    size=w*2
    page=Image.new('RGBA',(size,size))
    draw=ImageDraw.Draw(page)
    svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1440 1440">']
    bounds=[]
    for x,y,msg,h,c,b in data['text']:
        ft=ImageFont.truetype(str(serif if b else sans),round(size*h/10))
        xx=round(x*size/10);yy=round(y*size/10)
        l,t,r,u=draw.textbbox((0,0),msg,font=ft,anchor='ms')
        yy-=round((t+u)/2)
        bounds.append((xx+l,yy+t,xx+r,yy+u,msg))
        if b and c[0] in 'FED':
            draw.text((xx,yy+max(1,size//640)),msg,font=ft,anchor='ms',fill=(13,12,13,132))
        draw.text((xx,yy),msg,font=ft,anchor='ms',fill='#'+c)
        svg.append(f'<text x="{xx*1440/size:.2f}" y="{yy*1440/size:.2f}" font-family="{ft.getname()[0]}" font-size="{h*144:.2f}" text-anchor="middle" font-weight="{700 if b else 400}" fill="#{c}">{escape(msg)}</text>')
    (f/(mode+'-type.svg')).write_text('\n'.join(svg+['</svg>']),'utf8',newline='\n')
    errors=[]
    for i,(l,t,r,u,m) in enumerate(bounds):
        if min(l,t)<0 or max(r,u)>size:errors.append([m,'edge'])
        for a,b,c,d,n in bounds[:i]:
            if max(l,a)<min(r,c) and max(t,b)<min(u,d):errors.append([m,n])
    print(k,mode,'text bbox',errors)
    page=page.resize(raw.size,Image.Resampling.LANCZOS)
    raw.paste(page,(0,0),page)
    raw.save(f/(mode+'-poster.jpg'),quality=96,subsampling=0)
    return errors
if __name__=='__main__':
    for k in sys.argv[1:] or read(D/'tasks.json'):
        for mode in ['base','proof','edit']:
            if (D/k/(mode+'.png')).exists():paint(k,mode)
