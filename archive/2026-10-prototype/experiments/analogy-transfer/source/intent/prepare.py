"""Retrieve public references and prepare provenance-preserving experiment CSVs."""
import concurrent.futures, csv, hashlib, io, json, sys
from pathlib import Path
from datetime import datetime, timezone
import requests

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
def save(p,x):
 p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
def get(url):
 r=requests.get(url,timeout=70,headers={'User-Agent':'Mozilla/5.0 (public visualization research)'});r.raise_for_status();return r
def retrieve(r):
 r=dict(r)
 try:
  page=get(r['url']);data=get(r['image_url'])
  if not data.headers.get('Content-Type','').startswith('image/'):raise ValueError('not an image')
  suffix={ 'image/png':'.png','image/jpeg':'.jpg','image/webp':'.webp'}.get(data.headers['Content-Type'].split(';')[0],'.img')
  p=ROOT/'assets/intent-references'/(r['id']+suffix);p.write_bytes(data.content)
  r.update(local_image=str(p.relative_to(ROOT)),image_sha256=hashlib.sha256(data.content).hexdigest(),page_sha256=hashlib.sha256(page.content).hexdigest(),retrieved_at=datetime.now(timezone.utc).isoformat(),status='downloaded_pending_visual_inspection')
 except Exception as e:r.update(status='unavailable',error=str(e)[:200])
 return r

