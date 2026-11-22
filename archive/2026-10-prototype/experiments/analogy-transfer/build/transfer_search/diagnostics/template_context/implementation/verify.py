"""Small engineering checks for new compiler and selection paths; not research evidence."""
import copy,json,tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import Mock,patch
import jsonschema
from scene import ROOT,dataset,render,expression,fragment,changed,annotation_context,expand_tokens
from run import archive,Experiment
from schema import REVIEW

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
        fragment('<g><text x="0" y="20" letter-spacing="1.2" paint-order="stroke fill" style="font-style:italic">Hello</text></g>')
        try:fragment('<g><text style="fill:url(https://example.com/asset)">Bad</text></g>')
        except ValueError:pass
        else:raise AssertionError('External style resource accepted')
        checks.append('safe typography and external-resource rejection')
        d=specs['oil_stock'];rows=dataset(d)
        absolute=dict(id='absolute',selector='all',x='0',y='0',template_svg='<g><rect id="v" x="200" y="200" width="1" height="20"/></g>',bindings=[binding('stock',d['units']['stock'],'v','width')],connect_parent=False)
        c=render(scene(absolute),d,rows,tmp/'absolute');assert c['execution_pass'],c
        absolute['template_svg']='<g><rect id="v" x="1590" y="200" width="1" height="20"/></g>'
        c=render(scene(absolute),d,rows,tmp/'outside');assert c['rendered'] and not c['execution_pass'],c
        checks.append('painted geometry replaces origin-only check')
        varied=changed(rows,d,'heldout_values')
        assert annotation_context(rows)['argmax_stock']!=annotation_context(varied)['argmax_stock']
        assert expand_tokens('{{argmax_stock}}={{max_stock}}',annotation_context(rows))!=expand_tokens('{{argmax_stock}}={{max_stock}}',annotation_context(varied))
        d=specs['server_hierarchy'];hier=changed(dataset(d),d,'heldout_cardinality')
        assert len(hier)>len(dataset(d))
        for row in hier:
            children=[r for r in hier if r['parent']==row['id']]
            if children:assert abs(row['load']-sum(r['load'] for r in children))<1e-6
        d=specs['monthly_demand'];monthly=dataset(d)
        assert len(changed(monthly,d,'heldout_cardinality'))==len(monthly)-2
        checks.append('rank-changing values, dynamic annotations and semantic cardinality probes')
        d=specs['server_hierarchy'];rows=dataset(d)
        indexed=dict(id='indexed',selector='leaves',x='200',y='180+i*120',connect_parent=False,
            bindings=[binding('load',d['units']['load'],'v','width')],
            template_svg='<g><rect id="v" x="0" y="0" width="1" height="20"/><text x="0" y="45">{{id}}:{{i}}/{{n}}/depth={{depth}}</text><text x="0" y="70" opacity="{{=max(0,1-i)}}">First only</text></g>')
        leaf_spec=dict(d,relation='flat',primary_fields=[])
        c=render(scene(indexed),leaf_spec,rows,tmp/'indexed');assert c['execution_pass'],c
        tree=ET.parse(tmp/'indexed/scene.svg');texts=tree.findall('.//{http://www.w3.org/2000/svg}text')
        parents={r.get(d['parent_field']) for r in rows}
        leaves=[r for r in rows if r['id'] not in parents]
        labels=[t.text for t in texts if '/depth=' in (t.text or '')]
        assert len(labels)==len(leaves) and labels[0].startswith(leaves[0]['id']+':0/'+str(len(leaves))+'/depth=')
        visible=[float(t.attrib['opacity']) for t in texts if t.text=='First only']
        assert visible==[1.0]+[0.0]*(len(leaves)-1),visible
        checks.append('record index, selected count and depth shared by template expressions')
        d=specs['oil_stock'];rows=dataset(d)
        absolute['template_svg']='<g><rect id="v" x="200" y="200" width="1" height="20"/></g>'
        dark=scene(absolute);dark['background']='#101820';dark['title']='Largest: {{argmax_stock}}'
        c=render(dark,d,rows,tmp/'dark');assert c['execution_pass'],c
        svg=(tmp/'dark/scene.svg').read_text()
        assert 'fill="#ffffff"' in svg and '{{argmax_stock}}' not in svg
        checks.append('readable engine labels on dark backgrounds and dynamic title')
        controller=Experiment.__new__(Experiment);controller.model=Mock()
        failed=tmp/'failed';failed.mkdir();(failed/'checks.json').write_text(json.dumps({'rendered':False,'errors':['Unsupported SVG attribute example']}))
        with patch('run.OUT',tmp):
            review=controller.critique('failed_review',d,rows,[],failed,[])
        jsonschema.validate(review,REVIEW)
        assert review['verdict']=='unassessed' and not controller.model.invoke.called
        checks.append('no visual inference or aesthetic judgment for an unrendered design')
        probe=tmp/'dark/internal_values';changed_rows=changed(rows,d,'internal_values')
        pc=render(dark,d,changed_rows,probe);assert pc['rendered'],pc
        controller.critique('visible_review',d,rows,[],tmp/'dark',[{'kind':'internal_values','checks':pc}])
        assert controller.model.invoke.call_args.kwargs['images']==[tmp/'dark/scene.png',probe/'scene.png']
        assert 'INTERNAL_PROBES' in controller.model.invoke.call_args.args[2]
        checks.append('visual review receives actual perturbed image and records')
    def candidate(cid,valid,quality):
        return dict(id=cid,checks={'execution_pass':valid},option={'source_id':'none','mechanism_id':'none','decision':'data_first','family':cid},review={'readability':quality,'aesthetics':'coherent','task_fit':'appropriate','matched_mechanism_ids':[],'verdict':'revise','problems':[]})
    assert archive([candidate('a',False,'clear'),candidate('b',True,'poor')])[0]['id']=='b'
    checks.append('execution gate before Pareto selection')
    a=candidate('a',True,'clear');b=candidate('b',True,'clear');b['review']['verdict']='keep'
    assert archive([a,b])[0]['id']=='b'
    checks.append('keep outranks otherwise equal revise candidate')
    print(json.dumps({'passed':checks,'scope':'engineering only; not experiment results'},ensure_ascii=False))
if __name__=='__main__':main()
