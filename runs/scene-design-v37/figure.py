"""Plot readout location using actual Blender object ID pixels."""
from gallery import *
import numpy as np
data=read(D/'centering.json')
img=Image.new('RGB',(1560,1190),'#f6f3ec')
draw=ImageDraw.Draw(img)
def label(x,y,text,size,col='#143536',a='mm'):
    draw.text((x,y),text,font=ImageFont.truetype(str(font),size),anchor=a,fill=col)
label(65,70,'更换部件后，读数点还在原位吗？',53,a='lm')
label(67,151,'虚线表示数据指定的高度，圆圈标出实际读数点。误差按满量程计算。',29,a='lm')
for j,title in enumerate(['三角风筝','观景轿厢','遥控探测器']):
    label(465+j*420,235,title,34)
for i,(tag,field,title,ink) in enumerate([('center-swap','box_error','外框居中','#ac462d'),('swap','anchor_error','读数点对齐','#097066')]):
    y=465+426*i
    label(144,y,title,32,ink)
    for j,k in enumerate(['kite','lift','reef']):
        x=465+420*j
        a=np.asarray(Image.open(D/k/(tag+'-id.png')))
        yy,xx=np.where((a==1)|(a==101))
        cy,cx=np.where(a==101)
        mid=lambda p:(int(p.min())+int(p.max())+1)/2
        target=data[k]['swap'][0]['target']
        left,top=round(mid(xx))-95,round(target)-95
        roi=a[top:top+190,left:left+190]
        art=np.full((190,190,3),255,np.uint8)
        art[roi==1]=[46,73,79];art[roi==101]=[239,165,56]
        img.paste(Image.fromarray(art).resize((380,380),Image.Resampling.NEAREST),(x-190,y-190))
        yy=y-190+2*(target-top)
        for u in range(x-186,x+180,20):
            draw.line((u,yy,u+12,yy),'#d19938',4)
        px=x-190+2*(mid(cx)-left);py=y-190+2*(mid(cy)-top)
        draw.ellipse((px-15,py-15,px+15,py+15),outline='#fff9ea',width=6)
        draw.ellipse((px-14,py-14,px+14,py+14),outline=ink,width=4)
        label(x,y+210,format(data[k]['swap'][0][field],'.4f')+'%',28,ink)
label(780,1160,'每题展示第一个类别的三维投影掩码局部。两行采用相同的部件、视角和数据。',23)
img.save(D/'anchors.jpg',quality=95,subsampling=0)
shutil.copyfile(D/'anchors.jpg',OUT/'v37-anchors.jpg')
