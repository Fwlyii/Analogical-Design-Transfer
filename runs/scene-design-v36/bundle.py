from prepare import *
import base64
from fontTools import subset
from fontTools.ttLib import TTFont
from io import BytesIO
def url(p):
    t='png' if p.suffix=='.png' else 'jpeg'
    return 'data:image/'+t+';base64,'+base64.b64encode(p.read_bytes()).decode()
def make():
    data={'scenes':{},'assets':{p.stem:url(p) for p in sorted((D/'assets').glob('*.png'))}}
    chars=''.join(chr(i) for i in range(32,127))+'　· （）。，：、—–%模拟换数仅供编辑测试'
    for k,s in read(D/'settings.json').items():
        f=D/k
        history=D.parent/'scene-design-v34'/k
        ref=history if history.is_dir() else f
        o=read(f/'input.json')
        z=dict(s=s,d=o,track=read(D/'lineage.json')[k],plate=url(f/'plate.png'),design=url(ref/'design.png'))
        if history.is_dir():z['old']=url(history/'base-poster.jpg')
        chars+=json.dumps([s,o],ensure_ascii=False)
        data['scenes'][k]=z
    f=TTFont(str(D.parent/'scene-design-v31/resources/NotoSerifCJKsc-Bold.otf'))
    opts=subset.Options()
    opts.layout_features=[]
    ss=subset.Subsetter(options=opts);ss.populate(text=chars);ss.subset(f)
    for r in f['name'].names:
        if r.nameID in [1,3,4,6,16]:r.string='PlateStudy36'.encode(r.getEncoding())
    f.flavor='woff';mem=BytesIO();f.save(mem)
    out=(D/'app.html').read_text('utf8')
    for tag,body in {'FONT':'data:font/woff;base64,'+base64.b64encode(mem.getvalue()).decode(),'DB':json.dumps(data,ensure_ascii=False),'DRAW':(D/'draw.js').read_text('utf8'),'LAYOUT':(D/'layout.js').read_text('utf8')}.items():out=out.replace('@@'+tag+'@@',body)
    dest=OUT/'v36-editor.html'
    dest.write_bytes(out.replace('</html>','<!--\n'+(D/'OFL.txt').read_text('utf8')+'\n--></html>').encode())
    print(dest,dest.stat().st_size)
if __name__=='__main__':make()
