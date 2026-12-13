"""Build manifest from briefs, library rules, semantic components, desired edits and readout conventions."""
from pathlib import Path
import os,sys,json
D=Path(__file__).resolve().parent
R=D.parents[1]
sys.path.insert(1,str(D.parent/'scene-design-v34'))
sys.path.insert(2,str(D.parent/'scene-design-v36'))
OUT=Path(os.environ.get('V37_OUT',R/'outputs'))
OUT.mkdir(exist_ok=True,parents=True)
def read(p):return json.loads(p.read_text('utf8'))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
families={
 'count':('semantic-unit-array',['iib-7088','iib-3793'],'从支撑面逐层计数，每件代表一个单位'),
 'diameter':('familiar-scale-reference',['iib-197','iib-915'],'按同一水平尺度比较外径'),
 'position':('entity-as-marker',['iib-246','iib-6232'],'固定共同零线，量到主体的读数点'),
 'radial':('multipart-data-glyph',['iib-550','iib-5733'],'从中央金边量至尖端，顺时针排列')}
# Authored asset bindings. Instances use local coordinates with capacity 2x2.
# Variable center-to-measurement offset is declared by each asset (in its local Y units).
models={
 'macaron':('mac','sandwich',.76,0,0,'马卡龙','方形夹心糕'),
 'books':('book','tome',.46,0,0,'精装书','金边线装书'),
 'steam':('bamboo','basket',.62,0,0,'竹蒸笼','红木蒸笼'),
 'citrus':('fruit','wedges',2,0,0,'柑橘切面','珐琅果片'),
 'coins':('coin','ring',2,0,0,'浮雕币','穿孔币'),
 'vinyl':('lp','disc',2,0,0,'黑胶唱片','彩胶唱片'),
 'kite':('kite','bow',2,-.19,-.34,'菱形风筝','三角风筝'),
 'lift':('lift','cage',2,.16,.28,'铜框轿厢','观景轿厢'),
 'reef':('dive','rov',2,0,0,'潜水器','遥控探测器'),
 'sun':('ray','needle',2,0,0,'金色日芒','尖棱日芒'),
 'island':('wave','pearl',2,0,0,'琉璃水滴','贝母水滴'),
 'wind':('arrow','plume',2,0,0,'罗盘箭头','羽形指针')}
edits=['values','category','carrier','title']
def classify(family,editable):
    # A small causal dependency graph. Role specification is human-authored, closure is deterministic.
    nodes={'setting':[], 'fixedOrnament':['setting'],'titleText':['title'],'scale':['range'],
           'metric':['values','scale'],'model':['carrier','metric'],'anchor':['model','metric'],
           'caption':['category','values','anchor'],'connector':['anchor','metric']}
    if family=='count':nodes['support']=['model','metric']
    if family=='radial':nodes['leader']=['anchor','caption']
    dirty=set(editable)
    while True:
        add={n for n,parents in nodes.items() if set(parents)&dirty}-dirty
        if not add:break
        dirty.update(add)
    return {n:{'parents':depends,'changes':n in dirty,'layer':('type' if n in ('caption','titleText') else 'geometry' if n in dirty or n=='scale' else 'plate')} for n,depends in nodes.items()}
def profile(name):
    import numpy as np
    from PIL import Image
    a=np.asarray(Image.open(D/'assets'/(name+'0.png')).convert('RGBA'))[:,:,3]
    y,x=np.where(a>127)
    v=.5-((y+.5)/a.shape[0]-.5)*1.16
    u=np.abs((x+.5)/a.shape[1]-.5)*1.16
    return [[j/60,round(float(np.max(u[(v>=j/60)&(v<(j+1)/60)],initial=.001)),5)] for j in range(60)]
if __name__=='__main__':
    cards={c['id']:c for c in read(R/'library/reference-screening/cards.json')['cards'] if c['verdict']=='keep'}
    rules={r['pattern_id']:r for r in read(D.parent/'chart-figurative-v3/patterns.json')['patterns']}
    result=read(D/'tasks.json')
    for k,s in result.items():
        pid,ids,note=families[s['family']]
        rule=rules[pid]
        ids=ids if set(ids)<=set(rule['exemplar_ids']) else rule['exemplar_ids'][:2]
        assert all(i in cards for i in ids)
        a,b,h,o1,o2,n1,n2=models[k]
        s.update(id=k,note=note,design=pid,rule=rule['rule'],cards={i:cards[i]['transferable_rule'] for i in ids},
            asset=[a,b],variants=[n1,n2],height=h,offset=[o1,o2],dependencies=classify(s['family'],edits))
        assert len(s['labels'])==len(s['values'])
        if s['family']=='radial' and (D/'assets'/(a+'0.png')).exists():s['profile']=[profile(a),profile(b)]
        s['demo']=[round(s['max']*v/s['max'],s['dec']) for v in s['values'][::-1]]
        if s['family']=='count':s['demo'][1]=0
        (D/k).mkdir(exist_ok=True)
    save(D/'manifest.json',result)
    print([s['cards'].keys() for s in result.values()])
