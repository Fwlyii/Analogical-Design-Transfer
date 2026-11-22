import base64
import hashlib
import html
import json
from pathlib import Path
import random


REVIEW = Path(__file__).resolve().parent
ROOT = REVIEW.parents[1]
SOURCE = ROOT / "runs/pilot-sol-v6"


def image_data(path):
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def main():
    rows = sorted(json.loads((SOURCE / "results.json").read_text()), key=lambda row: (row["case_id"], row["arm"]))
    random.Random(20261117).shuffle(rows)
    public, key = [], []
    for index, row in enumerate(rows, start=1):
        identifier = f"R{index:02d}"
        folder = SOURCE / row["directory"]
        preview = folder / "preview-48.png"
        public.append({"id": identifier, "image": image_data(preview)})
        sample = row["gates"]["results"]["G3"]["samples"][0]
        key.append({"id": identifier, "case_id": row["case_id"], "arm": row["arm"], "imagery": row["imagery"],
                    "metric": row["brief"]["metric"], "directory": row["directory"],
                    "expected_counts": [state["visual_amount"] for state in row["candidate"]["numeric_states"]],
                    "model_reading": sample["reading"], "model_judgment": sample["judgment"],
                    "preview_sha256": hashlib.sha256(preview.read_bytes()).hexdigest()})
    page = r'''<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>v6 人工匿名复核 · 原生48px</title>
<style>
body{font:16px/1.7 system-ui,sans-serif;color:#272329;background:#f4f1ea;margin:24px auto;padding:0 20px;max-width:840px}
section{background:white;padding:20px;border-radius:8px;margin:18px 0}label{display:block;margin:12px 0}input[type=text],textarea,select{display:block;box-sizing:border-box;width:100%;padding:9px;font:inherit;border:1px solid #aaa;border-radius:4px}textarea{min-height:70px}button{font:inherit;margin:8px 8px 0 0;padding:8px 14px;cursor:pointer}img{width:360px;height:60px;max-width:none} .image{overflow:auto;padding:14px 0} #message{color:#9a1429}small{color:#625961}
</style>
<h1>v6 人工匿名复核</h1>
<p>每组有六格独立状态。先按原生48px查看，浏览器缩放建议100%。灰框不属于图标；空白格也需记录。请逐格数，不依照格子顺序推测数量。不确定可填写“无法辨认”或“?”。</p>
<p>第一遍完成前，先不要打开对照答案、模型结果或大图页。本页只包含匿名编号与原图，没有设计名称、分组或预期读数。</p>
<label><input id="exposed" type="checkbox" checked> 我已看过部分设计名称、目标或模型结果（据实保留；不影响进行人工校对）</label>
<section><strong id="position"></strong><div class="image"><img id="picture" alt="六格匿名状态图"></div>
<form id="form">
<label>你第一眼认出的物件是什么？<input type="text" id="object" placeholder="不确定就写无法辨认"></label>
<label>你数的是哪个部件？<input type="text" id="unit" placeholder="按你实际看到的部件描述"></label>
<label>从左到右六格的数量<input type="text" id="counts" placeholder="填六个数量，以逗号分隔；不确定的那格填 ?"></label>
<label>你对物件身份的把握<select id="confidence"><option value="">请选择</option><option value="0">0 · 无法辨认</option><option value="1">1 · 只能猜测</option><option value="2">2 · 较不确定</option><option value="3">3 · 有一定把握</option><option value="4">4 · 比较确定</option><option value="5">5 · 非常确定</option></select></label>
<label>你看到的变化、其他可能物件、哪里难以判断<textarea id="notes"></textarea></label>
<div id="message" role="status"></div>
<button type="button" id="previous">上一组</button><button type="button" id="next">保存并下一组</button>
</form></section>
<p id="progress"></p><button id="export-json">导出JSON</button><button id="export-csv">导出CSV</button>
<p><small>浏览器会尝试在本机临时保存。文件页面的存储能力依浏览器而异，请定期导出；页面不会改写项目中的实验分数。</small></p>
<script>
const records=__REVIEW_DATA__;
const storageKey='analogy-v6-human-review-20261117';
const fields=['object','unit','counts','confidence','notes'];
const element=identifier=>document.getElementById(identifier);
let saved={answers:{},exposed:true,index:0};
try{const cached=JSON.parse(localStorage.getItem(storageKey)||'null');if(cached&&cached.answers)saved=cached;}catch(error){}
let current=Math.max(0,Math.min(records.length-1,Number(saved.index)||0));
element('exposed').checked=saved.exposed!==false;
function parseCounts(value){const parts=value.trim().split(/[,，、;；\s]+/u);if(parts.length!==6||parts.some(part=>!/^([0-9]+|\?|？)$/u.test(part)))return null;return parts.map(part=>/^[0-9]+$/u.test(part)?Number(part):null);}
function complete(answer){return Boolean(answer&&answer.object.trim()&&answer.unit.trim()&&parseCounts(answer.counts)&&answer.confidence!=='');}
function persist(){saved.index=current;saved.exposed=element('exposed').checked;try{localStorage.setItem(storageKey,JSON.stringify(saved));}catch(error){element('message').textContent='浏览器未能临时保存，请使用导出按钮。';}}
function updateProgress(){const done=records.filter(record=>complete(saved.answers[record.id])).length;element('progress').textContent=`已填写完整 ${done} / ${records.length} 组。`;}
function saveCurrent(){const answer={};for(const field of fields)answer[field]=element(field).value;saved.answers[records[current].id]=answer;persist();updateProgress();}
function show(){const record=records[current];const answer=saved.answers[record.id]||{};element('position').textContent=`${record.id} · 第 ${current+1} / ${records.length} 组`;element('picture').src=record.image;for(const field of fields)element(field).value=answer[field]||'';element('previous').disabled=current===0;element('next').textContent=current===records.length-1?'保存本组':'保存并下一组';element('message').textContent='';persist();updateProgress();}
for(const field of fields)element(field).addEventListener('input',saveCurrent);
element('exposed').addEventListener('change',persist);
element('form').addEventListener('submit',event=>event.preventDefault());
element('previous').addEventListener('click',()=>{saveCurrent();if(current>0)current--;show();});
element('next').addEventListener('click',()=>{saveCurrent();if(!complete(saved.answers[records[current].id])){element('message').textContent='请填写物件名、计数部件、六格数量和身份把握。不确定可以明确填写。';return;}if(current<records.length-1){current++;show();}else{element('message').textContent='本组已保存，请导出校对结果。';}});
function exportRows(){saveCurrent();return records.map(record=>{const answer=saved.answers[record.id]||{};return {id:record.id,object_name:answer.object||'',counted_unit:answer.unit||'',counts_raw:answer.counts||'',counts:parseCounts(answer.counts||''),object_confidence_0_to_5:answer.confidence===''||answer.confidence===undefined?null:Number(answer.confidence),notes:answer.notes||'',complete:complete(answer)};});}
function download(name,type,content){const address=URL.createObjectURL(new Blob([content],{type}));const link=document.createElement('a');link.href=address;link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(address),1000);}
element('export-json').addEventListener('click',()=>{const rows=exportRows();download('v6-human-review.json','application/json',JSON.stringify({review_set:'2026-11-17-v6',prior_exposure:element('exposed').checked,exported_at:new Date().toISOString(),native_size:48,records:rows},null,2));});
element('export-csv').addEventListener('click',()=>{const rows=exportRows();const columns=['id','object_name','counted_unit','counts_raw','object_confidence_0_to_5','notes','complete'];const quote=value=>`"${String(value??'').replaceAll('"','""')}"`;const lines=[columns.map(quote).join(','),...rows.map(row=>columns.map(column=>quote(row[column])).join(','))];download('v6-human-review.csv','text/csv;charset=utf-8','\ufeff'+lines.join('\r\n'));});
show();
</script></html>'''
    (REVIEW / "human-review.html").write_text(page.replace("__REVIEW_DATA__", json.dumps(public)), encoding="utf-8")
    enlarged = ['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>v6 放大诊断页 · 第二遍</title><style>body{font:16px/1.7 system-ui;background:#f4f1ea;margin:24px}article{padding:12px;background:white;margin:16px 0;overflow:auto}img{width:936px;height:156px;max-width:none}</style><h1>第二遍：144px诊断</h1><p>先完成48px记录再看本页。此处是原生144px重新渲染图，包含更多细节，不能算作48px识别结果。编号与第一遍相同；请把改判作为单独备注保存。</p>']
    for record, row in zip(public, rows):
        enlarged.append(f'<article><strong>{html.escape(record["id"])}</strong><div><img alt="匿名六格大图" src="{image_data(SOURCE / row["directory"] / "preview.png")}"></div></article>')
    (REVIEW / "enlargement.html").write_text("\n".join(enlarged) + "</html>", encoding="utf-8")
    (REVIEW / "review-key.json").write_text(json.dumps(key, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Prepared {len(public)} anonymous records; source images unchanged.")


if __name__ == "__main__":
    main()
