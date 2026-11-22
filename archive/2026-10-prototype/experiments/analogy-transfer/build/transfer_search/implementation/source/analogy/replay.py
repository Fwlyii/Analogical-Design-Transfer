"""Re-execute frozen model designs for engineering diagnosis, without model calls."""
import html,json
from pathlib import Path
from model import ROOT,read,write,now,digest
from scene import render,dataset
from run import CASES,archive

def main():
    old=ROOT/'build/mechanism_transfer';out=ROOT/'build/compatibility_replay';out.mkdir(exist_ok=True)
    specs={x['id']:x for x in read(ROOT/'source/intent/bundle.json')['datasets']}
    bycase={case:did for case,_,did,_ in CASES};records=[]
    for path in sorted((old/'jobs').glob('*/result.json')):
        meta_path=path.parent/'meta.json'
        if not meta_path.exists():continue
        meta=read(meta_path)
        if meta.get('kind')!='scene' or meta.get('status')!='succeeded':continue
        spec=specs[bycase[path.parent.name.split('_')[0]]];scene=read(path)
        original=read(path.parent/'checks.json') if (path.parent/'checks.json').exists() else None
        legacy_checks=render(scene,spec,dataset(spec),out/'candidates'/path.parent.name/'contract',presentation='legacy',validation='legacy')
        geometry_checks=render(scene,spec,dataset(spec),out/'candidates'/path.parent.name/'geometry',presentation='legacy')
        records.append(dict(id=path.parent.name,source=str(path.relative_to(ROOT)),source_sha256=digest(path.read_bytes()),
            original=original,revised_contract=legacy_checks,revised_geometry=geometry_checks))
    selections=[]
    for path in sorted((old/'units').glob('*/result.json')):
        unit=read(path);new=archive(unit['candidates'])[0]
        if new['id']!=unit['selected_id']:
            previous=next(c for c in unit['candidates'] if c['id']==unit['selected_id'])
            selections.append(dict(unit=unit['id'],old_selected=unit['selected_id'],new_selected=new['id'],
                old_verdict=previous['review']['verdict'],new_verdict=new['review']['verdict'],
                scope='Selection-only diagnostic using unchanged saved reviews; no fresh quality evaluation'))
    summary={'time':now(),'model_calls':0,'designs_replayed':len(records),
        'old_rendered':sum(bool(r['original'] and r['original']['rendered']) for r in records),
        'revised_rendered':sum(r['revised_contract']['rendered'] for r in records),
        'old_execution_pass':sum(bool(r['original'] and r['original']['execution_pass']) for r in records),
        'revised_contract_pass':sum(r['revised_contract']['execution_pass'] for r in records),
        'revised_geometry_pass':sum(r['revised_geometry']['execution_pass'] for r in records),
        'rescued_letter_spacing_failures':sum(bool(r['original'] and any('letter-spacing' in e for e in r['original']['errors']) and r['revised_contract']['rendered']) for r in records),
        'selection_changes':selections,'scope':'Post-hoc engineering replay, not method improvement evidence. Frozen model JSON and original outputs are preserved; old visual scores do not rate newly rendered images.'}
    write(out/'records.json',records);write(out/'summary.json',summary)
    parts=['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>绘制器修正：同方案重放</title><style>body{font:16px/1.6 system-ui;background:#f4f3ee;color:#243746;max-width:1300px;margin:30px auto}article{background:white;padding:20px;margin:20px 0}img{max-width:100%}pre{white-space:pre-wrap}</style><h1>固定模型方案的程序修正验证</h1><p>没有重新生成设计，没有新增模型调用。以下只检验绘制器与检查器修正；不能作为创意方法改善的证据。</p><pre>'+html.escape(json.dumps(summary,ensure_ascii=False,indent=2))+'</pre>']
    for row in records:
        image='candidates/'+row['id']+'/geometry/scene.png'
        parts.append('<article><h2>'+row['id']+'</h2><p>原成图：'+str(row['original']['rendered'] if row['original'] else None)+'；修正后成图：'+str(row['revised_contract']['rendered'])+'；新几何检查：'+str(row['revised_geometry']['execution_pass'])+'</p>')
        if (out/image).exists():parts.append('<img loading="lazy" src="'+image+'">')
        parts.append('<pre>'+html.escape(json.dumps(row['revised_geometry']['errors'],ensure_ascii=False))+'</pre></article>')
    (out/'gallery.html').write_text('\n'.join(parts)+'</html>',encoding='utf-8')
    expected=read(out/'original_hashes.json')
    assert all(digest((ROOT/name).read_bytes())==sha for name,sha in expected.items()),'Original artifacts changed'
    print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