def main():
 research=json.loads((HERE/'research.json').read_text());old=json.loads((ROOT/'build/retrieved_sources.json').read_text())['references']
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:new=list(pool.map(retrieve,research['new_reference_candidates']))
 refs=[r for r in old if not r.get('synthetic_source')]+new
 refs.append(dict(id='user_tree',title='用户的树→油桶概念',creator='用户概念种子；不是外部作品',url=None,synthetic_source=True,description='A synthetic concept: one tree per region, tree size encodes nonnegative accumulated stock. No parent-child hierarchy is assumed.',status='synthetic_concept'))
 save(HERE/'references.json',refs)
 datasets=[];cases=[]
 def dataset(id,rows,units,task,kind,primary,**extra):
  path=HERE/'data'/(id+'.csv');path.parent.mkdir(exist_ok=True)
  with path.open('w',encoding='utf-8',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
  d=dict(id=id,csv=str(path.relative_to(ROOT)),synthetic=True,units=units,task=task,relation=kind,primary_fields=primary,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),**extra);datasets.append(d);return id
 def case(id,ref,data,vehicle,aliases,difficulty='compatible'):
  cases.append(dict(id=id,reference=ref,dataset=data,required_vehicle=vehicle,vehicle_aliases=aliases,difficulty=difficulty))
 stock=dataset('oil_stock',[dict(id=x,stock=v) for x,v in zip(['North','East','South','West'],[24,58,79,43])],{'stock':'million barrels'},'Compare regional stock on the same declared zero-based scale.','flat',['stock'])
 case('I01','user_tree',stock,'oil barrel',['barrel','oil drum'])
 hierarchy=dataset('oil_hierarchy',[dict(id=a,parent=b,stock=c) for a,b,c in [('Total','',150),('North','Total',90),('South','Total',60),('N1','North',40),('N2','North',50),('S1','South',25),('S2','South',35)]],{'stock':'million barrels'},'Show actual parent-child supply relationships and compare stock, distinguishing aggregate parents from leaves.','hierarchy',['stock'],parent_field='parent')
 case('I02','onezoom',hierarchy,'oil barrel',['barrel','oil drum'])
 intervals=dataset('wind_projects',[dict(id=f'P{i+1}',start=s,end=e,capacity=v) for i,(s,e,v) in enumerate([(2020,2024,28),(2021,2026,54),(2022,2025,38),(2023,2027,71),(2020,2023,19)])],{'start':'year','end':'year','capacity':'MW'},'Compare project lifetimes and capacity; retain exact interval endpoints.','interval',['capacity'],start_field='start',end_field='end')
 case('I03','poppy',intervals,'wind turbine',['turbine','windmill'])
 battery=dataset('battery_profiles',[dict(id=f'B{i+1}',energy=v,temp=t,chemistry=c) for i,(v,t,c) in enumerate([(42,22,'LFP'),(68,31,'NMC'),(55,27,'LFP'),(83,35,'NMC'),(36,18,'Sodium')])],{'energy':'kWh','temp':'degrees C','chemistry':'category'},'Compare battery energy and temperature separately and identify chemistry; never imply these units are interchangeable.','multivariate',['energy','temp','chemistry'])
 case('I04','filmflowers',battery,'battery',['battery','cell'])
 months=dataset('monthly_demand',[dict(id=f'M{i+1:02}',order=i+1,demand=v) for i,v in enumerate([38,42,55,63,72,81,88,85,69,54,45,40])],{'demand':'GWh','order':'month index'},'Read the annual seasonal pattern and compare monthly demand; month 12 connects to next year month 1 semantically.','cyclic',['demand'],order_field='order')
 case('I05','foodrhythm',months,'satellite',['satellite','orbital satellite'])
 flow=dataset('energy_flow',[dict(id=f'E{i+1}',source=a,target=b,energy=c) for i,(a,b,c) in enumerate([('Solar','Hub',45),('Wind','Hub',35),('Hub','Factory',50),('Hub','Homes',30)])],{'energy':'GWh'},'Show the directed discrete energy network and quantities; do not pretend it is a continuous wind field.','flow',['energy'],source_field='source',target_field='target')
 case('I06','windmap',flow,'pipeline valve',['valve','pipeline'],'cross_representation')
 signed=dataset('signed_changes',[dict(id=x,change=v) for x,v in zip(['North','East','South','West'],[18,-12,7,-23])],{'change':'million barrels'},'Compare signed net changes around an explicit zero; a negative value cannot be a negative liquid volume.','signed',['change'])
 case('I07','user_tree',signed,'oil barrel gauge',['barrel','oil drum'],'signed_conflict')
 case('I08','onezoom',stock,'oil barrel',['barrel','oil drum'],'topology_conflict')
 # A real public dataset, downloaded without replacing values by synthetic fixtures.
 nasa_url='https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.csv'
 try:
  raw=get(nasa_url).content;(HERE/'data/nasa_original.csv').write_bytes(raw)
  lines=raw.decode('utf-8-sig').splitlines();header=next(i for i,s in enumerate(lines) if s.startswith('Year,'))
  rows=[dict(id=r['Year'],year=int(r['Year']),anomaly=float(r['J-D'])) for r in csv.DictReader(lines[header:]) if r['Year'].isdigit() and 2015<=int(r['Year'])<=2024 and r['J-D'].strip()!='***']
  if len(rows)!=10:raise ValueError('expected ten complete annual values')
  nasa=dataset('nasa_2015_2024',rows,{'year':'year','anomaly':'degrees C relative to 1951-1980'},'Compare annual global temperature anomalies in chronological order; disclose the 1951-1980 baseline and zero anomaly.','ordered',['anomaly'],order_field='year',provenance=dict(url=nasa_url,raw_sha256=hashlib.sha256(raw).hexdigest(),transformation='Select 2015–2024; use annual J-D column without rounding or normalization',metadata_url='https://data.giss.nasa.gov/gistemp/'))
  datasets[-1]['synthetic']=False
  if any(r['id']=='stripes' and r.get('local_image') for r in refs):case('I09','stripes',nasa,'thermometer',['thermometer'],'real_data')
 except Exception as e:save(HERE/'data/nasa_unavailable.json',dict(error=str(e)))
 servers=dataset('server_hierarchy',[dict(id=a,parent=b,load=c) for a,b,c in [('Cluster','',84),('RackA','Cluster',48),('RackB','Cluster',36),('A1','RackA',19),('A2','RackA',29),('B1','RackB',21),('B2','RackB',15)]],{'load':'requests per second'},'Show organization and load with explicit hierarchy; do not invent links.','hierarchy',['load'],parent_field='parent')
 if any(r['id']=='writing' and r.get('local_image') for r in refs):case('I10','writing',servers,'server cabinet',['server','cabinet','rack'])
 if any(r['id']=='oddity' and r.get('local_image') for r in refs):case('I11','oddity',months,'mechanical gauge',['gauge','dial'],'sequence_to_cycle')
 notes=dataset('ordered_load',[dict(id=f'T{i+1}',order=i+1,load=v) for i,v in enumerate([12,35,22,56,43,61,29,18])],{'load':'kW','order':'sample index'},'Compare an ordered non-periodic sequence; do not connect the last sample to the first as if periodic.','ordered',['load'],order_field='order')
 if any(r['id']=='offstaff' and r.get('local_image') for r in refs):case('I12','offstaff',notes,'industrial piston',['piston','cylinder'],'noncyclic_sequence')
 save(HERE/'bundle.json',dict(references=refs,datasets=datasets,cases=cases,prepared_at=datetime.now(timezone.utc).isoformat(),note='Reference selection is curated, not a validated aesthetics benchmark. Synthetic fixtures are explicitly marked.'))
 print(json.dumps(dict(references=[{k:r.get(k) for k in ['id','status','local_image','error']} for r in new],cases=len(cases),datasets=len(datasets)),ensure_ascii=False,indent=2))
if __name__=='__main__':main()
