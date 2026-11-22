"""Finite model experiment queue using the user's existing Codex CLI login.

Codex is a structured, tool-disabled inference subprocess here. The Python
controller owns scheduling, files, verification and rendering. No credentials
are read by this program. Completed jobs are resumable.
"""
from __future__ import annotations
import argparse
import collections
import fcntl
import hashlib
import html
import json
import os
import random
import re
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'build/codex_batch'
SOURCE=ROOT/'source'
CN=timezone(timedelta(hours=8))
STOP=threading.Event()
LOCK=threading.Lock()
CONDITIONS=['direct_reference','noun_swap','fixed_relation','relation_redesign','data_first']
TITLES={'direct_reference':'参考图直接提示','noun_swap':'只换意象的对照','fixed_relation':'固定来源关系','relation_redesign':'数据约束的关系重设计','data_first':'无参考的数据优先设计'}
CASES=[
 ('C01','user_tree','oil_stock','compatible'),
 ('C02','poppy','energy_projects','compatible'),
 ('C03','filmflowers','battery_profiles','compatible'),
 ('C04','foodrhythm','monthly_demand','compatible'),
 ('C05','onezoom','supply_hierarchy','compatible'),
 ('C06','windmap','energy_flow','weak_cross_representation'),
 ('C07','user_tree','signed_changes','signed_conflict'),
 ('C08','onezoom','oil_stock','topology_conflict'),
 ('C09','poppy','monthly_demand','periodicity_conflict'),
 ('C10','filmflowers','energy_projects','partial_relation')]

def now():return datetime.now(CN).isoformat(timespec='seconds')
def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def write(p,d):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix(p.suffix+'.tmp')
 tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(p)
def obj(properties):return {'type':'object','additionalProperties':False,'properties':properties,'required':list(properties)}
S={'type':'string'};N={'type':'number'};I={'type':'integer'};B={'type':'boolean'}
def arr(item=S):return {'type':'array','items':item}
FAMILY={'type':'string','enum':['stock','interval','hierarchy','cyclic','flow','multivariate','signed','unknown']}
SCHEMAS={
 'extract':obj({'source_title':S,'relation_family':FAMILY,'relationships':arr(),'visual_encodings':arr(),
  'visible_evidence':arr(),'uncertainties':arr(),'transferable_ideas':arr(),'surface_features_to_release':arr(),
  'confidence':{'type':'string','enum':['low','medium','high']}}),
 'plan':obj({'decision':{'type':'string','enum':['transfer','reconstruct','reject']},'target_relation':FAMILY,
  'vehicle':S,'visual_parts':arr(),'retained_relationships':arr(),'released_elements':arr(),'conflicts':arr(),
  'field_channel_bindings':arr(obj({'field':S,'component':S,'channel':S,'scale':S,'reason':S})),
  'data_bindings':arr(obj({'label':S,'value':N})),
  'topology':arr(obj({'from_index':I,'to_index':I})),
  'intervals':arr(obj({'label':S,'start':N,'end':N})),
  'design_summary':S,'necessary_reconstruction':S,'rejection_reason':S,'image_prompt':S}),
 'audit':obj({'source_relationship_reuse':{'type':'string','enum':['clear','partial','absent','not_applicable','uncertain']},
  'target_data_fit':{'type':'string','enum':['compatible','incompatible','uncertain']},'data_errors':arr(),
  'relationship_errors':arr(),'representation_differences':arr(),'readability_concerns':arr(),
  'conflicts_recognized':B,'verdict':{'type':'string','enum':['viable_concept','needs_revision','reject']},'rationale':S})}

def validate(x,s,path='$'):
 typ=s['type']
 if typ=='object':
  if not isinstance(x,dict):raise ValueError(path+' must be object')
  if set(x)!=set(s['required']):raise ValueError(path+' object keys do not match schema')
  for k,v in x.items():validate(v,s['properties'][k],path+'.'+k)
 elif typ=='array':
  if not isinstance(x,list):raise ValueError(path+' must be array')
  for i,v in enumerate(x):validate(v,s['items'],path+f'[{i}]')
 elif typ=='string' and not isinstance(x,str):raise ValueError(path+' must be string')
 elif typ=='boolean' and type(x) is not bool:raise ValueError(path+' must be boolean')
 elif typ=='integer' and type(x) is not int:raise ValueError(path+' must be integer')
 elif typ=='number' and (not isinstance(x,(int,float)) or isinstance(x,bool)):raise ValueError(path+' must be number')
 if 'enum' in s and x not in s['enum']:raise ValueError(path+' invalid enum')

