from pathlib import Path
import sys,json,hashlib
D=Path(__file__).resolve().parent
R=D.parents[1]
sys.path.insert(1,str(D.parent/'scene-design-v34'))
def read(p):return json.loads(p.read_text('utf8'))
def save(p,data):p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
def prep():
    C={x['id']:x for x in read(R/'library/reference-screening/cards.json')['cards'] if x['verdict']=='keep'}
    P={x['pattern_id']:x for x in read(D.parent/'chart-figurative-v3/patterns.json')['patterns']}
    links={}
    for k,item in read(D/'tasks.json').items():
        f=D/k
        f.mkdir(exist_ok=True)
        p=P[item['pattern']]
        assert all(i in p['exemplar_ids'] and i in C for i in item['cards'])
        links[k]=dict(pattern=item['pattern'],rule=p['rule'],cards={i:C[i]['transferable_rule'] for i in item['cards']},design=item['mapping'])
        print(k,links[k]['rule'])
        save(f/'input.json',{field:item[field] for field in ['title','sub','labels','values','source']})
    save(D/'lineage.json',dict(cases=links))
if __name__=='__main__':prep()
