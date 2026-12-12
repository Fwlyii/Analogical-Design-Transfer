from poster import R,D,SANS,SERIF,get,Image,ImageDraw,ImageFont
trace=get('trace')
images=[(R/trace['selected']['image'],'01   历史生图稿','v11  ·  参考库组第一名方案'),
        (D/'base-poster.png','02   代码重建','v33  ·  三维场景与独立文字层'),
        (D/'swap-poster.png','03   修改数据','同一程序  ·  模拟值含 0% 和 100%')]
sheet=Image.new('RGB',(1992,814),'#F2F1EB')
d=ImageDraw.Draw(sheet)
for i,(path,title,caption) in enumerate(images):
    x=30+i*652
    d.text((x,20),title,fill='#102938',font=ImageFont.truetype(str(SERIF),36),anchor='lt')
    d.text((x,75),caption,fill='#3B6265',font=ImageFont.truetype(str(SANS),23),anchor='lt')
    src=Image.open(path).convert('RGB')
    w,h=src.size
    factor=min(628/w,680/h)
    img=src.resize((round(w*factor),round(h*factor)),Image.Resampling.LANCZOS)
    sheet.paste(img,(x+(628-img.width)//2,116+(680-img.height)//2))
sheet.save(D/'comparison.jpg',quality=94,subsampling=0)
