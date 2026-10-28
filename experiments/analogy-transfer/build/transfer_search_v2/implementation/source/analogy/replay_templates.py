"""Replay the stopped batch after fixing per-record template context; no inference."""
import html,json,shutil
from pathlib import Path
from model import ROOT,read,write,digest,now
from scene import render,dataset,changed
from run import CASES

def main():
    previous=ROOT/'build/transfer_search'
    out=previous/'diagnostics/template_context'
    out.mkdir(parents=True,exist_ok=True)
    original_hashes=read(out/'original_hashes.json')
    specs={d['id']:d for d in read(ROOT/'source/intent/bundle.json')['datasets']}
    case_data={c:did for c,_,did,_ in CASES}
    units=[read(p) for p in sorted((previous/'units').glob('*/result.json'))]
    selected={u['selected_id'] for u in units};records=[]
    for path in sorted((previous/'jobs').glob('*/candidate.json')):
        candidate=read(path);cid=candidate['id']
        spec=specs[case_data[cid.split('_')[0]]];rows=dataset(spec)
        folder=out/'candidates'/cid
        checks=render(candidate['scene'],spec,rows,folder)
        probes=[]
        kinds=['internal_values','internal_cardinality']
        if cid in selected:kinds+=['heldout_values','heldout_cardinality']
        for kind in kinds:
            probes.append({'kind':kind,'checks':render(candidate['scene'],spec,changed(rows,spec,kind),folder/kind)})
        records.append({'id':cid,'selected_in_original':cid in selected,'source':str(path.relative_to(ROOT)),
            'source_sha256':digest(path.read_bytes()),'original_checks':candidate['checks'],
            'corrected_checks':checks,'probes':probes})
    changed_files=[p for p,h in original_hashes.items() if digest((ROOT/p).read_bytes())!=h]
    if changed_files:raise RuntimeError('Original artifacts changed: '+str(changed_files))
    summary={'time':now(),'model_calls':0,'candidates':len(records),
        'original_rendered':sum(r['original_checks']['rendered'] for r in records),
        'corrected_rendered':sum(r['corrected_checks']['rendered'] for r in records),
        'original_execution_pass':sum(r['original_checks']['execution_pass'] for r in records),
        'corrected_execution_pass':sum(r['corrected_checks']['execution_pass'] for r in records),
        'recovered_unrendered':sum(not r['original_checks']['rendered'] and r['corrected_checks']['rendered'] for r in records),
        'probes':sum(len(r['probes']) for r in records),
        'probe_execution_pass':sum(p['checks']['execution_pass'] for r in records for p in r['probes']),
        'preserved_artifacts':len(original_hashes),
        'scope':'Engineering diagnosis on frozen designs. No new visual review, source audit, candidate selection, or method superiority claim.'}
    write(out/'records.json',records);write(out/'summary.json',summary)
    implementation=out/'implementation';implementation.mkdir(exist_ok=True)
    for source in (ROOT/'source/analogy').glob('*.py'):shutil.copy2(source,implementation/source.name)
    parts=['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>模板变量遗漏修正重放</title><style>body{font:16px/1.6 system-ui;margin:32px auto;max-width:1400px;background:#f5f3ee;color:#243746}article{padding:20px;background:white;margin:20px 0}.pair{display:grid;grid-template-columns:1fr 1fr;gap:20px}img{width:100%}pre{white-space:pre-wrap}</style><h1>固定设计的模板变量修正</h1><p>同一批24份设计，没有新模型调用。原有评分不适用于补画出来的新图片，不据此重选最终稿。</p><pre>'+html.escape(json.dumps(summary,ensure_ascii=False,indent=2))+'</pre>']
    for r in records:
        cid=r['id'];old=previous/'jobs'/cid/'scene.png';new=out/'candidates'/cid/'scene.png'
        parts.append('<article><h2>'+html.escape(cid)+'</h2><div class="pair"><div><h3>原始输出</h3>')
        parts.append('<img src="../../jobs/'+cid+'/scene.png">' if old.exists() else '<p>未成图</p>')
        parts.append('</div><div><h3>相同设计，修正程序后</h3>')
        parts.append('<img src="candidates/'+cid+'/scene.png">' if new.exists() else '<p>未成图</p>')
        parts.append('</div></div><pre>'+html.escape(json.dumps({'before':r['original_checks']['errors'],'after':r['corrected_checks']['errors']},ensure_ascii=False,indent=2))+'</pre></article>')
    (out/'gallery.html').write_text('\n'.join(parts)+'</html>',encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
