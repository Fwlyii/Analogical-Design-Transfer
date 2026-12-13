"""Reconcile grouped checks. Optional anonymous response paths are read only locally."""
from prepare import *
from collections import Counter
from statistics import mean
import random
tasks=read(D/'manifest.json')
def describe():
    stress=read(D/'stress.json')
    checks=read(D/'checks.json')
    radial=read(D/'stress-masks.json')
    centers=read(D/'centering.json')
    assert tasks.keys()==checks.keys()==stress.keys()
    out={}
    for family in families:
        keys=[k for k,t in tasks.items() if t['family']==family]
        masks=[checks[k][tag] for k in keys for tag in ['D','edit','swap','both']]
        out[family]=dict(tasks=keys,projection_pass=sum(m['passed'] for m in masks),projection_total=len(masks),
            max_error=max(m['worst'] for m in masks),layouts=sum(stress[k]['cases'] for k in keys),
            failures=sum(len(stress[k]['failures']) for k in keys))
    out['overlaps']={k:{j:sum(row[j]>0 for row in cases) for j in ['before','after']} for k,cases in radial.items()}
    out['centering']={}
    for name,tags in [('swap',['swap']),('all',['D','edit','swap','both'])]:
        stats={}
        for field in ['box_error','anchor_error']:
            a=[r[field] for row in centers.values() for tag in tags for r in row[tag]]
            stats[field]=dict(n=len(a),mean=round(mean(a),4),maximum=max(a),over_one=sum(e>1 for e in a))
        out['centering'][name]=stats
    widths=[]
    for k,t in tasks.items():
        if t['family'] not in ['radial','diameter']:continue
        n=len(t['labels']);m=t['max'];d=t['dec'];rng=random.Random(stress[k]['seed'])
        size=257 if t['family']=='radial' else 258 if n==3 else 203
        widths.extend(rng.randint(0,int(m*10**d))/10**d/m*size*1.28 for j in range(96*n))
    out['random_nominal_span_1280']={'total':len(widths),'nonzero_below_1':sum(0<x<1 for x in widths),
                                     'nonzero_below_5':sum(0<x<5 for x in widths)}
    save(D/'summary.json',out)
    print(out)
def ratings(paths):
    ids=set()
    bag={}
    expected={(k,o) for k in tasks for o in 'BC'}
    for p in paths:
        d=read(Path(p))
        if d['id'] in ids:raise ValueError('同一份记录重复提交')
        ids.add(d['id'])
        rows=d['rows']
        if len(rows)!=24 or {(r['k'],r['left'] if r['right']=='D' else r['right']) for r in rows}!=expected:
            raise ValueError('对照不完整')
        for r in rows:
            if 'D' not in (r['left'],r['right']):raise ValueError('未知组合')
            other=r['left'] if r['right']=='D' else r['right']
            for q in ['beauty','clarity']:
                if r[q] not in ['tie','left','right']:raise ValueError('无效选择')
                choice=0 if r[q]=='tie' else (1 if r[r[q]]=='D' else -1)
                bag.setdefault((other,q),{}).setdefault(d['id'],[]).append(choice)
    print('匿名答卷数量',len(ids))
    for key,people in sorted(bag.items()):
        totals=Counter(x for votes in people.values() for x in votes)
        print('D vs',*key,'D 胜 / 平 / 负',*[totals[i] for i in (1,0,-1)],
              '每份答卷的净偏好均值',round(mean(mean(v) for v in people.values()),3))
if __name__=='__main__':
    if len(sys.argv)==1:describe()
    else:ratings(sys.argv[1:])
