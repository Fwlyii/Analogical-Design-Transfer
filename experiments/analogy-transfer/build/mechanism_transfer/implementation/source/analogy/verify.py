"""Small engineering checks for new compiler and selection paths; not research evidence."""
import copy,json,tempfile
from pathlib import Path
from scene import ROOT,dataset,render,expression
from run import archive

def binding(field,unit,component,channel,extent=140,second=''):
    return dict(field=field,second_field=second,unit=unit,element_id=component,channel=channel,domain_mode='auto',domain_min=0,domain_max=1,extent=extent,palette=['#155e75','#67a6ad','#edb87b'])
def scene(layer):
    return dict(title='Compiler engineering check',subtitle='Synthetic data; not a generated design',carrier='test',family='test',description='',background='#f7f5ef',art_svg='<g/>',layers=[layer],notes=[])
def main():
    bundle=json.loads((ROOT/'source/intent/bundle.json').read_text(encoding='utf-8'))
    specs={d['id']:d for d in bundle['datasets']};checks=[]
    # Signed geometry and exact ledger; negative input must never become liquid fill.
    d=specs['signed_changes'];rows=dataset(d)
    layer=dict(id='a',selector='all',x='400',y='220+i*120',template_svg='<g><rect id="v" x="0" y="0" width="1" height="28"/><text x="-150" y="0">{{id}} {{change}}</text></g>',bindings=[binding('change',d['units']['change'],'v','signed_width')],connect_parent=False)
    with tempfile.TemporaryDirectory(prefix='analogy-compiler-') as tmp:
        tmp=Path(tmp)
        c=render(scene(layer),d,rows,tmp/'signed');assert c['execution_pass'],c;checks.append('signed encoding')
        execution=json.loads((tmp/'signed/execution.json').read_text())
        negatives=[b for b in execution['bindings'] if b['value']<0]
        assert negatives and all(float(b['actual_attributes']['x'])<0 for b in negatives)
        broken=copy.deepcopy(layer);broken['bindings'][0]['channel']='width'
        c=render(scene(broken),d,rows,tmp/'negative-liquid');assert not c['execution_pass'];checks.append('invalid magnitude rejection')
        d=specs['wind_projects'];rows=dataset(d)
        layer.update(template_svg='<g><rect id="v" x="0" y="0" width="1" height="12"/><circle id="c" cx="0" cy="45" r="1"/><text x="0" y="80">{{id}}</text></g>',bindings=[binding('start','year','v','interval',600,'end'),binding('capacity','MW','c','area',25)],x='200',y='200+i*130')
        c=render(scene(layer),d,rows,tmp/'interval');assert c['execution_pass'],c;checks.append('interval plus area coverage')
        d=specs['server_hierarchy'];rows=dataset(d)
        layer.update(template_svg='<g><rect id="v" x="0" y="0" width="1" height="20"/><text x="0" y="45">{{id}} {{load}}</text></g>',bindings=[binding('load',d['units']['load'],'v','width')],x='100+depth*350',y='180+i*100',connect_parent=True)
        c=render(scene(layer),d,rows,tmp/'hierarchy');assert c['execution_pass'] and c['edge_count']==6,c;checks.append('exact hierarchy')
        try:expression('__import__("os")',{})
        except ValueError:checks.append('expression isolation')
        else:raise AssertionError('Unsafe expression accepted')
    def candidate(cid,valid,quality):
        return dict(id=cid,checks={'execution_pass':valid},option={'source_id':'none','mechanism_id':'none','decision':'data_first','family':cid},review={'readability':quality,'aesthetics':'coherent','task_fit':'appropriate','matched_mechanism_ids':[]})
    assert archive([candidate('a',False,'clear'),candidate('b',True,'poor')])[0]['id']=='b'
    checks.append('execution gate before Pareto selection')
    print(json.dumps({'passed':checks,'scope':'engineering only; not experiment results'},ensure_ascii=False))
if __name__=='__main__':main()
