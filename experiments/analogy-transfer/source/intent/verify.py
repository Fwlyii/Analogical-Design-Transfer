"""Small end-to-end compiler checks; these are developer fixtures, not model results."""
import copy,json,tempfile,xml.etree.ElementTree as ET
from pathlib import Path
from scene import ROOT,compile_scene

def main():
 bundle=json.loads((Path(__file__).parent/'bundle.json').read_text());datasets={d['id']:d for d in bundle['datasets']};cases={c['dataset']:c for c in bundle['cases']}
 def scene(d,channel='fill_height',field=None):
  f=field or d['primary_fields'][0]
  return dict(target_id=d['id'],title='Compiler verification fixture',decision='reconstruct',vehicle_name=cases[d['id']]['required_vehicle'],task_summary=d['task'],analogy_summary='Developer test, not generated model design.',preserved_rule_ids=[],released_rule_ids=[],alignment=[],conflicts=[],rejection_reason='',glyph_svg='<g><rect id="body" x="20" y="10" width="60" height="80" fill="#ddeeee"/><rect id="quantity" x="25" y="15" width="50" height="70" fill="#228899"/><line x1="0" x2="100" y1="50" y2="50" stroke="#203741"/></g>',layout=dict(kind='grid',columns=3,radius=220,order_field=d.get('order_field',''),parent_field='',start_field='',end_field='',source_field='',target_field=''),bindings=[dict(field=f,unit=d['units'][f],component_id='quantity',channel=channel,scale='signed' if channel=='signed_height' else 'linear',domain_min=-30 if channel=='signed_height' else 0,domain_max=200,range_min=0,range_max=40 if channel=='signed_height' else 65)],palette=['#228899','#ee9944','#6588aa'],annotations=['Developer fixture'])
 results=[]
 with tempfile.TemporaryDirectory(prefix='analogy-compiler-check-') as temp:
  temp=Path(temp)
  for dataset,kind in [('oil_stock','grid'),('oil_hierarchy','hierarchy'),('wind_projects','interval'),('signed_changes','grid'),('energy_flow','flow')]:
   d=datasets[dataset];s=scene(d,'signed_height' if dataset=='signed_changes' else 'fill_height');s['layout']['kind']=kind
   for k in ['parent_field','start_field','end_field','source_field','target_field']:s['layout'][k]=d.get(k,'')
   if kind=='flow':s['bindings'][0].update(component_id='edge',channel='stroke_width',range_max=12)
   folder=temp/dataset;out=compile_scene(s,d,cases[dataset],folder,'Developer verification fixture');checks=json.loads((folder/'checks.json').read_text());assert out and checks['all_checks_pass'],checks
   if kind=='hierarchy':assert checks['actual_edges']==6
   if kind=='interval':assert checks['actual_intervals']==5
   if kind=='flow':assert checks['actual_edges']==4
   results.append(dict(check=dataset,status='passed'))
  d=datasets['oil_stock'];s=scene(d);s['bindings'][0]['domain_max']=10
  folder=temp/'clipping';assert compile_scene(s,d,cases[d['id']],folder,'Fixture') is None
  results.append(dict(check='reject_clipping_domain',status='passed'))
  s=scene(d);s['glyph_svg']='<g><script>bad()</script></g>';folder=temp/'unsafe'
  assert compile_scene(s,d,cases[d['id']],folder,'Fixture') is None
  results.append(dict(check='reject_unsupported_executable_SVG',status='passed'))
  s=scene(d,'height');folder=temp/'height-origin';assert compile_scene(s,d,cases[d['id']],folder,'Fixture')
  marks={e.get('id'):e for e in ET.parse(folder/'scene.svg').iter() if e.get('id')}
  assert float(marks['r0-quantity'].get('y'))==15,'height must preserve SVG origin; fill_height alone preserves bottom'
  results.append(dict(check='height_keeps_declared_origin',status='passed'))
 p=ROOT/'build/intent_transfer/compiler_verification.json';p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(dict(scope='Developer end-to-end fixtures; excluded from all model experiment counts.',checks=results),indent=2))
 print(json.dumps(results))
if __name__=='__main__':main()
