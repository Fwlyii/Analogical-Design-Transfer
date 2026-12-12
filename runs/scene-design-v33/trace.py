"""Link historical creative records to one editable reconstruction. Run at repository root or here."""
import csv, json, random, hashlib
from pathlib import Path
D=Path(__file__).resolve().parent
R=D.parents[1]
V=R/'runs/chart-formal-v11'
L=R/'library/reference-screening'
P=R/'runs/chart-figurative-v3'
files={}
def track(p):
    files[p.relative_to(R).as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
    return p
def read(p):return json.loads(track(p).read_text('utf-8'))
def save(p,x): (D/p).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf-8',newline='\n')
def shown(call):
    text=call['request']['prompt']
    return json.JSONDecoder().raw_decode(text[text.index('\n[')+1:])[0]
def collect():
    patterns=read(P/'patterns.json')['patterns']
    cluster=read(P/'calls/patterns.json')
    assert patterns==cluster['response_json']['patterns']
    used={x['id']:x for x in shown(cluster)}
    cards={x['id']:x for x in read(L/'cards.json')['cards']}
    catalog={x['id']:x for x in read(L/'catalog.json')['items']}
    screen={x['id']:x for x in read(L/'screening.json')['items']}
    assert all(cards[i]['transferable_rule']==a['transferable_rule'] for i,a in used.items())
    task='b-renew'
    raw=V/'implementation/data'
    brief=read(raw/(task+'.json'))
    rows=list(csv.DictReader(track(raw/brief['data']).read_text('utf-8-sig').splitlines()))
    data=[dict(label=x['label'],value=float(x['value'])) for x in rows]
    concepts=read(V/f'concepts/{task}.json')
    calls={k:read(V/f'calls/{task}-{k}.json') for k in ['library','free','rank']}
    assert shown(calls['library'])==patterns
    group=[]
    for arm in ('library','free'):
        assert len(concepts[arm])==6
        for a,b in zip(concepts[arm],calls[arm]['response_json']['concepts']):
            assert a['concept_id']==b['concept_id'] and a['title']==b['title']
            group.append((arm,a))
    random.Random('20261123-'+task).shuffle(group)
    order=calls['rank']['response_json']['ranking']
    assert order==concepts['ranking']['ranking'] and len(set(order))==12
    observed=shown(calls['rank'])
    table={}
    for n,(arm,a) in enumerate(group,1):
        key=f'P{n}'
        assert arm==concepts['anonymous_map'][key]
        assert observed[n-1]=={'id':key,**{k:a[k] for k in ['scene','data_carrier','dimension','metaphor','title']}}
        table[key]=dict(arm=arm,**a,anonymous_id=key,rank=order.index(key)+1)
    picked=[table[k] for k in order if table[k]['arm']=='library'][0].copy()
    del picked['arm']
    assert picked==concepts['selected']['library'][0]
    rule=next(p for p in patterns if p['pattern_id']==picked['pattern_id'])
    sources=[]
    for i in rule['exemplar_ids']:
        assert i in screen and i in used and cards[i]['verdict']=='keep'
        sources.append(dict(id=i,title=catalog[i]['title'],rule=used[i]['transferable_rule'],subject=used[i]['subject']))
    assert read(L/'card-calls/iib-1681.json')['response_json']['transferable_rule']==used['iib-1681']['transferable_rule']
    scores=read(V/'results.json')['records']
    drafts=[]
    for j in read(V/'jobs.json')['jobs']:
        if j['brief_id']!=task or j['arm']!='library' or j['concept']!=picked:continue
        jid=j['job_id']
        assert picked['scene'] in j['prompt']
        assert all(x['label'] in j['prompt'] and f"{x['value']:g}" in j['prompt'] for x in data)
        img=track(V/f'images/{jid}/raw.preview.jpg')
        rec=scores[jid]
        drafts.append(dict(job=jid,image=img.relative_to(R).as_posix(),quality=rec['quality'],verdict=rec['verdict']))
    assert len(drafts)==3
    best=max((d for d in drafts if d['verdict']['pass']),key=lambda d:d['quality'])
    old={}
    for topic in ['water','electricity','wind']:
        q=R/'runs/scene-data-v29'/topic
        b=read(q/'brief.json')
        a=read(R/'runs/scene-design-v32/data.json')[topic]
        p=read(q/'source/patterns.json')['patterns']
        assert b['reference'] in p and b['reference']['pattern_id']==a['reference'] and b['values']==a['values'] and b['labels']==a['labels']
        old[topic]=dict(reference=a['reference'],scene=b['scene'],total_patterns=len(p),
          exemplar_overlap_with_earlier_cards=[k for k in b['reference']['exemplar_ids'] if k in cards])
    summary={}
    for f in sorted((V/'concepts').glob('*.json')):
        x=read(f)
        summary[f.stem]=dict(first=x['anonymous_map'][x['ranking']['ranking'][0]],best_library_rank=x['selected']['library'][0]['rank'])
    print(len(catalog),len(cards),len(used),len(patterns),best,old,summary)
    assert best['job']=='b-renew-library1-r1' and picked['anonymous_id']=='P3'
    save('trace.json',dict(v32=old,v11_rank_overview=summary,counts=[len(catalog),len(cards),len(used),len(patterns)],references=sources,
       pattern=rule,ranked=[table[k] for k in order],drafts=drafts,selected=best,sha256=files))
    save('input.json',dict(task=task,metric=brief['metric'],context=brief['context'],source=brief['source_short'],rows=data,
         title=picked['title'],pattern=rule['pattern_id'],concept=picked['anonymous_id'],design=best['job']))
if __name__=='__main__':collect()