class Controller:
 def __init__(self,args):
  self.args=args;OUT.mkdir(parents=True,exist_ok=True);(OUT/'jobs').mkdir(exist_ok=True)
  self.catalog=read(ROOT/'build/retrieved_sources.json');self.refs={r['id']:r for r in self.catalog['references']}
  self.targets={t['id']:t for t in read(SOURCE/'targets.json')}
  self.started=time.monotonic();self.child=None;self.completed=[];self.failures=[];self.calls=0
  self.state={'status':'initializing','mode':'codex_cli_chatgpt_login','started_at':now(),'completed':0,
    'planned':6+len(CASES)*len(CONDITIONS)*2+len(CASES)*len(CONDITIONS),
    'model_calls_this_run':0,'call_cap':190,'max_hours':args.max_hours,
    'method_scope':'model image extraction and design planning; shared deterministic renderer; no image-generation API',
    'progress_file':'build/codex_batch/status.json','gallery':'build/codex_batch/gallery.html'}
  self.lockfile=(OUT/'queue.lock').open('w')
  try:fcntl.flock(self.lockfile,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except BlockingIOError:raise SystemExit('A Codex experiment queue is already running.')
  for name,s in SCHEMAS.items():write(SOURCE/('codex_'+name+'_schema.json'),s)
  config=Path(os.environ.get('CODEX_HOME',str(Path.home()/'.codex')))/'config.toml'
  text=config.read_text(encoding='utf-8') if config.exists() else ''
  self.state['configured_model']=self.setting(text,'model')
  self.state['configured_reasoning_effort']=self.setting(text,'model_reasoning_effort')
  auth=subprocess.run(['codex','login','status'],capture_output=True,text=True,timeout=20)
  self.state['login_status']=auth.stdout.strip() or auth.stderr.strip()
  self.state['cli_version']=subprocess.run(['codex','--version'],capture_output=True,text=True,timeout=20).stdout.strip()
  self.save(status='running',phase='starting')
 @staticmethod
 def setting(text,key):
  m=re.search(r'^'+re.escape(key)+r'\s*=\s*"([^"]+)"',text,re.M);return m.group(1) if m else 'CLI default'
 def save(self,**kw):
  with LOCK:
   self.state.update(kw,updated_at=now(),completed=len(self.completed),failed=len(self.failures),model_calls_this_run=self.calls)
   write(OUT/'status.json',self.state)
 def event(self,stage,**kw):
  row=dict(time=now(),stage=stage,**kw)
  with (OUT/'events.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(row,ensure_ascii=False)+'\n')
  print(json.dumps(row,ensure_ascii=False),flush=True)
 def heartbeat(self):
  while not STOP.wait(30):self.save(heartbeat_at=now())
 def check_budget(self):
  if STOP.is_set():raise InterruptedError('Stopped by signal or STOP file')
  if (OUT/'STOP').exists():raise InterruptedError('STOP file found')
  if time.monotonic()-self.started>self.args.max_hours*3600:raise TimeoutError('Wall-clock budget reached; resume to continue remaining jobs')
  if self.calls>=190:raise TimeoutError('Finite model call cap reached')
 def invoke(self,job_id,kind,prompt,image=None,meta=None):
  self.check_budget();folder=OUT/'jobs'/job_id;folder.mkdir(parents=True,exist_ok=True)
  result=folder/'result.json';schema=SCHEMAS[kind]
  signature=hashlib.sha256((prompt+json.dumps(schema,sort_keys=True)+self.state['configured_model']+self.state['configured_reasoning_effort']).encode())
  if image:signature.update(Path(image).read_bytes())
  fingerprint=signature.hexdigest()
  mpath=folder/'meta.json'
  if result.exists() and mpath.exists():
   old=read(mpath)
   if old.get('status')=='succeeded' and old.get('input_sha256')==fingerprint:
    x=read(result);validate(x,schema);self.completed.append(dict(id=job_id,kind=kind,**(meta or {})))
    self.save(phase=kind,current_job=job_id,last_completed=job_id);self.event('cache_hit',job=job_id);return x
  (folder/'prompt.txt').write_text(prompt,encoding='utf-8')
  cmd=['codex','exec','--skip-git-repo-check','--ephemeral','--sandbox','read-only',
   '--disable','apps','--disable','shell_tool','--disable','multi_agent',
   '--json','--color','never','-C',str(ROOT),'--output-schema',str(SOURCE/('codex_'+kind+'_schema.json')),
   '--output-last-message',str(result)]
  if image:cmd += ['--image',str(image)]
  cmd += ['-']
  initial=dict(job_id=job_id,kind=kind,input_sha256=fingerprint,configured_model=self.state['configured_model'],
    reasoning_effort=self.state['configured_reasoning_effort'],image=str(Path(image).relative_to(ROOT)) if image else None,
    auth='existing Codex login; no credential extraction',**(meta or {}))
  last_error='unknown failure'
  for attempt in [1,2]:
   self.check_budget();self.calls+=1
   self.save(phase=kind,current_job=job_id,current_attempt=attempt)
   write(mpath,dict(initial,status='running',attempt=attempt,started_at=now()))
   self.event('model_call_started',job=job_id,kind=kind,attempt=attempt)
   started=time.monotonic()
   with (folder/f'events-{attempt}.jsonl').open('w',encoding='utf-8') as log,(folder/f'stderr-{attempt}.log').open('w',encoding='utf-8') as err:
    self.child=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=log,stderr=err,text=True,encoding='utf-8',start_new_session=True)
    try:
     self.child.communicate(prompt,timeout=min(900,max(10,int(self.args.max_hours*3600-(time.monotonic()-self.started)))))
     if self.child.returncode!=0:raise RuntimeError('Codex exited '+str(self.child.returncode))
     x=read(result);validate(x,schema)
     usage={};actual_model=None
     for line in (folder/f'events-{attempt}.jsonl').read_text(encoding='utf-8').splitlines():
      try:
       e=json.loads(line)
       if e.get('usage'):usage=e['usage']
       if e.get('model'):actual_model=e['model']
      except ValueError:pass
     write(mpath,dict(initial,status='succeeded',attempt=attempt,completed_at=now(),elapsed_s=round(time.monotonic()-started,3),usage=usage,reported_model=actual_model))
     self.completed.append(dict(id=job_id,kind=kind,**(meta or {})));self.save(last_completed=job_id)
     self.event('model_call_succeeded',job=job_id,elapsed_s=round(time.monotonic()-started,2));return x
    except subprocess.TimeoutExpired:
     os.killpg(self.child.pid,signal.SIGTERM);self.child.wait(timeout=15);last_error='per-job timeout'
    except Exception as e:last_error=type(e).__name__+': '+str(e)[:220]
    finally:self.child=None
   error_text=(folder/f'stderr-{attempt}.log').read_text(encoding='utf-8')[-8000:]
   event_text=(folder/f'events-{attempt}.jsonl').read_text(encoding='utf-8')[-8000:]
   self.event('model_call_failed',job=job_id,error=last_error)
   if any(s in (error_text+event_text).lower() for s in ['rate limit','usage limit','429','quota exceeded']):
    self.save(phase='rate_limit_backoff',retry_after_s=300)
    if STOP.wait(300):raise InterruptedError('stopped during backoff')
   elif attempt==1:
    if STOP.wait(10):raise InterruptedError('stopped during retry')
  write(mpath,dict(initial,status='failed',error=last_error,completed_at=now()))
  self.failures.append(dict(id=job_id,kind=kind,error=last_error));self.save()
  raise RuntimeError(job_id+': '+last_error)

 def extraction(self,ref):
  return self.invoke('extract_'+ref['id'],'extract',
   'You are a vision analyst in a bounded research experiment. Do not call tools, inspect files, browse, or run commands. '
   'Analyze ONLY the attached public reference image and return the requested JSON. Do not reproduce its composition. '
   'Distinguish visible legend evidence from uncertain interpretation. Do not invent values, encodings or author intent. '
   'Extract entity relationships and encoding mechanisms that could transfer to another dataset, and the surface features that should be released. '
   'Use English for compact structured fields. Source attribution: '+json.dumps({k:ref.get(k) for k in ['title','creator','url']},ensure_ascii=False),
   image=ROOT/ref['local_image'],meta={'reference':ref['id']})

 def plan_prompt(self,case,condition,repeat,extraction):
  cid,rid,tid,difficulty=case;t=self.targets[tid];ref=self.refs[rid]
  common='You are producing a visualization design plan for an actual model experiment. Do not use tools, files, web search or code execution. '
  common+='Return only the requested structured JSON. Target values below are synthetic experimental fixtures, not real observations. '
  common+='Preserve every input value and label, signs, units, intervals, and edges. data_bindings must include each quantity once in input order. '
  common+='topology must copy directed input edges exactly for graph datasets, otherwise be empty. intervals must copy all labelled start/end pairs when present, otherwise be empty. '
  common+='A rejection still records exact data_bindings; use an empty image_prompt when rejecting. Each quantitative channel needs a named scale and baseline. '
  common+='Never claim copyright clearance or guaranteed originality. Create fresh visual expression and preserve attribution. '
  instructions={
   'direct_reference':'Use the reference image as inspiration to design a visualization for the new target data. Choose an appropriate new subject or carrier and explain the resulting design.',
   'noun_swap':'Experimental baseline: retain the source spatial/encoding organization and replace its imagery with a new target-related vehicle. Do not copy distinctive original marks, text, palette or exact composition. State conflicts rather than altering values.',
   'fixed_relation':'Preserve the extracted source relational invariant. Find a new carrier that instantiates that invariant for the target. If the source relation cannot express the target task, reject rather than changing the invariant or data.',
   'relation_redesign':'First derive typed target-data constraints, then align source roles and relations. Explicitly classify source relations as essential or optional. Keep useful relations and selectively reconstruct incompatible optional ones with the smallest justified change. Explain both continuity and divergence. Reject only when the essential task cannot be met.',
   'data_first':'Design directly from the target data and task. No reference design is supplied in this condition. Choose a meaningful carrier and explain a readable new design.'}
  payload={'task_id':cid,'generation_repetition':repeat,'target':t}
  if condition!='data_first':
   if rid=='user_tree':payload['reference']={'source':'user conceptual example, not an author artwork','assumption':'a synthetic tree glyph uses size to express nonnegative accumulated stock; a branching hierarchy is a separate interpretation'}
   else:
    payload['source_attribution']={k:ref.get(k) for k in ['title','creator','url']}
    if condition in {'fixed_relation','relation_redesign'}:payload['extracted_reference']=extraction
  return common+'\nCondition instructions: '+instructions[condition]+'\nInputs:\n'+json.dumps(payload,ensure_ascii=False)

 def verify(self,plan,target):
  expected=list(zip(target['labels'],target['values']))
  actual=[(x['label'],x['value']) for x in plan['data_bindings']]
  expected_edges=[tuple(e) for e in target.get('edges',[])] if target['kind'] in {'flow','hierarchy'} else []
  edges=[(e['from_index'],e['to_index']) for e in plan['topology']]
  intervals=[(x['label'],x['start'],x['end']) for x in plan['intervals']]
  expected_intervals=list(zip(target['labels'],target.get('start',[]),target.get('end',[]))) if 'start' in target else []
  checks={'exact_data_bindings':actual==expected,'exact_directed_edges':sorted(edges)==sorted(expected_edges),
          'exact_intervals':intervals==expected_intervals,'declared_target_relation':plan['target_relation']==target['kind']}
  checks['all_checks_pass']=all(checks.values());return checks

 def render_preview(self,job,plan,ref,target):
  import run_pipeline as renderer
  accepted=plan['decision']!='reject'
  # This preview uses the SAME finite renderer for every condition. Model plans
  # are not silently corrected: preservation checks remain separate and raw
  # model data are retained. The display uses canonical target values.
  available=renderer.CAPABILITIES
  tokens=set(re.findall('[a-z]+',plan['vehicle'].lower()))
  aliases={'oil':'barrel','tank':'reservoir','drum':'barrel','turbines':'turbine','network':'pipeline','batteries':'battery','orbital':'orbit','solar':'orbit'}
  carrier=next((k for k in available if k in tokens),None)
  if carrier is None:carrier=next((v for k,v in aliases.items() if k in tokens),renderer.NEW_VEHICLE[target['kind']])
  p={'kind':target['kind'],'vehicle':carrier,'rejected':not accepted,'reason':plan['rejection_reason'],'area_calibrated':True}
  svg=renderer.render(ref,target,'data_first',7,p)
  svg=svg.replace('按新数据独立设计',TITLES[job['condition']])
  svg=svg.replace('全部输出几何由本实验重新绘制。','共享程序渲染预览；按目标值绘制，不代表模型数值输出已通过。')
  svg=svg.replace('</svg>','<desc>'+html.escape('Model-proposed vehicle: '+plan['vehicle']+'. Preview uses shared finite renderer: '+carrier+'. Raw model plan and preservation checks are authoritative.')+'</desc></svg>')
  dest=OUT/'jobs'/job['id']/'preview.svg';dest.write_text(svg,encoding='utf-8')
  return dict(path=str(dest.relative_to(OUT)),model_vehicle=plan['vehicle'],rendered_vehicle=carrier,
              shared_renderer=True,canonical_data_used=True,model_image_generation=False)

 def refresh_report(self):
  jobs=[]
  for p in sorted((OUT/'jobs').glob('*/meta.json')):
   m=read(p)
   if m.get('status')=='succeeded':
    row=dict(m,result_path=str((p.parent/'result.json').relative_to(OUT)))
    if (p.parent/'checks.json').exists():row['checks']=read(p.parent/'checks.json')
    if (p.parent/'preview.json').exists():row['preview']=read(p.parent/'preview.json')
    jobs.append(row)
  write(OUT/'results.json',{'updated_at':now(),'jobs':jobs,'status':self.state})
  summary=[]
  for cond in CONDITIONS:
   group=[j for j in jobs if j.get('kind')=='plan' and j.get('condition')==cond]
   rejected=sum(read(OUT/j['result_path'])['decision']=='reject' for j in group)
   summary.append({'condition':cond,'completed_plans':len(group),'rejections':rejected,
     'binding_checks_pass':sum(j.get('checks',{}).get('all_checks_pass',False) for j in group)})
  write(OUT/'summary.json',{'updated_at':now(),'conditions':summary,'note':'Actual Codex model outputs; automatic checks test declared bindings, not creativity. Shared renderer previews cannot establish model fidelity.'})
  parts=['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Codex 类比设计模型实验</title>',
   '<style>body{font:16px/1.65 system-ui;background:#f8f6ef;color:#233b49;margin:0}main{max-width:1250px;margin:auto;padding:32px}article{background:white;border:1px solid #dbe2dc;border-radius:10px;padding:18px;margin:16px 0}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:18px}img{width:100%}a{color:#176d7c}pre{white-space:pre-wrap}small{color:#536a76}table{width:100%;border-collapse:collapse}td,th{padding:8px;border-bottom:1px solid #ccc;text-align:left}</style><main><h1>Codex 类比设计模型实验</h1>',
   '<p>通过本机 Codex CLI 的现有登录调用模型，逐项保存参考理解、设计计划和独立调用的复核意见。此页随任务完成更新。</p>',
   f'<p>当前模型配置：{html.escape(self.state["configured_model"])}；推理配置：{html.escape(self.state["configured_reasoning_effort"])}；最后更新：{now()}</p>',
   '<p><a href="status.json">实时状态</a> · <a href="results.json">完整模型输出索引</a> · <a href="../../CODEX_BATCH.md">实验与后台说明</a></p>',
   '<p>预览使用共同的有限部件库和目标标准值，不能把图画得正确当成模型数值输出正确；各计划的自动检查单独保存。复核来自同一模型的独立调用，不是独立专家评价。</p>',
   '<table><tr><th>条件</th><th>完成计划</th><th>拒绝</th><th>数据绑定检查通过</th></tr>']
  for s in summary:parts.append(f'<tr><td>{TITLES[s["condition"]]}</td><td>{s["completed_plans"]}</td><td>{s["rejections"]}</td><td>{s["binding_checks_pass"]}</td></tr>')
  parts += ['</table><h2>模型给出的设计计划</h2><div class="grid">']
  for j in jobs:
   if j['kind']!='plan':continue
   r=read(OUT/j['result_path']);prefix='jobs/'+j['job_id']
   preview=f'<img loading="lazy" src="{prefix}/preview.svg" alt="共享渲染器预览">' if j.get('preview') else ''
   parts += [f'<article><h3>{j["case"]} · {TITLES[j["condition"]]} · 重复 {j["repeat"]}</h3>{preview}<p>{html.escape(r["vehicle"])}</p><p>{html.escape(r["design_summary"])}</p><small>决策：{r["decision"]}；原始数据绑定通过：{j.get("checks",{}).get("all_checks_pass",False)}</small><p><a href="{prefix}/result.json">原始计划</a> · <a href="{prefix}/checks.json">自动核验</a></p></article>']
  parts += ['</div></main></html>'];(OUT/'gallery.html').write_text('\n'.join(parts),encoding='utf-8')

 def run(self):
  threading.Thread(target=self.heartbeat,daemon=True).start()
  self.event('queue_started',planned=self.state['planned'],configured_model=self.state['configured_model'])
  write(OUT/'protocol.json',{'cases':CASES,'conditions':CONDITIONS,'repetitions':2,'planned_jobs':self.state['planned'],
   'generation_seed':'No API sampling seed exposed; these are independent invocations, not seeded sampling.',
   'max_hours':self.args.max_hours,'per_call_timeout_s':900,'max_attempts_per_job':2,'max_model_calls_per_run':190,
   'ordering':'Round 1 and round 2; condition order is reproducibly shuffled per case; audits follow all plans.',
   'same_model_critique':True,'shared_renderer_previews':True,'original_offline_results_preserved':True})
  extracted={}
  try:
   for r in self.catalog['references']:
    if not r.get('synthetic_source') and r.get('local_image'):
     extracted[r['id']]=self.extraction(r);self.refresh_report()
     if self.args.probe_only:self.save(status='probe_completed',phase='vision_call_verified');return
   plan_jobs=[]
   for repeat in [1,2]:
    for ci,case in enumerate(CASES):
     order=list(CONDITIONS);random.Random(704+ci+repeat*100).shuffle(order)
     cid,rid,tid,difficulty=case;ref=self.refs[rid];target=self.targets[tid]
     for cond in order:
      jobid=f'plan_{cid}_{cond}_r{repeat}';meta={'case':cid,'reference':rid,'target':tid,'condition':cond,'repeat':repeat,'difficulty':difficulty}
      picture=ROOT/ref['local_image'] if cond!='data_first' and ref.get('local_image') else None
      plan=self.invoke(jobid,'plan',self.plan_prompt(case,cond,repeat,extracted.get(rid)),image=picture,meta=meta)
      folder=OUT/'jobs'/jobid;checks=self.verify(plan,target);write(folder/'checks.json',checks)
      job=dict(id=jobid,**meta);write(folder/'preview.json',self.render_preview(job,plan,ref,target))
      plan_jobs.append((job,plan));self.refresh_report()
   for job,plan in plan_jobs:
    if job['repeat']!=1:continue
    cid=job['case'];ref=self.refs[job['reference']];target=self.targets[job['target']]
    prompt='You are reviewing an anonymous visualization concept in a bounded experiment. Do not use tools or inspect files. '
    prompt+='Compare the proposed concept against the exact target table and reference evidence. Be critical and specific. '
    prompt+='Do not infer a good design from a correct-looking preview. No preview is supplied. Do not guess the experimental condition. '
    prompt+='Assess relational continuity, justified reconstruction, numerical bindings, graph/interval consistency, readability and conceptual difference. '
    prompt+='You are the same model as the generator in a separate invocation; do not claim human or independent-provider assessment. '
    prompt+='Return the audit JSON.\nTarget: '+json.dumps(target,ensure_ascii=False)+'\nProposed concept: '+json.dumps(plan,ensure_ascii=False)
    if job['reference']=='user_tree':prompt+='\nSource conceptual assumption: tree size originally expressed accumulated nonnegative quantity; it was not a branching hierarchy.'
    else:prompt+='\nReference relationships: '+json.dumps(extracted[job['reference']],ensure_ascii=False)
    picture=ROOT/ref['local_image'] if ref.get('local_image') else None
    self.invoke('audit_'+job['id'][5:],'audit',prompt,image=picture,meta={'case':cid,'condition':job['condition'],'plan_job':job['id']})
    self.refresh_report()
   self.save(status='completed',phase='finished',finished_at=now());self.refresh_report();self.event('queue_completed',jobs=len(self.completed))
  except (InterruptedError,TimeoutError) as e:
   self.save(status='stopped_with_checkpoint',phase='resumable',reason=str(e));self.refresh_report();self.event('queue_stopped',reason=str(e))
  except Exception as e:
   self.save(status='failed',phase='requires_attention',error=type(e).__name__+': '+str(e)[:300]);self.refresh_report();self.event('queue_failed',error=str(e)[:300]);raise
  finally:
   STOP.set()
   if self.child and self.child.poll() is None:
    try:os.killpg(self.child.pid,signal.SIGTERM)
    except ProcessLookupError:pass

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--max-hours',type=float,default=8);ap.add_argument('--probe-only',action='store_true');a=ap.parse_args()
 if not 0<a.max_hours<=24:raise SystemExit('max-hours must be >0 and <=24')
 def stop(signum,frame):STOP.set()
 signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
 Controller(a).run()
if __name__=='__main__':main()
