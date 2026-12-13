from prepare import *
import base64
from io import BytesIO
from fontTools.ttLib import TTFont
from fontTools import subset
def url(p):
    mime='png' if p.suffix=='.png' else 'jpeg'
    return 'data:image/'+mime+';base64,'+base64.b64encode(p.read_bytes()).decode()
def build():
    tasks=read(D/'manifest.json')
    data=dict(tasks=tasks,images={p.stem:url(p) for p in sorted((D/'assets').glob('*.png'))})
    for k,x in tasks.items():
        data['images'][k]=url(D/k/'plate.png')
        if x['split']=='dev':data['images'][k+'-ref']=url(D/k/'draft.png')
    src=(D/'app.html').read_text('utf8')
    suffix='-first' if '--proof' in sys.argv else ''
    text=(D/('draw'+suffix+'.js')).read_text('utf8')
    chars=''.join(chr(i) for i in range(32,127))+src+json.dumps(tasks,ensure_ascii=False)+text
    f=TTFont(str(D.parent/'scene-design-v31/resources/NotoSerifCJKsc-Bold.otf'))
    opts=subset.Options();opts.layout_features=[]
    ss=subset.Subsetter(options=opts);ss.populate(text=chars);ss.subset(f)
    for n in f['name'].names:
        if n.nameID in [1,3,4,6,16]:n.string='AnalogyStudy37'.encode(n.getEncoding())
    f.flavor='woff'; buf=BytesIO();f.save(buf)
    for key,v in dict(FONT='data:font/woff;base64,'+base64.b64encode(buf.getvalue()).decode(),DATA=json.dumps(data,ensure_ascii=False),LAYOUT=(D/('layout'+suffix+'.js')).read_text('utf8'),DRAW=text).items():src=src.replace('@@'+key+'@@',v)
    (OUT/'v37-editor.html').write_bytes(src.replace('</html>','<!--\n'+(D/'OFL.txt').read_text('utf8')+'\n--></html>').encode('utf8'))
if __name__=='__main__':build()
