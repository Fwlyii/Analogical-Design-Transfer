"""Bind the six curated retrievals to frozen library evidence. Validate derived inputs."""
import hashlib,json,math,datetime,zoneinfo,csv
from pathlib import Path
D=Path(__file__).resolve().parent
R=D.parents[1]
def read(p):return json.loads(p.read_text('utf-8'))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def prep():
    tasks=read(D/'tasks.json')
    cards=R/'library/reference-screening/cards.json'
    rules=R/'runs/chart-figurative-v3/patterns.json'
    calls=R/'runs/chart-figurative-v3/calls/patterns.json'
    C={x['id']:x for x in read(cards)['cards'] if x['verdict']=='keep'}
    P={p['pattern_id']:p for p in read(rules)['patterns']}
    prompt=read(calls)['request']['prompt']
    assert read(calls)['response_json']==read(rules)
    assert [round(2*r) for r in (1821.49,1560.8,2631.2,2410.3)]==tasks['moons']['values']
    assert [round(343*100/(4*440*2**((i-9)/12)),1) for i in (0,2,4,5,7,9,11,12)]==tasks['flute']['values']
    assert sum(tasks['tennis']['values'])==66
    t=datetime.datetime(2025,1,26,7,18,tzinfo=datetime.timezone.utc)
    zones=['America/New_York','Europe/London','Asia/Tokyo','Australia/Sydney']
    local=[t.astimezone(zoneinfo.ZoneInfo(z)) for z in zones]
    assert [x.hour*60+x.minute for x in local]==tasks['clocks']['values']
    links={'files':{str(p.relative_to(R).as_posix()):sha(p) for p in [cards,rules,calls,D/'tasks.json']},'cases':{}}
    for k,a in tasks.items():
        rule=P[a['pattern']]
        selection=[]
        for i in a['ids']:
            assert i in rule['exemplar_ids'] and C[i]['transferable_rule'] in prompt
            selection.append({field:C[i][field] for field in ['id','subject','transferable_rule']})
        links['cases'][k]=dict(cards=selection,rule=rule['rule'],pattern=a['pattern'],mapping=a['map'],alternative=a['alt'],source=a['url'])
        path=D/k
        path.mkdir(exist_ok=True)
        save(path/'input.json',dict(labels=a['labels'],values=a['values'],title=a['title'],sub=a['sub'],source=a['src']))
    save(D/'lineage.json',links)
    print(len(tasks),'tasks',len(set(t['pattern'] for t in tasks.values())),'patterns')
if __name__=='__main__':prep()
