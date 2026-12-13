from pathlib import Path
import json,sys
D=Path(__file__).resolve().parent
R=D.parents[1]
import os
OUT=Path(os.environ.get('V36_OUT',R/'outputs'))
OUT.mkdir(exist_ok=True,parents=True)
sys.path.insert(1,str(D.parent/'scene-design-v34'))
def read(p):return json.loads(p.read_text('utf8'))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
def prep():
    prev=D.parent/'scene-design-v34'
    old=read(prev/'lineage.json')['cases']
    cards={c['id']:c for c in read(R/'library/reference-screening/cards.json')['cards'] if c['verdict']=='keep'}
    patterns={c['pattern_id']:c for c in read(D.parent/'chart-figurative-v3/patterns.json')['patterns']}
    link={k:old[k] for k in ['moons','deep','rain']}
    pat=patterns['entity-as-marker']
    link['sky']=dict(pattern=pat['pattern_id'],rule=pat['rule'],cards=[{s:cards[i][s] for s in ['id','subject','transferable_rule']} for i in pat['exemplar_ids'][:2]],mapping='固定起飞线，以吊篮下沿到起飞线的高度表示离地距离，位置方向与深海图相反。',source='预设模拟数据')
    for k,a in link.items():
        assert all(v['id'] in patterns[a['pattern']]['exemplar_ids'] and v['transferable_rule']==cards[v['id']]['transferable_rule'] for v in a['cards'])
    save(D/'lineage.json',link)
    settings=read(D/'settings.json')
    for k,a in settings.items():
        (D/k).mkdir(exist_ok=True)
        data=read(prev/k/'input.json') if k in old else dict(title='向云端出发',labels=['晨光','远山','薄荷','晚霞'],values=[320,720,460,860],sub='热气球相对起飞点的高度 · 米（模拟）',source='模拟数据 · 吊篮下沿离地高度')
        save(D/k/'input.json',data)
if __name__=='__main__':prep()
