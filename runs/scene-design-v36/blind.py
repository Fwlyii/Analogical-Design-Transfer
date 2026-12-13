from prepare import *
from bundle import url
src={}
out=OUT
for k in read(D/'settings.json'):
    f=D/k
    prev=D.parent/'scene-design-v34'/k
    p=prev if prev.exists() else f
    src[k]={'mix':url(f/'base.png'),'draft':url(p/'design.png'),'flat':url(f/'flat.jpg'),'plain':url(f/'plain.jpg')}
    if prev.exists():src[k]['full']=url(prev/'base-poster.jpg')
template=(D/'ratings.html').read_text('utf8')
(out/'v36-ratings.html').write_bytes(template.replace('/*DATA*/null',json.dumps(src)).encode())
