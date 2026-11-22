"""Finite, resumable model → executable SVG → rendered-image review experiment."""
import argparse, hashlib, html, json, random, shutil, signal, sys, threading, time
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import codex_batch as engine
from scene import compile_scene, profile, table

ROOT=engine.ROOT
OUT=ROOT/'build/intent_transfer'
engine.OUT=OUT;engine.SOURCE=HERE
S,N,I,B=engine.S,engine.N,engine.I,engine.B
obj,arr=engine.obj,engine.arr
def enum(*v):return {'type':'string','enum':list(v)}
SCHEMAS={
 'card':obj(dict(source_title=S,rules=arr(obj(dict(id=S,relation=S,importance=enum('essential','optional'),evidence=S,evidence_type=enum('visible','author_description','uncertain_inference'),transfer_conditions=arr(),exceptions=arr()))),surface_to_release=arr(),uncertainties=arr())),
 'scene':obj(dict(target_id=S,title=S,decision=enum('transfer','reconstruct','reject'),task_summary=S,vehicle_name=S,analogy_summary=S,preserved_rule_ids=arr(),released_rule_ids=arr(),alignment=arr(obj(dict(source_rule_id=S,target_role=S,realization=S))),conflicts=arr(),rejection_reason=S,glyph_svg=S,
  layout=obj(dict(kind=enum('row','grid','radial','hierarchy','interval','flow'),columns=I,radius=N,order_field=S,parent_field=S,start_field=S,end_field=S,source_field=S,target_field=S)),
  bindings=arr(obj(dict(field=S,unit=S,component_id=S,channel=enum('height','width','fill_height','radius','color','stroke_width','signed_height','signed_width'),scale=enum('linear','area','categorical','signed'),domain_min=N,domain_max=N,range_min=N,range_max=N))),palette=arr(),annotations=arr())),
 'review':obj(dict(reference_inheritance=enum('clear','partial','absent','not_applicable','uncertain'),new_carrier_visible=enum('yes','no','uncertain'),data_expression=enum('consistent','errors','uncertain'),readability=enum('usable','problems','uncertain'),observed_problems=arr(),source_expression_similarity=enum('needs_human_comparison','concerning','not_applicable'),verdict=enum('accept_pilot','revise','reject'),repair_instructions=arr(),limits=S))}
