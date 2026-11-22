"""Optional model adapter. No requests without --execute and an environment key.

Never runs model-produced code. Reference extraction and target planning have
separate inputs so the manual reference card is not leaked to the extractor.
"""
from __future__ import annotations
import argparse
import base64
import json
import mimetypes
import os
from pathlib import Path
import requests

ROOT=Path(__file__).resolve().parents[1]
EXTRACT_PROMPT="""Analyze this attributed reference visualization. Extract design relationships,
not a reproduction recipe. Distinguish visible evidence from inferred intent.
Do not invent data, numbers, legend mappings, or the author's intent.
Return one JSON object with: source_title, relation_family (stock, interval,
hierarchy, cyclic, flow, multivariate, signed, or unknown), entities (list),
relations (list of subject/predicate/object/evidence), encodings (list of
data_role/visual_part/channel/evidence/confidence), invariant_candidates (list),
surface_features_to_release (list), uncertainties (list), attribution.
Explain which relationships could survive a new topic and which depend on the
source's cultural symbolism. Do not assert legal clearance or originality."""
PLAN_PROMPT="""Create an analogy design plan from a verified reference card and new target
data. Match typed roles and relations. Keep exact target values, units, signs,
order, denominators and graph edges. Separate mandatory target constraints from
optional source relations. Return one JSON object: source_relation_ids,
target_relation_map, retained_relations, released_relations, conflicts,
candidate_vehicle, visual_parts, field_channel_bindings, exact_data_bindings,
necessary_reconstruction, rejected, rejection_reason, provenance.
If a crucial relation cannot be expressed, reject or propose another reference;
do not silently change the data question. Do not generate or execute code.
Use a new composition and vocabulary rather than reproducing distinctive marks,
labels, layout or palette from the reference. Preserve source attribution."""

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--reference',required=True)
    ap.add_argument('--stage',choices=['extract','plan'],default='extract')
    ap.add_argument('--target');ap.add_argument('--model',default=os.getenv('OPENAI_MODEL_NAME'))
    ap.add_argument('--execute',action='store_true');a=ap.parse_args()
    catalog=json.loads((ROOT/'build/retrieved_sources.json').read_text(encoding='utf-8'))
    ref=next(r for r in catalog['references'] if r['id']==a.reference)
    out=ROOT/'build/model';out.mkdir(exist_ok=True)
    if a.stage=='extract':
        if not ref.get('local_image'):raise SystemExit('Reference has no downloaded image.')
        img=ROOT/ref['local_image'];mime=mimetypes.guess_type(img.name)[0] or 'image/png'
        if img.stat().st_size>12_000_000:raise SystemExit('Reference image exceeds 12 MB bound.')
        meta={k:ref.get(k) for k in ['title','creator','url']}
        content=[{'type':'text','text':EXTRACT_PROMPT+'\nSource: '+json.dumps(meta,ensure_ascii=False)},
                 {'type':'image_url','image_url':{'url':'data:'+mime+';base64,'+base64.b64encode(img.read_bytes()).decode()}}]
        stem=a.reference+'__extract'
    else:
        if not a.target:raise SystemExit('--target is required for plan stage.')
        source_path=out/(a.reference+'__extract.json')
        if not source_path.exists():raise SystemExit('Run and review reference extraction before planning.')
        target=next(t for t in json.loads((ROOT/'source/targets.json').read_text(encoding='utf-8')) if t['id']==a.target)
        content=[{'type':'text','text':PLAN_PROMPT+'\nReference: '+source_path.read_text(encoding='utf-8')+'\nTarget: '+json.dumps(target,ensure_ascii=False)}]
        stem=a.reference+'__'+a.target+'__plan'
    preview={'stage':a.stage,'reference':a.reference,'target':a.target,'model':a.model,
             'prompt':EXTRACT_PROMPT if a.stage=='extract' else PLAN_PROMPT,
             'image_path':ref.get('local_image') if a.stage=='extract' else None,
             'credential_recorded':False,'executed':False}
    (out/(stem+'__request.json')).write_text(json.dumps(preview,ensure_ascii=False,indent=2),encoding='utf-8')
    if not a.execute:print('Prepared request; no API call made. Add --execute after configuring model and environment key.');return
    key=os.getenv('OPENAI_API_KEY')
    if not key or not a.model:raise SystemExit('OPENAI_API_KEY and --model/OPENAI_MODEL_NAME are required; no API call made.')
    base=os.getenv('OPENAI_API_BASE','https://api.openai.com/v1').rstrip('/')
    payload={'model':a.model,'messages':[{'role':'system','content':'Return valid JSON and distinguish evidence from inference.'},{'role':'user','content':content}],
             'response_format':{'type':'json_object'}}
    r=requests.post(base+'/chat/completions',json=payload,headers={'Authorization':'Bearer '+key},timeout=(10,180))
    if not r.ok:raise SystemExit('Model request failed with HTTP '+str(r.status_code)+'; response body not logged.')
    raw=r.json();text=raw['choices'][0]['message']['content'];result=json.loads(text)
    if not isinstance(result,dict):raise SystemExit('Model result must be a JSON object.')
    (out/(stem+'.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    (out/(stem+'__meta.json')).write_text(json.dumps({'model':a.model,'usage':raw.get('usage'),'executed':True,'endpoint':base,'review_status':'requires_human_check'},ensure_ascii=False,indent=2),encoding='utf-8')
    print('Saved model output with review_status=requires_human_check.')

if __name__=='__main__':main()
