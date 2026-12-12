from poster import *
def sheet(files,labels,width,path):
    margin=24
    cols=len(labels)
    h=int(width*0.096)
    page=Image.new('RGB',((margin+width)*cols+margin,(width+h+margin)*len(files)+margin),'#F4F2EB')
    d=ImageDraw.Draw(page)
    for j,row in enumerate(files):
        for i,item in enumerate(row):
            x=margin+i*(width+margin)
            y=margin+j*(width+h+margin)
            d.text((x,y+h*.27),labels[i],font=font(round(h*.42),True),fill='#113E3C',anchor='lm')
            im=Image.open(item).convert('RGB').resize((width,width),Image.Resampling.LANCZOS)
            page.paste(im,(x,y+h))
    page.save(path,quality=93,subsampling=0)
if __name__=='__main__':
    marks=['A.png','B.jpg','C.jpg','D.jpg','E.jpg']
    sheet([[ROOT/t/k for k in marks] for t in TOPICS],
        ['A   模型设计稿','B   文字 → 三维','C   设计稿 → 二维','D   设计稿 → 三维','E   三维修订稿'],490,ROOT/'comparison.jpg')
    sheet([[ROOT/t/'E.jpg' for t in TOPICS]],['01   食物用水','02   用电普及率','03   全球风电'],680,ROOT/'selected.jpg')
    sheet([[ROOT/t/k for k in ('E.jpg','half.jpg','rotate.jpg','zero.jpg')] for t in TOPICS],
        ['原数据','最大值减半','数值循环右移','全零'],430,ROOT/'edits.jpg')
