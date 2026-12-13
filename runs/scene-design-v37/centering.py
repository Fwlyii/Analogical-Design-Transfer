"""Extra paired render. Move each position glyph until its measured silhouette center hits target."""
from check import *
from scene import build_scene
from copy import deepcopy
def read_marker(mask,i):
    core=np.where(mask==i+101)[0]
    whole=np.where((mask==i+1)|(mask==i+101))[0]
    def center(y):return float(y.max()+y.min()+1)/2
    return center(core),center(whole)
if __name__=='__main__':
    out={}
    for k,t in read(D/'manifest.json').items():
        if t['family']!='position':continue
        out[k]={}
        for tag in ['D','edit','swap','both']:
            spec=deepcopy(read(D/k/'placements.json')[tag]['scene'])
            mask=np.asarray(Image.open(D/k/(tag+'-id.png')))
            goals=[]
            for m in spec['marks']:
                target=(229 if t['dir']>0 else 753)+t['dir']*454*m['v']/t['max']
                goals.append(target)
                m['y']+=target-read_marker(mask,m['i'])[1]
            build_scene(k,spec,'center-'+tag,savefile=False)
            naive=np.asarray(Image.open(D/k/('center-'+tag+'-id.png')))
            def err(delta):return round(abs(delta)*100/454,4)
            out[k][tag]=[dict(target=y,box_alignment=err(read_marker(naive,i)[1]-y),
                box_error=err(read_marker(naive,i)[0]-y),anchor_error=err(read_marker(mask,i)[0]-y)) for i,y in enumerate(goals)]
    save(D/'centering.json',out)
