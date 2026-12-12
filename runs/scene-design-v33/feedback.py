import json,numpy as np
from pathlib import Path
from PIL import Image
D=Path(__file__).resolve().parent
def measure(name):
    rows=json.loads((D/(name+'.json')).read_text('utf8'))['rows']
    img=np.asarray(Image.open(D/(name+'.png')).convert('RGB'))
    n=img.shape[0]
    clip=[]
    for r in rows:
        x,y=r['x'],r['plate']
        area=img[round(n*(y-.03)):round(n*(y+.03)),round(n*(x-.041)):round(n*(x+.041))]
        clip.append(round(float((area.min(2)>249).mean()),4))
    return clip
if __name__=='__main__':
    values=measure('pilot')
    config=dict(plate_clip=values,gain=.42 if max(values)>.2 else 1.,limit=.2)
    print(config)
    (D/'feedback.json').write_text(json.dumps(config,indent=2)+'\n','utf8',newline='\n')