engine.SCHEMAS=SCHEMAS
CONDITIONS=['direct_reference','intent_analogy','data_first']
TITLES={'direct_reference':'参考图直接设计','intent_analogy':'设计意图约束的类比再创作','data_first':'仅根据新数据设计'}
GRAMMAR='''Executable scene contract (same renderer for every condition):
Return the exact JSON schema, no tools. glyph_svg is a NEW, recognizable vector drawing of the REQUIRED carrier, local x/y 0..100, root <g>. Use only g,rect,path,circle,ellipse,line,polyline,polygon; safe basic SVG attributes, no text/style/use/image/defs/clipPath/mask/scripts/links. Give bound primitives unique ids. Avoid transforms entirely, especially on bound primitives. Use no copied source glyphs, distinctive composition, typography or palette. Simpler readable shapes are preferable to dense illustration.
The compiler repeats YOUR supplied glyph unchanged except the properties YOU bind. It never chooses a new glyph or replaces your scene. It loads values from the canonical CSV: do not rewrite numbers in SVG or invent another table. All primary_fields need executable bindings, each with exact metadata unit. Keep glyph interior fill rectangles underneath outlines; bound fills must remain visible. Unbound sizes are decoration and must not imply another quantitative mapping.
Supported bindings: height/width bind rect height/width while preserving its x/y origin, on a linear scale with domain_min=0, range_min=0; fill_height alone keeps the rect's bottom fixed and changes its height, range_max <= original rect.height. radius binds circle.r using scale=area and zero-based domain/range, so AREA rather than radius represents value. color binds primitive.fill, categorical palette for categories or discrete numerical colors over the stated domain. stroke_width binds stroke-width. Positive magnitude channels need a zero baseline. Every domain must contain all values; no clipping. Use separate components for different quantitative channels; no compound transformation of the same property. Do not hide a bound component behind an opaque shape.
signed_height/signed_width bind a rect centered on the zero baseline y=50/x=50, grow up/right for positive and down/left for negative. Use scale=signed, domain_min<0, domain_max>0 covering data, range_min=0, range_max<=45. Include a visible zero line and explicit annotation. Negative liquid fill is forbidden. For a nonnegative anomaly sequence with a signed physical interpretation, a thermometer may use fill_height with explicit zero anomaly and baseline in annotations.
Layouts are executed from your layout.kind; all unused field strings must be "", columns=1 and radius=220 when unused. row: all records across one row; grid: columns 1..6, recommended >=3 for >5 records; radial: ordered glyphs on a circle with radius 140..255, only when cyclic ordering is justified; hierarchy: parent_field references the actual CSV parent column, draws exactly its parent-child edges (id is node id); interval: start_field/end_field references actual CSV numeric columns, shows exact interval bars and glyphs at endpoints; flow: source_field/target_field draw actual directed edges between glyph nodes, quantitative bindings MUST use component_id="edge", channel=stroke_width, range_max<=18, domain_min=0, range_min=0. Only directed acyclic flows supported. Layout order_field must reference the supplied sequence field where present. Do not invent parent/edge columns or connect unordered records. Plain rows cannot stand in for required hierarchy, intervals or directed flows.
The canvas is 1400 wide with automatic height to fit the layout. Local glyph geometry is 100x100; the renderer applies a uniform presentation scale (up to 1.8 for rows and 1.5 for grids, 1.0 for other layouts), preserving within-chart quantitative comparisons. Labels and exact values appear under glyphs, legends below the actual content. You can change glyph details, encoding, grid columns and layout; cannot directly change the outer canvas or text positions. Avoid many columns/nearby radial centers that cause overlap. You control glyph geometry, channels, domains, palette, layout, annotations and semantic alignment within this bounded grammar. Unsupported designs should be rejected, with a specific reason rather than fabricated compliance. Explain uncertainty and partial borrowing honestly. Titles/annotations should be concise English or Chinese.
'''

