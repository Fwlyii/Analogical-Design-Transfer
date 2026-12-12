from prepare import *
from poster import *
from PIL import ImageOps
tasks=read(D/'tasks.json')
links=read(D/'lineage.json')['cases']
def contact(output,rows,width,headers=None):
    pad=round(width*.026)
    top=round(width*.124) if headers else 0
    canvas=Image.new('RGB',((pad+width)*len(rows[0])+pad,top+(pad+width)*len(rows)+pad),'#f5f1e9')
    if headers:
        draw=ImageDraw.Draw(canvas)
        for i,item in enumerate(headers):
            draw.text((pad+i*(pad+width),pad),item,fill='#153035',font=ImageFont.truetype(str(serif),round(width*.05)),anchor='lt')
    for j,row in enumerate(rows):
        for i,p in enumerate(row):
            img=Image.open(p).convert('RGB')
            canvas.paste(ImageOps.contain(img,(width,width),Image.Resampling.LANCZOS),(pad+i*(pad+width),pad+top+j*(pad+width)))
    canvas.save(D/output,quality=95,subsampling=0)
order=['moons','deep','flute','rain','tennis','clocks']
pics=[D/k/'base-poster.jpg' for k in order]
for j in range(3):
    contact('pair'+str(j+1)+'.jpg',[pics[2*j:2*j+2]],1040)
contact('six.jpg',[pics[:3],pics[3:]],810)
for group in range(2):
    contact('compare'+str(group+1)+'.jpg',[[D/k/name for name in ['design.png','base-poster.jpg','edit-poster.jpg']] for k in order[group*3:group*3+3]],625,['01   生图设计稿','02   三维代码成图','03   模拟换数'])
content=['''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>v34 · 六个场景</title>
<style>*{box-sizing:border-box}body{color:#193436;background:#f5f1e9;max-width:1540px;margin:0 auto;padding:2.3vw;font:16px/1.6 system-ui,sans-serif}h1,h2{font-family:serif;margin:.2em 0}h1{font-size:clamp(32px,4.3vw,65px)}h2{font-size:27px}a{color:#116063;text-underline-offset:4px}header{padding-bottom:20px}nav{display:flex;gap:18px;flex-wrap:wrap}section{border-top:1px solid #a8aea1;padding:24px 0}article{display:grid;grid-template-columns:repeat(3,1fr);gap:1.2vw}figure{margin:0}img{display:block;width:100%;margin:6px 0 10px}figcaption{font-size:14px}small{color:#596659}p{margin:.4rem 0 1rem}details{margin-top:10px}summary{cursor:pointer}@media(max-width:740px){article{grid-template-columns:1fr}body{padding:18px}}</style>
<header><small>ANALOGICAL DESIGN TRANSFER　 /　 EXPERIMENT 34</small><h1>六个场景，六种读法</h1><p>按从左到右的顺序查看生图模型的提案、程序重建和换数据后的效果。点击画面打开原图。设计稿中的数字和比例可能出错，请以中间的重建版为准。</p><nav>''']
for k in order:content.append(f'<a href="#{k}">{tasks[k]["title"]}</a>')
content.append('</nav></header>')
for j,k in enumerate(order):
    a=tasks[k];r=links[k]
    content.append(f'<section id="{k}"><small>0{j+1} / 06　·　{a["pattern"]}</small><h2>{a["title"]}</h2><p>{a["map"]}</p><article>')
    for name,caption in [('design.png','生图设计稿'),('base-poster.jpg','三维重建 · 原值'),('edit-poster.jpg','三维重建 · 模拟换数')]:
        content.append(f'<figure><figcaption>{caption}</figcaption><a href="{k}/{name}"><img src="{k}/{name}" alt="{caption}"></a></figure>')
    content.append(f'</article><nav><a href="{k}/scene.blend">Blender 三维场景</a><a href="{k}/base-type.svg">文字 SVG</a><a href="{k}/input.json">原始输入</a><a href="{a["url"]}">数据或公式来源</a></nav><details><summary>追溯参考库和设计取舍</summary><p>{a["alt"]}</p>')
    for card in r['cards']:content.append(f'<p>{card["id"]}　{card["subject"]}<br>{card["transferable_rule"]}</p>')
    content.append('</details></section>')
(D/'index.html').write_text('\n'.join(content+['</html>']),encoding='utf8',newline='\n')

contact('edits.jpg',[[D/k/'edit-poster.jpg' for k in group] for group in [order[:3],order[3:]]],630)
