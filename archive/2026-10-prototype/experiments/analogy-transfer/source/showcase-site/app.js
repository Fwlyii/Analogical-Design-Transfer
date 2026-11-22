(()=>{'use strict';
const D=window.EXPERIMENT,$=s=>document.querySelector(s),$$=s=>Array.from(document.querySelectorAll(s));
if(!D){document.body.innerHTML='<p>实验数据未加载，请打开完整报告目录中的 index.html。</p>';return;}
const order=['direct_reference','intent_analogy','data_first'];
const state={id:D.cases.some(c=>c.id===location.hash.slice(1))?location.hash.slice(1):'I07',repeat:1,stage:'selected'};
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const url=id=>D.assets[id]||'';
const decision={transfer:'迁移',reconstruct:'重构',reject:'拒绝'};
const verdict={accept_pilot:'初步可用',revise:'建议修改',reject:'不采用'};
const fields={id:'标识',stock:'库存',parent:'父节点',start:'开始',end:'结束',capacity:'装机容量',energy:'能量',temp:'温度',chemistry:'体系',order:'顺序',demand:'需求',source:'源节点',target:'目标节点',change:'净变化',year:'年份',anomaly:'异常值',load:'负载'};
const getCase=()=>D.cases.find(c=>c.id===state.id);
const current=(c,cond)=>c.methods[cond].find(x=>x.repeat===state.repeat);
let previousFocus=null,zoom=1;
function notify(message){$('#toast').textContent=message;$('#toast').classList.add('visible');setTimeout(()=>$('#toast').classList.remove('visible'),2600);}
function table(records,maxRows=records.length){
 const keys=Object.keys(records[0]||{});
 return `<div class="mini-table-wrap"><table class="mini-table"><thead><tr>${keys.map(k=>`<th>${esc(fields[k]||k)}</th>`).join('')}</tr></thead><tbody>${records.slice(0,maxRows).map(r=>`<tr>${keys.map(k=>`<td>${esc(r[k]||'—')}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
}
function openDetail(content){previousFocus=document.activeElement;$('#detail-body').innerHTML=content;$('#detail-dialog').showModal();$('#detail-body').scrollTop=0;}
function openImage(id,title){
 if(!id)return;
 previousFocus=document.activeElement;$('#image-title').textContent=title;$('#dialog-image').src=url(id);$('#dialog-image').alt=title;zoom=1;$('#image-dialog').showModal();setZoom();
}
function setZoom(){const width=Math.max(260,$('#zoom-canvas').clientWidth-48);$('#dialog-image').style.width=width*zoom+'px';$('#zoom-value').textContent=Math.round(zoom*100)+'%';}
function closeDialog(selector){$(selector).close();if(previousFocus?.isConnected)previousFocus.focus();}
function renderList(){
 const q=$('#case-search').value.trim().toLowerCase();
 const matches=D.cases.filter(c=>(c.title+' '+c.category+' '+c.description+' '+c.id).toLowerCase().includes(q));
 $('#case-list').innerHTML=matches.length?matches.map(c=>`<button class="case-link ${c.id===state.id?'active':''}" data-case="${c.id}" aria-pressed="${c.id===state.id}"><span class="case-id">${c.id}</span><span class="case-name">${esc(c.title)}<small>${esc(c.category)}${!c.target.synthetic?' · 真实数据':''}</small></span></button>`).join(''):'<p class="sidebar-note">没有匹配的案例，可换一个关键词。</p>';
}
function statusMarkup(v){
 const checked=v.checks.common_checks_pass;
 return `<span class="pill ${checked?'':'warn'}">${checked?'执行检查通过':'执行未通过'}</span><span class="pill ${v.review?.verdict==='accept_pilot'?'':'warn'}">${esc(verdict[v.review?.verdict]||'未复核')}</span>`;
}
function errorText(v){
 const e=(v.checks.errors||[]).join(' ');
 if(e.includes('stroke-dasharray'))return '当前绘图语法未支持虚线属性，未成功执行。';
 if(e.includes('unit differs'))return '标识列 id 的单位元数据检查未通过，未成功成图。';
 return '本方案未成功成图，原始回复和检查原因均保留。';
}
function card(c,cond){
 const e=current(c,cond),v=e[state.stage],m=D.methods[cond],methodIndex=order.indexOf(cond)+1;
 const image=v.png?`<div class="candidate-image"><button class="image-button" data-action="image" data-method="${cond}" aria-label="放大${esc(m.title)}效果图"><img src="${url(v.png)}" alt="${esc(c.title+'，'+m.title+'，重复'+state.repeat+(state.stage==='first'?'初稿':'最终选用稿'))}" loading="lazy"></button><span class="zoom-hint">点击放大 ↗</span></div>`:`<div class="failure-art"><span>×</span><strong>未成功成图</strong><small>${esc(errorText(v))}</small></div>`;
 const description=v.review?.verdict==='accept_pilot'?'同模型看图复核认为初步可用；仍需人工评价。':v.png?'复核仍指出可读性或关系表达问题，详情保留原始意见。':errorText(v);
 return `<article class="comparison-card ${cond==='intent_analogy'?'analogy':''}"><div class="method-card-heading"><h4><span class="method-index">0${methodIndex}</span>${esc(m.title)}</h4><p>${esc(m.desc)}</p></div>${image}<div class="candidate-info"><div class="candidate-status">${statusMarkup(v)}</div><p class="carrier-name">新意象：${esc(v.scene.vehicle_name)}</p><p class="review-snippet">${esc(description)}</p><div class="candidate-status"><span class="pill neutral">${esc(decision[v.scene.decision]||v.scene.decision)}</span><span class="pill neutral">${state.stage==='first'?'修复前初稿':e.adopted?'采用修复稿':'保留初稿'}</span></div><div class="card-actions"><button data-action="details" data-method="${cond}">方案与复核</button>${e.repair?`<button data-action="repair" data-method="${cond}">初稿 / 修复对照</button>`:''}${v.svg?`<a href="${url(v.svg)}" download="${c.id}-${cond}-r${state.repeat}.svg">下载 SVG</a>`:''}</div></div></article>`;
}
function renderCase(){
 const c=getCase(),s=c.source,d=c.target;
 const sourceImage=s.image?`<button class="image-button source-thumb-button" data-action="source" aria-label="放大来源参考图"><img class="source-thumb" src="${url(s.image)}" alt="${esc(s.title)}"></button>`:'<div class="concept-image" aria-label="用户提出的树到油桶概念">树 → 桶<small>文字概念，无原作图</small></div>';
 const units=Object.entries(d.units).filter(([k])=>d.primary_fields.includes(k)).map(([k,v])=>`${fields[k]||k}：${v}`).join('；');
 $('#case-content').innerHTML=`<div class="case-header"><div><p class="case-kicker">${c.id} · ${esc(c.category)}</p><h3>${esc(c.title)}</h3><p class="case-desc">${esc(c.description)}</p></div><span class="tag dataset-tag">${d.synthetic?'合成诊断数据':'NASA 真实数据'}</span></div><div class="source-target"><div class="source-panel"><p class="panel-label"><strong>参考来源</strong><span>${esc(s.kind)}</span></p><div class="source-inner">${sourceImage}<div><p class="source-name">${esc(s.title)}</p><p class="source-credit">${esc(s.creator)}</p>${s.url?`<a class="source-link" href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">作者项目与出处 ↗</a>`:'<p class="source-credit">一个对象代表一个地区，大小表达累计量；不假定父子层级。</p>'}</div></div></div><div class="data-panel"><p class="panel-label"><strong>目标数据</strong><span>${d.records.length} 条记录</span></p>${table(d.records,3)}<div class="more-data"><button class="plain-button" data-action="data">查看完整表格与单位 ↗</button><button class="plain-button" data-action="csv">下载 CSV</button></div></div></div><p class="look-note"><strong>看图要点：</strong>${esc(c.look)}</p><div class="comparison-controls"><div class="segmented" role="group" aria-label="显示版本"><button data-stage="first" aria-pressed="${state.stage==='first'}">修复前初稿</button><button data-stage="selected" aria-pressed="${state.stage==='selected'}">最终选用稿</button></div><div class="repeat-control"><span>独立调用</span><div class="segmented" role="group" aria-label="生成重复"><button data-repeat="1" aria-pressed="${state.repeat===1}">重复 1</button><button data-repeat="2" aria-pressed="${state.repeat===2}">重复 2</button></div></div></div><div class="comparison-grid">${order.map(cond=>card(c,cond)).join('')}</div><p class="repetition-note">${state.repeat===1?'重复 1 包含有额度的修复尝试；没有采用的修复稿也可在对照中查看。':'重复 2 没有获得修复机会：24 次修复额度已在重复 1 用尽。两次调用不是连续改进。'}</p><p class="case-interpretation"><strong>如何解释这个案例：</strong>${esc(c.note)}</p>`;
 renderList();
}
function detail(c,cond){
 const e=current(c,cond),v=e[state.stage],review=v.review||{},scene=v.scene;
 const errors=[...(v.checks.errors||[]),...(v.checks.traceability_errors||[])];
 const flags=errors.length?`<div class="detail-warning"><strong>原始检查记录：</strong>${errors.map(esc).join('；')}${(v.checks.traceability_errors||[]).length?'<br>释放说明被当作未保留规则引用的情况，详见页面的检查口径说明。':''}</div>`:'';
 const bind=scene.bindings.map(b=>({field:b.field,part:b.component_id,channel:b.channel,domain:b.domain_min+' – '+b.domain_max,unit:b.unit}));
 const bindingTable=`<div class="mini-table-wrap"><table class="mini-table"><thead><tr><th>字段</th><th>部件</th><th>通道</th><th>数值域</th><th>单位</th></tr></thead><tbody>${bind.map(b=>`<tr><td>${esc(b.field)}</td><td>${esc(b.part)}</td><td>${esc(b.channel)}</td><td>${esc(b.domain)}</td><td>${esc(b.unit)}</td></tr>`).join('')}</tbody></table></div>`;
 openDetail(`<h3 class="detail-title">${esc(c.title)}</h3><p class="detail-sub">${esc(D.methods[cond].title)} · 重复 ${state.repeat} · ${state.stage==='first'?'初稿':e.adopted?'采用的修复稿':'保留的初稿'}</p><div class="candidate-status">${statusMarkup(v)}</div>${flags}<section class="detail-section"><h4>设计思路 · 模型原始说明</h4><p>${esc(scene.analogy_summary)}</p><p><strong>新意象：</strong>${esc(scene.vehicle_name)}</p><p><strong>决策：</strong>${esc(decision[scene.decision])}；<strong>保留规则：</strong>${esc(scene.preserved_rule_ids.join('、')||'无 / 不适用')}；<strong>释放规则：</strong>${esc(scene.released_rule_ids.join('、')||'无 / 不适用')}</p></section><section class="detail-section"><h4>字段怎样控制图形</h4>${bindingTable}</section><section class="detail-section"><h4>实际看图复核 · 同模型单独调用</h4><div class="detail-review"><p>判断：${esc(verdict[review.verdict]||'未复核')}；意象辨识：${esc({yes:'可辨识',no:'未辨识',uncertain:'不确定'}[review.new_carrier_visible]||'—')}；来源继承：${esc({clear:'清楚',partial:'部分',absent:'未见',not_applicable:'不适用',uncertain:'不确定'}[review.reference_inheritance]||'—')}</p>${review.observed_problems?.length?`<ul>${review.observed_problems.map(s=>`<li>${esc(s)}</li>`).join('')}</ul>`:'<p>本次复核没有列出具体问题，不等于经过独立人工确认。</p>'}<p>${esc(review.limits||'')}</p></div></section><details class="audit-details"><summary>模型完整绘图规格与检查 JSON<span>＋</span></summary><pre>${esc(JSON.stringify({scene,checks:v.checks,review},null,2))}</pre></details><section class="detail-section"><button class="button" data-download-record="${cond}">下载本方案记录 JSON ↓</button></section>`);
}
function repair(c,cond){
 const e=current(c,cond),r=e.repair;if(!r)return;
 const thumb=(v,label)=>`<div><h4>${label}</h4>${v.png?`<button class="image-button" data-repair-image="${v.png}" data-label="${esc(label)}"><img src="${url(v.png)}" alt="${esc(label)}"></button>`:`<div class="failure-art"><strong>未成功成图</strong><small>${esc(errorText(v))}</small></div>`}<div class="candidate-status">${statusMarkup(v)}</div></div>`;
 openDetail(`<h3 class="detail-title">${esc(c.title)} · 修复对照</h3><p class="detail-sub">${esc(D.methods[cond].title)} · 重复 ${state.repeat} · ${e.adopted?'修复稿被采用':'修复稿未被采用，最终保留初稿'}</p><p class="detail-warning">修复最多一次。被采用仅表示程序检查通过且复核判断不更差，不保证所有可读性问题已解决。</p><div class="repair-grid">${thumb(e.first,'修复前初稿')}${thumb(r,'本次修复稿')}</div><section class="detail-section"><h4>初稿复核提出的修改方向</h4><ul>${(e.first.review?.repair_instructions||[]).map(x=>`<li>${esc(x)}</li>`).join('')}</ul><h4>修复后仍被指出的问题</h4>${r.review?.observed_problems?.length?`<ul>${r.review.observed_problems.map(x=>`<li>${esc(x)}</li>`).join('')}</ul>`:'<p>本次复核未列出具体问题。</p>'}</section>`);
}
function dataDetail(c){
 const d=c.target;
 openDetail(`<h3 class="detail-title">${esc(c.title)} · 目标数据</h3><p class="detail-sub">${d.synthetic?'合成诊断表，不用于现实结论':'NASA GISTEMP 真实年均数据'} · ${d.records.length} 条记录</p><section class="detail-section">${table(d.records)}<h4 style="margin-top:24px">字段与单位</h4>${Object.entries(d.units).map(([k,v])=>`<p><strong>${esc(fields[k]||k)} / ${esc(k)}</strong>：${esc(v)}</p>`).join('')}${d.provenance?`<p>转换说明：${esc(d.provenance.transformation)}</p><p>引用：${esc(d.provenance.citation)}</p><p><a class="text-link" href="${esc(d.provenance.metadata_url)}" target="_blank" rel="noopener noreferrer">NASA 数据说明 ↗</a></p>`:''}</section><button class="button" data-download-csv="true">下载完整 CSV ↓</button>`);
}
function download(name,text,type='application/json'){const blob=new Blob([text],{type:type+';charset=utf-8'}),u=URL.createObjectURL(blob),a=document.createElement('a');a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),2000);notify('已准备下载');}
function csv(c){const records=c.target.records,keys=Object.keys(records[0]),quote=x=>'"'+String(x??'').replace(/"/g,'""')+'"';download(c.id+'-'+c.target.id+'.csv','\ufeff'+[keys,...records.map(r=>keys.map(k=>r[k]))].map(row=>row.map(quote).join(',')).join('\r\n'),'text/csv');}
$('#case-search').addEventListener('input',renderList);
$('#case-list').addEventListener('click',event=>{const button=event.target.closest('[data-case]');if(!button)return;state.id=button.dataset.case;renderCase();if(innerWidth<800)$('#case-content').scrollIntoView({behavior:'smooth',block:'start'});});
$('#case-content').addEventListener('click',event=>{
 const button=event.target.closest('button');if(!button)return;
 if(button.dataset.stage){state.stage=button.dataset.stage;renderCase();return;}
 if(button.dataset.repeat){state.repeat=Number(button.dataset.repeat);renderCase();return;}
 const c=getCase(),cond=button.dataset.method;
 switch(button.dataset.action){case'image':{const v=current(c,cond)[state.stage];openImage(v.png,c.id+' · '+D.methods[cond].title+' · 重复 '+state.repeat);break;}case'source':openImage(c.source.image,'参考来源 · '+c.source.title);break;case'details':detail(c,cond);break;case'repair':repair(c,cond);break;case'data':dataDetail(c);break;case'csv':csv(c);break;}
});
$('#detail-body').addEventListener('click',event=>{const b=event.target.closest('button');if(!b)return;if(b.dataset.repairImage){openImage(b.dataset.repairImage,b.dataset.label);return;}if(b.dataset.downloadRecord){const c=getCase(),e=current(c,b.dataset.downloadRecord);download(c.id+'-'+b.dataset.downloadRecord+'-r'+state.repeat+'.json',JSON.stringify({case:c.id,condition:b.dataset.downloadRecord,repeat:state.repeat,version:state.stage,...e[state.stage]},null,2));}if(b.dataset.downloadCsv)csv(getCase());});
$('#image-close').addEventListener('click',()=>closeDialog('#image-dialog'));$('#detail-close').addEventListener('click',()=>closeDialog('#detail-dialog'));
$('#zoom-in').addEventListener('click',()=>{zoom=Math.min(4,zoom+.25);setZoom();});$('#zoom-out').addEventListener('click',()=>{zoom=Math.max(.5,zoom-.25);setZoom();});
for(const dialog of $$('dialog'))dialog.addEventListener('click',e=>{if(e.target===dialog){const rect=dialog.getBoundingClientRect();if(e.clientX<rect.left||e.clientX>rect.right||e.clientY<rect.top||e.clientY>rect.bottom)dialog.close();}});
window.addEventListener('resize',()=>{if($('#image-dialog').open)setZoom();});
const hero=D.cases.find(c=>c.id==='I07').methods.intent_analogy[0].selected;
$('#hero-image').src=url(hero.png);$('#hero-open').addEventListener('click',()=>openImage(hero.png,'I07 · 正负变化油桶 · 实际选用稿'));
$('#result-rows').innerHTML=D.stats.map(s=>`<tr class="${s.condition==='intent_analogy'?'highlight-row':''}"><td>${esc(D.methods[s.condition].title)}</td><td><span class="number">${s.first_common_pass}</span><span class="denom"> / 22</span></td><td><span class="number">${s.first_review_usable}</span><span class="denom"> / 22</span></td><td>${s.active_rendered} / 22</td><td>${s.active_review_usable} / 22</td><td>${s.repairs_attempted} / ${s.repairs_adopted}</td></tr>`).join('');
for(const a of $$('.document-links a'))a.addEventListener('click',e=>{const key=a.getAttribute('href');if(D.documents?.[key]){e.preventDefault();download(key,D.documents[key],'text/markdown');}});
if(location.protocol==='file:')for(const a of $$('a[download=""]'))if(a.getAttribute('href')==='analogy-experiment-report.html')a.href=location.href;
renderCase();
})();
