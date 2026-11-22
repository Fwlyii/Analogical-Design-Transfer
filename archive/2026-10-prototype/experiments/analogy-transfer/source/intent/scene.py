"""Bounded, executable glyph grammar. Executes model geometry, not a target-kind template.

The grammar deliberately cannot express every illustration. Unsupported designs
fail explicitly. The original scene and deterministic execution ledger are saved.
"""
import copy, csv, hashlib, html, json, math, os, re, shutil, subprocess
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[2]
NS='http://www.w3.org/2000/svg'
ET.register_namespace('',NS)
def node(tag,attrs=None,text=None):
 e=ET.Element('{'+NS+'}'+tag,{k:str(v) for k,v in (attrs or {}).items()})
 if text is not None:e.text=str(text)
 return e
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
def table(dataset):
 with (ROOT/dataset['csv']).open(encoding='utf-8',newline='') as f:rows=list(csv.DictReader(f))
 numeric={}
 for k in rows[0]:
  try:
   vals=[float(r[k]) for r in rows]
   if all(math.isfinite(v) for v in vals):numeric[k]=vals
  except (ValueError,TypeError):pass
 return rows,numeric
def profile(dataset):
 rows,nums=table(dataset)
 return dict(row_count=len(rows),fields=[dict(name=k,inferred_type='number' if k in nums else 'categorical',unit=dataset['units'].get(k,'identifier'),unique=len(set(r[k] for r in rows)),missing=sum(not r[k] for r in rows),**(dict(min=min(nums[k]),max=max(nums[k]),has_negative=min(nums[k])<0) if k in nums else {})) for k in rows[0]],relation_metadata={k:dataset[k] for k in ['relation','parent_field','start_field','end_field','source_field','target_field','order_field'] if k in dataset},inference_scope='Types and statistics inferred from CSV; task, units and relationships supplied as explicit metadata, not automatically discovered semantics.')

ALLOWED={'g','rect','path','circle','ellipse','line','polyline','polygon'}
ATTRS={'id','x','y','x1','x2','y1','y2','cx','cy','r','rx','ry','width','height','d','points','fill','stroke','stroke-width','stroke-linecap','stroke-linejoin','opacity','fill-opacity','stroke-opacity','transform'}
def glyph(text):
 if len(text)>24000:raise ValueError('glyph too large')
 if '<!' in text or '<?' in text:raise ValueError('XML declarations/entities forbidden')
 root=ET.fromstring(text)
 if root.tag.split('}')[-1]!='g':raise ValueError('glyph root must be g')
 ids=set()
 for e in root.iter():
  e.tag=e.tag.split('}')[-1]
  if e.tag not in ALLOWED:raise ValueError('unsupported glyph tag '+e.tag)
  for k,v in e.attrib.items():
   if k not in ATTRS or any(t in v.lower() for t in ['url(','javascript:','data:','http:','https:']):raise ValueError('unsafe/unsupported SVG attribute '+k)
  if e.get('id'):
   if e.get('id') in ids:raise ValueError('duplicate component id')
   ids.add(e.get('id'))
  # Bound components cannot conceal the executed channel behind a transform.
  if e.get('id') and e.get('transform'):raise ValueError('transformed bound components unsupported')
 if len(list(root.iter()))>160:raise ValueError('too many glyph primitives')
 return root

