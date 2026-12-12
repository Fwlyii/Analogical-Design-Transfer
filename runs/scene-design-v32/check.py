"""Check Blender mesh bounds, contact gaps, visible ID pass, labels and photo changes."""
from poster import *
import numpy as np
from hashlib import sha256
variants=['E','replay','control','half','rotate','tiny','zero','material','object','camera']
def hashfile(p):return sha256(p.read_bytes()).hexdigest()
def audit(folder,key):
    info=read(folder/(key+'.json'))
    boxes=compose(folder,key,key=='E')
    items=info['items']
    d=info['data']
    labels=d['labels']
    topic=info['topic']
    cfg=read(ROOT/'scene.json')[topic]
    raw=read(ROOT/'data.json')[topic]
    expected=raw['values'][:]
    if key=='half': expected[expected.index(max(expected))]/=2
    if key=='rotate':expected=expected[-1:]+expected[:-1]
    if key=='tiny':expected[expected.index(min(expected))]=raw['maximum']*.001
    if key=='zero':expected=[0]*len(expected)
    assert d['values']==expected and labels==raw['labels']
    strings=[b[0] for b in boxes]
    labels_ok=all(label in strings and fmt(v) in strings for label,v in zip(labels,expected))
    collisions=[]
    for i,(label,l,t,r,b) in enumerate(boxes):
        if min(l,t)<0 or max(b,r)>1200: collisions.append([label,'edge'])
        for s,ll,tt,rr,bb in boxes[:i]:
            if l<rr and r>ll and t<bb and b>tt:collisions.append([label,s])
    ids=np.array(Image.open(folder/(key+'-id.png')).convert('L'))
    n=ids.shape[0]
    assert ids.shape==(n,n) and ids.max()<=len(labels),np.unique(ids)
    lengths=[]
    for i,item in enumerate(items):
        x=round(n*item['end'][0])
        seen=np.nonzero(ids[:,x-1:x+2]==i+1)[0]
        lengths.append(0 if len(seen)==0 else int(max(seen)-min(seen)+1))
    mesh=np.array([(it['observed'][1]-it['observed'][0])/info['scale_height'] for it in items])
    relative=np.array(expected)/d['maximum']
    def relerr(x):
        if max(expected)==0:return 0 if max(x)==0 else None
        if max(x)==0:return None
        return round(float(np.mean(np.abs(x/max(x)-relative/max(relative)))*100),4)
    gap=max(it['delta'] for it in items)
    size_error=round(float(np.abs(mesh-relative).mean()*100),6)
    miss=[labels[i] for i,v in enumerate(expected) if v>0 and lengths[i]==0]
    return dict(mesh_mae_pp=size_error,max_contact_gap=round(gap,7),visible_id_px=lengths,
                visible_id_mae_pp=relerr(np.array(lengths)),undetected_positive=miss,
                text_present=labels_ok,box_collisions=collisions,render_sha=hashfile(folder/(key+'-geometry.png')))
def main():
    stats={}
    for t in TOPICS:
        folder=ROOT/t
        stats[t]={}
        for key in ['D']+variants:
            if (folder/(key+'-id.png')).exists():
                stats[t][key]=audit(folder,key)
        if 'replay' in stats[t]:
            base=stats[t]['E']
            stats[t]['same_pixels']=np.array_equal(np.array(Image.open(folder/'E-geometry.png')),np.array(Image.open(folder/'replay-geometry.png')))
            stats[t]['same_jpeg']=hashfile(folder/'E.jpg')==hashfile(folder/'replay.jpg')
            diff=np.abs(np.array(Image.open(folder/'E-geometry.png'),dtype=int)-np.array(Image.open(folder/'replay-geometry.png'),dtype=int))
            stats[t]['replay']['rgba_changed_pixels']=int((diff.max(axis=2)>0).sum())
            stats[t]['replay']['max_channel_delta']=int(diff.max())
            for key in ['material','object','camera']:
                if key in stats[t] and 'control' in stats[t]:
                    p=np.array(Image.open(folder/(key+'-geometry.png')))
                    q=np.array(Image.open(folder/'control-geometry.png'))
                    stats[t][key]['changed_pixels']=int(np.any(p!=q,axis=2).sum())
        print(t,{k:(v.get('visible_id_mae_pp'),v.get('undetected_positive'),v.get('box_collisions')) if isinstance(v,dict) else v for k,v in stats[t].items()})
    (ROOT/'checks.json').write_text(json.dumps(stats,indent=2,ensure_ascii=False),encoding='utf8')
if __name__=='__main__': main()