class Controller(engine.Controller):
 def __init__(self,args):
  # The legacy executor expects this input filename; only reads it during init.
  engine.write(HERE/'targets.json',[])
  super().__init__(args)
  self.bundle=engine.read(HERE/'bundle.json');self.refs={r['id']:r for r in self.bundle['references']};self.datasets={d['id']:d for d in self.bundle['datasets']}
  self.cards={};self.repairs_used=0
  self.save(planned_base_jobs=len({c['reference'] for c in self.bundle['cases']})+len(self.bundle['cases'])*3*2*2,planned='base jobs plus conditional repairs',case_count=len(self.bundle['cases']),conditions=CONDITIONS,repetitions=2,call_cap=240,max_repairs=24,method_scope='Target-free frozen source cards; model-authored glyph SVG + bindings; executed SVG and PNG review; bounded repair. Same model critique is not independent expert evidence.',progress_file='build/intent_transfer/status.json',gallery='build/intent_transfer/gallery.html')
 def check_budget(self):
  if engine.STOP.is_set() or (OUT/'STOP').exists():raise InterruptedError('Stop requested')
  if time.monotonic()-self.started>self.args.max_hours*3600:raise TimeoutError('Wall-clock budget reached; resumable')
  if self.calls>=240:raise TimeoutError('Finite call cap reached; resumable')
 def invoke(self,job_id,kind,prompt,image=None,meta=None):
  folder=OUT/'jobs'/job_id;mpath=folder/'meta.json'
  signature=hashlib.sha256((prompt+json.dumps(SCHEMAS[kind],sort_keys=True)+self.state['configured_model']+self.state['configured_reasoning_effort']).encode())
  if image:signature.update(Path(image).read_bytes())
  if mpath.exists():
   previous=engine.read(mpath)
   if previous.get('input_sha256')!=signature.hexdigest():
    history=folder/'input-history'/previous.get('input_sha256','unknown');history.mkdir(parents=True,exist_ok=True)
    for p in list(folder.iterdir()):
     if p.is_file():shutil.move(str(p),str(history/p.name))
  folder.mkdir(parents=True,exist_ok=True)
  snapshot=folder/('input-image'+Path(image).suffix) if image else None
  if snapshot and not snapshot.exists():shutil.copy2(image,snapshot)
  return super().invoke(job_id,kind,prompt,image=image,meta=meta)
 def card(self,rid):
  if rid in self.cards:return self.cards[rid]
  ref=self.refs[rid]
  record={k:ref.get(k) for k in ['title','creator','url','basis','description','selection_reason']}
  # Selection rationales can mention an intended target. Never expose them to
  # the source-only extraction, even though the catalog keeps them for readers.
  if not ref.get('synthetic_source'):
   record={k:ref.get(k) for k in ['title','creator','url']}
  prompt='Analyze the supplied reference ONLY, without any target dataset. Do not use tools, files, browse, or run commands. Freeze a small set of precise transferable design rules BEFORE seeing a target. Use ids R1,R2,...; distinguish essential from optional, visible evidence from author descriptions and uncertain inferences. An essential rule must describe a specific meaningful relationship, not generic "one mark per item" alone. Record applicability conditions and exceptions. Never infer values or the artist\'s intention from style alone. New target information may NOT retrospectively broaden these rules. Release source silhouette, composition, text and distinctive palette. Return requested JSON.\nSource record (curatorial descriptions are provisional, not image facts): '+json.dumps(record,ensure_ascii=False)
  picture=ROOT/ref['local_image'] if ref.get('local_image') else None
  card=self.invoke('card_'+rid,'card',prompt,image=picture,meta={'reference':rid,'target_exposure':False})
  self.cards[rid]=card
  engine.write(OUT/('frozen_'+rid+'.json'),dict(card=card,sha256=hashlib.sha256(json.dumps(card,sort_keys=True).encode()).hexdigest(),target_exposure=False))
  return card
 def target_payload(self,case):
  d=self.datasets[case['dataset']];rows,_=table(d)
  return dict(task_id=case['id'],target=d,profile=profile(d),records=rows,required_new_carrier=case['required_vehicle'],imagery_is_mandatory=True)
 def prompt(self,case,condition,repeat,card):
  payload=self.target_payload(case);payload['repetition']=repeat
  instructions={
   'direct_reference':'Use the attached original reference as inspiration for a fresh visualization. Choose how to adapt its useful ideas to the target and mandatory new carrier. You are NOT supplied an extracted card: leave rule-id arrays and alignment empty; explain any borrowing in analogy_summary. Do not invent rule ids.',
   'intent_analogy':'First identify target tasks and hard constraints, then align target roles to the frozen source rules. Classify each frozen rule as preserved or released, never rewrite the source core after seeing the target. Essential-rule loss requires decision=reconstruct and an explicit limitation that this is partial borrowing/new design, not a full transfer. Explain minimum necessary reconstruction and conflicts. Make a recognizable mandatory new carrier instantiate the useful design intention. Ground every claimed preservation in an executable visual mechanism and a rule id. Reject unsupported cases honestly.',
   'data_first':'Design solely from the target data, task and mandatory new carrier. No reference image, card or author work has been provided in this condition. Reference inheritance is not an objective; leave rule-id arrays and alignment empty. Produce a fresh readable scene.'}
  if condition=='intent_analogy':payload['frozen_source_card']=card
  if condition!='data_first':
   payload['reference_attribution']={k:self.refs[case['reference']].get(k) for k in ['title','creator','url']}
   if self.refs[case['reference']].get('synthetic_source'):payload['reference_concept']=self.refs[case['reference']]['description']
  return GRAMMAR+'\nCondition: '+instructions[condition]+'\nInputs:\n'+json.dumps(payload,ensure_ascii=False)
 def compile(self,scene,case,condition,folder,card):
  ref=self.refs[case['reference']];credit='No reference supplied to generator' if condition=='data_first' else f'{ref["title"]} — {ref["creator"]}'
  picture=compile_scene(scene,self.datasets[case['dataset']],case,folder,credit)
  checks=engine.read(folder/'checks.json');checks['common_checks_pass']=checks.get('all_checks_pass',False);rules={r['id']:r for r in card['rules']}
  if condition=='intent_analogy':
   used=set(scene['preserved_rule_ids']);released=set(scene['released_rule_ids']);issues=[]
   if used&released:issues.append('same source rule both retained and released')
   if (used|released)!=set(rules):issues.append('source rule partition is incomplete or contains unknown ids')
   if any(rules.get(i,{}).get('importance')=='essential' for i in released) and scene['decision']=='transfer':issues.append('essential rule released but decision claims full transfer')
   if any(a['source_rule_id'] not in used for a in scene['alignment']):issues.append('alignment references a non-retained rule')
   checks['traceability_errors']=issues;checks['frozen_rules_partitioned']=not issues
   checks['all_checks_pass']=checks.get('all_checks_pass',False) and not issues
  else:checks['frozen_rules_partitioned']='not_applicable'
  engine.write(folder/'checks.json',checks);return picture,checks
 def review(self,jobid,scene,case,condition,card,picture,checks,revision):
  payload=self.target_payload(case)
  payload.update(scene=scene,execution_checks=checks,reference_available_during_generation=condition!='data_first',render_attached=bool(picture),generation_task_id=case['id'])
  if condition!='data_first':payload['frozen_reference_card']=card
  prompt='Review the ACTUAL rendered image when attached, plus the exact target and scene. No tools or external files. This is a separate call to the SAME model as the generator, not independent expert evidence. Assess carrier recognizability, readability, occlusion, label collisions, zero/domain/unit clarity, and whether claimed relationships visibly survive. Do not treat compiler success as proof of good design. When no image is attached because compilation failed, do not hallucinate a visual inspection: report the failure and repair instructions. reference_available_during_generation=false means reference_inheritance MUST be not_applicable, source_expression_similarity MUST be not_applicable; never demand source inheritance from a no-reference generator. Do not penalize valid task ids or metadata present below. For reference conditions the card supports conceptual comparison but no original image is attached in this review, so copyright/originality and exact visual similarity remain unverified; use needs_human_comparison. Describe observable concerns without claiming legal clearance. Prefer a small specific repair over wholesale redesign when feasible. Return schema.\n'+json.dumps(payload,ensure_ascii=False)
  return self.invoke(jobid,'review',prompt,image=picture,meta={'case':case['id'],'condition':condition,'revision':revision})
 def refresh_report(self):
  rows=[]
  for p in sorted((OUT/'jobs').glob('scene_*/active.json')):
   a=engine.read(p);folder=OUT/a['folder'];scene=engine.read(folder/'result.json');checks=engine.read(folder/'checks.json')
   original_checks=engine.read(p.parent/'checks.json')
   review_path=OUT/'jobs'/a.get('review_job','not-yet-reviewed')/'result.json'
   review=engine.read(review_path) if review_path.exists() else None
   rows.append(dict(**a,scene=scene,checks=checks,first_pass_checks=original_checks,render_review=review,svg=str((folder/'scene.svg').relative_to(OUT)) if checks.get('rendered') and (folder/'scene.png').exists() else None))
  engine.write(OUT/'results.json',dict(updated_at=engine.now(),candidates=rows,status=self.state))
  summary=[]
  for c in CONDITIONS:
   group=[r for r in rows if r['condition']==c]
   summary.append(dict(condition=c,completed_candidates=len(group),first_pass_common_checks_pass=sum(x['first_pass_checks'].get('common_checks_pass',False) for x in group),rendered=sum(x['checks'].get('rendered',False) for x in group),common_checks_pass=sum(x['checks'].get('common_checks_pass',False) for x in group),source_traceability_pass=sum(x['checks'].get('frozen_rules_partitioned') is True for x in group) if c=='intent_analogy' else 'not_applicable',render_reviews_completed=sum(x.get('render_review') is not None for x in group),rejected=sum(x['scene']['decision']=='reject' for x in group),repairs_attempted=sum(x.get('repair_attempted',False) for x in group),repaired=sum(x['revision']>0 for x in group)))
  engine.write(OUT/'summary.json',dict(updated_at=engine.now(),conditions=summary,limits='Pilot feasibility only. Automatic geometry checks and same-model rendered-image review do not establish aesthetics, originality, causality or superiority. Repairs and extraction costs are recorded separately.'))
  parts=['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>设计意图约束的类比再创作</title><style>body{font:16px/1.6 system-ui;background:#f6f4ed;color:#203741;margin:0}main{max-width:1400px;margin:auto;padding:30px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(440px,1fr));gap:20px}article{padding:18px;background:white;border-radius:12px}img{width:100%}a{color:#176a7a}pre{white-space:pre-wrap}td,th{padding:8px;text-align:left}</style><main><h1>保留设计意图的类比再创作 · 实验进度</h1>',f'<p>更新 {engine.now()} · 状态 {html.escape(str(self.state.get("status")))} · 已完成模型任务 {len(self.completed)}</p>','<p>模型提供真实 SVG 部件、布局和数据绑定；程序执行这些规格并核对输出几何。各图均可下载编辑。自动通过不等于设计质量或独创性已经验证。复核来自同一模型的单独调用。</p><p><a href="status.json">实时状态</a> · <a href="summary.json">阶段汇总</a> · <a href="../../INTENT_PIPELINE.md">方法与文献说明</a> · <a href="protocol.json">协议</a></p><table><tr><th>条件</th><th>候选</th><th>成图</th><th>执行检查通过</th><th>修复</th></tr>']
  for s in summary:parts.append('<tr>'+''.join('<td>'+str(x)+'</td>' for x in [TITLES[s['condition']],s['completed_candidates'],s['rendered'],s['common_checks_pass'],s['repaired']])+'</tr>')
  parts+=['</table><div class="grid">']
  for r in rows:
   f=r['folder'];s=r['scene'];img=f'<a href="{f}/scene.svg"><img loading="lazy" src="{f}/scene.png" alt="实际执行的类比设计"></a>' if r['svg'] else '<p>尚未成功成图；检查失败已保留。</p>'
   review_link=f' · <a href="jobs/{r["review_job"]}/result.json">看图复核</a>' if r.get('render_review') else ''
   review_note='；看图判断 '+r['render_review']['verdict'] if r.get('render_review') else '；等待看图复核'
   parts.append(f'<article><h2>{r["case"]} · {TITLES[r["condition"]]} · 重复{r["repeat"]}</h2>{img}<p>{html.escape(s["analogy_summary"])}</p><p>决策 {s["decision"]}；修订 {r["revision"]}；共同执行检查 {r["checks"].get("common_checks_pass",False)}{review_note}</p><p><a href="{f}/result.json">模型原始规格</a> · <a href="{f}/checks.json">检查</a> · <a href="{f}/execution.json">实际数据与几何</a>{review_link}</p></article>')
  parts+=['</div></main></html>'];(OUT/'gallery.html').write_text('\n'.join(parts),encoding='utf-8')
 def run(self):
  threading.Thread(target=self.heartbeat,daemon=True).start();self.refresh_report()
  engine.write(OUT/'protocol.json',dict(cases=self.bundle['cases'],conditions=CONDITIONS,repetitions=2,source_cards='Frozen per reference in a target-free ephemeral call before use; hashes saved.',generator='Same configured Codex model and reasoning effort; no model override.',grammar='Bounded model-authored SVG glyph + declarative bindings and layouts; not a target-kind image template.',metrics=['execution correctness and coverage','new carrier visual recognizability','readability','reference inheritance only for reference-supplied conditions'],primary_comparison='First-pass candidates before any repair. Active repaired outcomes are secondary feasibility results, not matched-repair-budget method rankings.',review='Same-model separate rendered-image call; not independent expert evaluation.',repair='At most one repair per candidate, at most 24 candidates overall, at most 240 model calls per launch, 900 sec/call, two attempts.',max_hours=self.args.max_hours,cost='All token usage/timing saved per call. Reference extraction is additional cost; conditions are not equal total-cost comparisons.',sampling='Two independent invocations; no controllable sampling seed. Condition order shuffled deterministically.',scope='Pilot implementation and failure discovery, not a powered user study. Source selection is curated; corpus not representative.',base_jobs=self.state['planned_base_jobs']))
  try:
   for repeat in [1,2]:
    for ci,case in enumerate(self.bundle['cases']):
     card=self.card(case['reference']);self.refresh_report()
     order=CONDITIONS.copy();random.Random(420+ci+repeat*100).shuffle(order)
     for condition in order:
      jid=f'scene_{case["id"]}_{condition}_r{repeat}';ref=self.refs[case['reference']]
      picture=ROOT/ref['local_image'] if condition!='data_first' and ref.get('local_image') else None
      meta=dict(case=case['id'],condition=condition,repeat=repeat,reference=case['reference'] if condition!='data_first' else None)
      try:
       scene=self.invoke(jid,'scene',self.prompt(case,condition,repeat,card),image=picture,meta=meta)
       folder=OUT/'jobs'/jid;render,checks=self.compile(scene,case,condition,folder,card)
       active=dict(folder=str(folder.relative_to(OUT)),revision=0,**meta);engine.write(folder/'active.json',active);self.refresh_report()
       review=self.review(jid.replace('scene_','review_',1),scene,case,condition,card,render,checks,0)
       active['review_job']=jid.replace('scene_','review_',1);engine.write(folder/'active.json',active)
       if scene['decision']!='reject' and (not checks.get('all_checks_pass') or review['verdict']=='revise') and self.repairs_used<24:
        self.repairs_used+=1;self.save(repairs_attempted=self.repairs_used)
        active['repair_attempted']=True;engine.write(folder/'active.json',active)
        prompt=self.prompt(case,condition,repeat,card)+'\nRepair this saved scene, keeping sound choices. Return a complete executable scene, not a patch.\n'+json.dumps(dict(previous_scene=scene,execution_checks=checks,render_review=review),ensure_ascii=False)
        repairid=jid.replace('scene_','repair_',1)
        fixed=self.invoke(repairid,'scene',prompt,image=render,meta=meta)
        fixedfolder=OUT/'jobs'/repairid;newrender,newchecks=self.compile(fixed,case,condition,fixedfolder,card)
        second=self.review(jid.replace('scene_','rereview_',1),fixed,case,condition,card,newrender,newchecks,1)
        # Promotion requires successful execution and no worse reviewer verdict;
        # all originals and failed repairs stay available for analysis.
        rank={'reject':0,'revise':1,'accept_pilot':2}
        if newchecks.get('all_checks_pass') and rank[second['verdict']]>=rank[review['verdict']]:
         active.update(folder=str(fixedfolder.relative_to(OUT)),revision=1,review_job=jid.replace('scene_','rereview_',1));engine.write(folder/'active.json',active)
       self.refresh_report()
      except RuntimeError as e:
       self.event('candidate_failed_continuing',job=jid,error=str(e)[:240]);self.refresh_report()
   self.save(status='completed_with_failures' if self.failures else 'completed',phase='finished',finished_at=engine.now());self.refresh_report();self.event('queue_completed',completed=len(self.completed),failures=len(self.failures))
  except (InterruptedError,TimeoutError) as e:self.save(status='stopped_with_checkpoint',phase='resumable',reason=str(e));self.refresh_report()
  except Exception as e:
   self.save(status='failed',phase='requires_attention',error=type(e).__name__+': '+str(e)[:300]);self.refresh_report();raise
  finally:engine.STOP.set()

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--max-hours',type=float,default=8);a=ap.parse_args()
 if not 0<a.max_hours<=24:raise SystemExit('max-hours must be >0 and <=24')
 signal.signal(signal.SIGTERM,lambda *_:engine.STOP.set());signal.signal(signal.SIGINT,lambda *_:engine.STOP.set())
 Controller(a).run()
if __name__=='__main__':main()