def compile_scene(scene,dataset,case,folder,attribution):
 folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
 compiler_hash=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
 previous=folder/'checks.json'
 if previous.exists():
  old=json.loads(previous.read_text());old_hash=old.get('compiler_sha256','initial-compiler')
  if old_hash!=compiler_hash:
   archive=folder/'render-history'/old_hash;archive.mkdir(parents=True,exist_ok=True)
   for name in ['scene.svg','scene.png','checks.json','execution.json']:
    if (folder/name).exists() and not (archive/name).exists():shutil.copy2(folder/name,archive/name)
 for name in ['scene.svg','scene.png','execution.json']:
  if (folder/name).exists():(folder/name).unlink()
 errors=[];ledger=[];edges=[];intervals=[];rows,nums=table(dataset)
 def check(ok,message):
  if not ok:errors.append(message)
 try:
  check(hashlib.sha256((ROOT/dataset['csv']).read_bytes()).hexdigest()==dataset['sha256'],'source CSV hash changed since dataset preparation')
  check(scene['target_id']==dataset['id'],'target_id differs from supplied dataset')
  check(any(a in scene['vehicle_name'].lower() for a in case['vehicle_aliases']),'vehicle name does not satisfy required new imagery (text proxy only)')
  if scene['decision']=='reject':
   write(folder/'checks.json',dict(rendered=False,rejected=True,errors=errors,reason=scene['rejection_reason'],data_fidelity='not_applicable'));return None
  base=glyph(scene['glyph_svg']);layout=scene['layout'];kind=layout['kind'];bindings=scene['bindings'];palette=scene['palette']
  check(len(palette)>=3 and all(re.fullmatch(r'#[0-9a-fA-F]{6}',p) for p in palette),'palette must contain at least three hex colors')
  lookup={e.get('id'):e for e in base.iter() if e.get('id')}
  bound={b['field'] for b in bindings}
  for f in dataset['primary_fields']:check(f in bound,'primary field has no executable encoding: '+f)
  for b in bindings:
   f=b['field'];ch=b['channel'];comp=b['component_id']
   check(f in rows[0],'unknown field '+f);check(b['unit']==dataset['units'].get(f),'unit differs from metadata: '+f)
   check(comp in lookup or (comp=='edge' and kind=='flow'),'unknown glyph component '+comp)
   if f not in rows[0]:continue
   if ch=='color':
    if b['scale']=='categorical':check(len(set(r[f] for r in rows))<=len(palette),'insufficient categorical palette')
    else:check(f in nums and b['domain_max']>b['domain_min'],'invalid numerical color scale')
   else:
    check(f in nums,'non-numeric size field '+f)
    check(b['domain_max']>b['domain_min'],'non-increasing domain '+f)
    check(0<=b['range_min']<=b['range_max']<=100,'range outside supported 0..100 geometry')
    if f in nums:check(min(nums[f])>=b['domain_min'] and max(nums[f])<=b['domain_max'],'domain clips values: '+f)
    if ch in {'height','width','fill_height','radius','stroke_width'}:
     check(b['domain_min']==0 and b['range_min']==0,'magnitude channel needs a zero baseline: '+f)
    if ch=='radius':check(b['scale']=='area','circle radius must use area scale')
    if ch in {'signed_height','signed_width'}:check(b['scale']=='signed' and b['range_min']==0 and b['range_max']<=45,'signed channel needs signed scale and zero-centered extent <=45')
    if comp in lookup:
     tag=lookup[comp].tag
     check((ch in {'height','width','fill_height','signed_height','signed_width'} and tag=='rect') or (ch=='radius' and tag=='circle') or ch=='stroke_width','channel/component type mismatch')
     if ch=='fill_height':check(b['range_max']<=float(lookup[comp].get('height','0')),'fill exceeds glyph container height')
  rel=dataset['relation']
  if rel=='hierarchy':check(kind=='hierarchy' and layout['parent_field']==dataset['parent_field'],'required parent-child topology is missing')
  if rel=='interval':check(kind=='interval' and layout['start_field']==dataset['start_field'] and layout['end_field']==dataset['end_field'],'required interval encoding missing')
  if rel=='flow':check(kind=='flow' and layout['source_field']==dataset['source_field'] and layout['target_field']==dataset['target_field'],'required directed flow fields missing')
  if rel=='signed':check(any(b['channel'] in {'signed_height','signed_width'} for b in bindings),'signed target needs supported zero-centered size encoding')
  if rel in {'cyclic','ordered'}:check(layout['order_field']==dataset['order_field'],'temporal/order field not declared')
  if rel=='ordered':check(kind!='radial','non-periodic ordered fixture cannot imply cyclic closure in this pilot')
  if errors:raise ValueError('scene constraint failures')
  svg=node('svg',{'width':1400,'height':960,'viewBox':'0 0 1400 960'})
  background=node('rect',{'width':1400,'height':960,'fill':'#f8f6ef'});svg.append(background)
  style=node('style',text='text{font-family:"Noto Sans CJK SC",sans-serif;fill:#203741}');svg.append(style)
  def text(x,y,s,size=16,anchor='start'):
   svg.append(node('text',{'x':x,'y':y,'font-size':size,'text-anchor':anchor},s))
  text(48,48,scene['title'],28);text(48,79,dataset['task'][:155],14)
  text(48,106,'新意象 / New carrier: '+scene['vehicle_name'],16)
  positions={};row_order=list(range(len(rows)))
  if layout['order_field']:
   f=layout['order_field'];check(f in rows[0],'unknown order field')
   if f in nums:row_order.sort(key=lambda i:nums[f][i])
   else:row_order.sort(key=lambda i:rows[i][f])
  n=len(rows)
  if kind in {'row','grid'}:
   cols=n if kind=='row' else layout['columns'];check(1<=cols<=12,'columns must be between 1 and 12')
   if not 1<=cols<=12:raise ValueError('invalid columns')
   levels=math.ceil(n/cols)
   for rank,i in enumerate(row_order):positions[i]=(100+(rank%cols)*1180/max(1,cols-1) if cols>1 else 650,220+(rank//cols)*420/max(1,levels-1))
  elif kind=='radial':
   radius=layout['radius'];check(140<=radius<=255,'radial radius must be 140..255')
   for rank,i in enumerate(row_order):
    a=-math.pi/2+2*math.pi*rank/n;positions[i]=(700+radius*math.cos(a),405+radius*math.sin(a))
  elif kind=='hierarchy':
   pf=layout['parent_field'];index={r['id']:i for i,r in enumerate(rows)};depth={}
   def level(i,seen):
    if i in seen:raise ValueError('parent cycle')
    parent=rows[i][pf]
    if not parent:return 0
    if parent not in index:raise ValueError('unknown parent')
    return 1+level(index[parent],seen|{i})
   for i in range(n):depth[i]=level(i,set())
   for d in sorted(set(depth.values())):
    group=[i for i in range(n) if depth[i]==d]
    for k,i in enumerate(group):positions[i]=(140+k*1100/max(1,len(group)-1) if len(group)>1 else 700,195+d*190)
   for i,r in enumerate(rows):
    if r[pf]:edges.append(dict(source=r[pf],target=r['id'],value=None))
  elif kind=='interval':
   sf,ef=layout['start_field'],layout['end_field'];lo=min(nums[sf]);hi=max(nums[ef]);check(hi>lo,'empty interval axis')
   for i,r in enumerate(rows):
    a,b=float(r[sf]),float(r[ef]);check(a<=b,'reversed interval')
    x1=150+(a-lo)/(hi-lo)*1050;x2=150+(b-lo)/(hi-lo)*1050;y=180+i*100
    positions[i]=(x2,y);svg.append(node('line',{'x1':x1,'x2':x2,'y1':y,'y2':y,'stroke':palette[0],'stroke-width':5}))
    text(x1,y-12,str(r[sf]),13);text(x2+20,y-12,str(r[ef]),13)
    intervals.append(dict(id=r['id'],start=a,end=b,x1=x1,x2=x2,axis_min=lo,axis_max=hi))
  elif kind=='flow':
   sf,tf=layout['source_field'],layout['target_field'];names=sorted(set(r[sf] for r in rows)|set(r[tf] for r in rows));levels={name:0 for name in names}
   for _ in names:
    changed=False
    for r in rows:
     if levels[r[tf]]<levels[r[sf]]+1:levels[r[tf]]=levels[r[sf]]+1;changed=True
    if not changed:break
   else:raise ValueError('flow graph cycle unsupported')
   nodes={}
   for lev in sorted(set(levels.values())):
    group=[x for x in names if levels[x]==lev]
    for j,name in enumerate(group):nodes[name]=(160+lev*1000/max(1,max(levels.values())),230+j*270)
   for name,(x,y) in nodes.items():
    group=node('g',{'transform':f'translate({x-50},{y-50})'});group.append(copy.deepcopy(base));svg.append(group);text(x,y+70,name,17,'middle')
   defs=node('defs');marker=node('marker',{'id':'arrow','viewBox':'0 0 10 10','refX':9,'refY':5,'markerWidth':6,'markerHeight':6,'orient':'auto-start-reverse'});marker.append(node('path',{'d':'M0,0 L10,5 L0,10 Z','fill':palette[0]}));defs.append(marker);svg.append(defs)
   for i,r in enumerate(rows):
    a,b=nodes[r[sf]],nodes[r[tf]];line=node('line',{'x1':a[0]+48,'y1':a[1],'x2':b[0]-48,'y2':b[1],'stroke':palette[0],'marker-end':'url(#arrow)'})
    for bind in bindings:
     if bind['component_id']!='edge':raise ValueError('flow quantities must bind edge; node quantities need a separate dataset')
     if bind['channel']!='stroke_width':raise ValueError('flow edge only supports stroke_width')
     v=float(r[bind['field']]);width=v/bind['domain_max']*bind['range_max'];line.set('stroke-width',str(width));ledger.append(dict(row_id=r['id'],field=bind['field'],value=v,channel='stroke_width',component='edge',actual=width,expected=width,element_id=f'edge-{i}'))
    line.set('id',f'edge-{i}');svg.append(line);text((a[0]+b[0])/2,(a[1]+b[1])/2-14,' | '.join(f'{r[z]} {dataset["units"][z]}' for z in dataset['primary_fields']),14,'middle')
    edges.append(dict(source=r[sf],target=r[tf],id=r['id']))
  else:raise ValueError('unsupported layout '+kind)
  if errors:raise ValueError('layout constraint failures')
  if kind=='hierarchy':
   ids={r['id']:i for i,r in enumerate(rows)}
   for edge in edges:
    a,b=positions[ids[edge['source']]],positions[ids[edge['target']]]
    svg.append(node('line',{'x1':a[0],'y1':a[1]+45,'x2':b[0],'y2':b[1]-45,'stroke':'#8399a0','stroke-width':2,'data-source':edge['source'],'data-target':edge['target']}))
  glyph_scale=min(1.8,1180/max(1,n)/150) if kind=='row' else min(1.5,1180/max(1,layout['columns'])/170) if kind=='grid' else 1.0
  for i,(cx,cy) in positions.items():
   group=copy.deepcopy(base);elements={e.get('id'):e for e in group.iter() if e.get('id')}
   for b in bindings:
    e=elements[b['component_id']];f=b['field'];ch=b['channel'];v=rows[i][f];lo=b['domain_min'];hi=b['domain_max'];r0=b['range_min'];r1=b['range_max'];eid=f'r{i}-{b["component_id"]}'
    if ch=='color':
     if b['scale']=='categorical':categories=sorted(set(r[f] for r in rows));out=palette[categories.index(v)]
     else:
      ratio=(float(v)-lo)/(hi-lo);out=palette[min(len(palette)-1,int(ratio*len(palette)))]
     e.set('fill',out);attr='fill';expected=out;actual=out
    else:
     v=float(v)
     if ch in {'signed_height','signed_width'}:out=abs(v)/max(abs(lo),abs(hi))*r1
     else:
      fraction=(v-lo)/(hi-lo);out=r0+(r1-r0)*(math.sqrt(fraction) if b['scale']=='area' else fraction)
     if ch=='fill_height':
      bottom=float(e.get('y','0'))+float(e.get('height','0'));e.set('y',str(bottom-out));e.set('height',str(out));attr='height'
     elif ch=='height':e.set('height',str(out));attr='height'
     elif ch=='signed_height':e.set('y',str(50-out if v>=0 else 50));e.set('height',str(out));attr='height'
     elif ch=='signed_width':e.set('x',str(50 if v>=0 else 50-out));e.set('width',str(out));attr='width'
     elif ch=='width':e.set('width',str(out));attr='width'
     elif ch=='radius':e.set('r',str(out));attr='r'
     elif ch=='stroke_width':e.set('stroke-width',str(out));attr='stroke-width'
     else:raise ValueError('unknown channel')
     actual=float(e.get(attr));expected=out
    # Per row/component ids remain unique; multiple channel bindings share the id.
    e.set('id',eid)
    ledger.append(dict(row_id=rows[i]['id'],field=f,value=v,channel=ch,component=b['component_id'],element_id=eid,attribute=attr,actual=actual,expected=expected,domain=[lo,hi],range=[r0,r1],scale=b['scale']))
   for name,e in elements.items():e.set('id',f'r{i}-{name}')
   container=node('g',{'transform':f'translate({cx-50*glyph_scale},{cy-50*glyph_scale}) scale({glyph_scale})'});container.append(group);svg.append(container)
   text(cx,cy+50*glyph_scale+25,rows[i]['id'],15,'middle')
   # Numeric labels are linked to the same CSV; they do not replace visual encoding checks.
   label=' | '.join(f'{rows[i][f]} {dataset["units"][f]}' for f in dataset['primary_fields'])
   text(cx,cy+50*glyph_scale+46,label,12,'middle')
  # Fit the presentation to the actual layout. Uniform glyph scaling never
  # changes relative data mappings or chooses a different model design.
  bottom=max((p[1]+50*glyph_scale+46 for p in positions.values()),default=590)
  y=bottom+54
  for b in bindings:
   s=f'{b["field"]} [{b["unit"]}] → {b["component_id"]}.{b["channel"]}; scale={b["scale"]}; domain={b["domain_min"]}..{b["domain_max"]}; range={b["range_min"]}..{b["range_max"]}'
   text(48,y,s,13);y+=21
  for s in scene['annotations'][:2]:text(48,y,s[:165],13);y+=20
  text(48,y+24,('合成测试数据 / Synthetic fixture' if dataset['synthetic'] else 'Real data: NASA GISTEMP; annual J-D; 1951–1980 baseline'),13)
  text(48,y+49,'Reference credit: '+attribution[:170],12)
  canvas_height=math.ceil(y+70);svg.set('height',str(canvas_height));svg.set('viewBox',f'0 0 1400 {canvas_height}');background.set('height',str(canvas_height))
  path=folder/'scene.svg';ET.ElementTree(svg).write(path,encoding='unicode',xml_declaration=False)
  # Read back actual attributes from saved SVG, not just the pre-write ledger.
  parsed=ET.parse(path);em={e.get('id'):e for e in parsed.iter() if e.get('id')}
  for x in ledger:
   attr=x.get('attribute','stroke-width');got=em[x['element_id']].get(attr);expected=x['expected']
   check(got==expected if isinstance(expected,str) else math.isclose(float(got),expected,rel_tol=1e-8,abs_tol=1e-8),'serialized geometry differs from executed binding')
  check(len(ledger)==len(rows)*len(bindings),'incomplete binding coverage')
  write(folder/'execution.json',dict(bindings=ledger,edges=edges,intervals=intervals,source_csv=dataset['csv'],source_sha256=dataset['sha256'],uniform_glyph_scale=glyph_scale,canvas_height=canvas_height,compiler_sha256=compiler_hash,scope='Verifies grammar execution, units, domains and required topology; does not prove readability, semantic analogy or originality.'))
  config=ROOT/'build/intent_transfer/fonts.conf';config.parent.mkdir(parents=True,exist_ok=True)
  config.write_text('<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><dir>'+str(ROOT/'assets/fonts')+'</dir><include ignore_missing="yes">/etc/fonts/fonts.conf</include></fontconfig>')
  env=dict(os.environ,FONTCONFIG_FILE=str(config));subprocess.run(['rsvg-convert','-o',str(folder/'scene.png'),str(path)],env=env,check=True,timeout=60,capture_output=True)
  write(folder/'checks.json',dict(rendered=True,rejected=False,all_checks_pass=not errors,errors=errors,executed_bindings=len(ledger),actual_edges=len(edges),actual_intervals=len(intervals),vehicle_text_proxy=True,visual_vehicle_checked=False,compiler_sha256=compiler_hash))
  return folder/'scene.png'
 except Exception as e:
  if str(e) not in errors:errors.append(type(e).__name__+': '+str(e))
  write(folder/'checks.json',dict(rendered=False,rejected=False,all_checks_pass=False,errors=errors,executed_bindings=len(ledger)))
  return None
