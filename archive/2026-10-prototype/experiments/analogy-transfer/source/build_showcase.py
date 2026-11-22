"""Publishable, credential-free export of saved experiments. Never reruns models."""
from pathlib import Path
import base64, copy, csv, hashlib, json, mimetypes, shutil

ROOT=Path(__file__).resolve().parents[1]
SITE=ROOT/'source/showcase-site'
DIST=SITE/'dist'
RUN=ROOT/'build/intent_transfer'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def main():
 DIST.mkdir(exist_ok=True);(DIST/'assets').mkdir(exist_ok=True)
 assets={}
 def asset(p):
  p=Path(p)
  if not p.exists():return None
  raw=p.read_bytes();name=hashlib.sha256(raw).hexdigest()[:18]+p.suffix
  dest=DIST/'assets'/name
  if not dest.exists():shutil.copyfile(p,dest)
  assets[name]='assets/'+name
  return name
 b=read(ROOT/'source/intent/bundle.json');results=read(RUN/'results.json');audit=read(RUN/'assessment.json');refs={r['id']:r for r in b['references']};datasets={d['id']:d for d in b['datasets']}
 briefs={
 'I01':('树的大小 → 油桶库存','数量比较','从你提出的树到油桶概念出发，比较四个地区的非负库存。','看液位、桶宽等不同实现如何承担量值比较；它们是否都使用统一的零点与量程？','本案例来源是用户概念种子，没有原作图片。新图是本实验重新生成的油桶方案。'),
 'I02':('生命之树 → 油桶层级','层级与聚合','保留实际父子关系，用油桶节点表达库存。','检查连接是否来自数据；父节点包含后代库存，跨层相加会重复计算。','类比组有标识列单位检查问题。重复 2 未成图，不能当作一张数值错误的图。'),
 'I03':('罂粟花 → 风机项目','区间与数量','用新意象表达项目的起止年份及装机容量。','起止区间与容量应承担不同表达角色。部分方案的标签接近下一行，需要注意归属。','来源的纪念象征与目标容量的含义不同，这一案例主要体现选择性借鉴和重构。'),
 'I04':('电影花朵 → 电池属性','多属性','同时表达电池能量、温度与化学体系。','三类信息的单位与类型不同。观察部件分工、类别图例，以及左右边缘的长标签。','部分成图的左侧文字被裁切。程序通过并不代表文字已经可读。'),
 'I05':('食物节律 → 月份卫星','周期与数量','用卫星意象呈现年度月份顺序及需求变化。','从 M01 顺时针阅读，比较同一尺度下的需求；月份与下一年的连接有真实周期含义。','周期组织较清楚，但仍需判断参考机制是否超出了普通圆形排列加图标。'),
 'I06':('风的流动 → 管线阀门','有向网络','将移动的概念转到有源、目标和数量的离散能源网络。','观察箭头、边上数量和节点关系；入边不应重叠到难以辨识。','连续风场和离散网络是两种表示。这是刻意标出的弱类比，不能称原关系完全保持。'),
 'I07':('树的积累 → 油桶净变化','正负与零点','把非负累计量的概念改造成正负净变化表达。','桶体保持固定，计量条围绕零线向上或向下变化；负值不是负液体。','这是较清楚的重构案例。无参考条件也能生成类似表达，因此不能单独证明类比流程的优势。'),
 'I08':('层级树 → 平级地区库存','结构冲突','用没有父子关系的地区表，检验是否会强行继承树的层级。','平级地区之间不应出现虚构连接。合理的结果可能需要放弃来源的核心层级。','放弃不适配关系可以是正确决策，但不应被统计为成功继承了全部来源机制。'),
 'I09':('升温条纹 → 温度计','真实时间序列','用 NASA GISTEMP 2015–2024 年年均异常测试真实数据适配。','按年份顺序比较异常值；基准是 1951–1980 年均值，不是绝对温度。','部分图的年份和数值被下一行温度计遮住。这是执行正确而视觉表达仍失败的直接例子。'),
 'I10':('文学结构 → 服务器机柜','层级与负载','把文学结构的组织启发用于服务器层级与负载。','检查真实的六条父子边，观察机柜中负载标记与节点标签的关系。','部分竖向连接穿过父节点名称和数值，需要布局避让。'),
 'I11':('音乐设计草图 → 机械仪表','序列与周期','从作者的映射草图借鉴组织机制，适配月份需求。','区分一次性歌曲的时间序列与年度月份的周期，不因原作呈圆形就默认循环。','参考图是作者过程草图，不是成品海报。来源事实、推断和新方案的关系应分别说明。')}
 methods={'direct_reference':{'title':'直接参考图','short':'直接参考','desc':'提供参考图、新数据和指定意象，让模型自行适配。'},'intent_analogy':{'title':'设计意图约束的类比','short':'类比流程','desc':'提供冻结的来源规则卡，逐条说明保留、释放和必要重构。'},'data_first':{'title':'只按新数据设计','short':'数据优先','desc':'不提供参考图或来源卡，根据相同数据和指定意象设计。'}}
 export=dict(title='类比设计实验',generated_date='2026-10-26',finished_at=results['status']['finished_at'],methods=methods,stats=audit['conditions'],cases=[],assets=assets,notes={
  'scope':'本页展示已完成实验的真实输出。三个嵌套闭环是后续规划，尚未运行。',
  'evaluation':'可用是同一模型的单独看图复核给出的 accept_pilot，不是独立专家评价。',
  'repair':'24 次修复尝试都发生在重复 1，各组机会不同；方法比较以修复前初稿为主。',
  'checks':'初稿的 3 次执行失败涉及 SVG 属性支持及标识字段单位检查，不直接证明模型改错了数值。',
  'trace':'原始追溯检查将解释已释放规则的 alignment 条目判为错误。事后核对 22/22 的规则编号与集合一致；这不证明视觉继承正确，也不替换原始记录。'})
 def version(folder,review=None):
  s=read(folder/'result.json');checks=read(folder/'checks.json')
  return dict(png=asset(folder/'scene.png') if checks.get('rendered') else None,svg=asset(folder/'scene.svg') if checks.get('rendered') else None,scene=s,checks={k:v for k,v in checks.items() if k!='compiler_sha256'},review=review)
 for c in b['cases']:
  ref=refs[c['reference']];d=datasets[c['dataset']];title,category,desc,look,note=briefs[c['id']]
  with (ROOT/d['csv']).open(encoding='utf-8',newline='') as f:records=list(csv.DictReader(f))
  source=dict(title=ref['title'],creator=ref['creator'],url=ref.get('url'),image=asset(ROOT/ref['local_image']) if ref.get('local_image') else None,synthetic=bool(ref.get('synthetic_source')),kind='作者设计草图' if ref['id']=='oddity' else '用户概念种子' if ref.get('synthetic_source') else '参考作品')
  target=dict(id=d['id'],synthetic=d['synthetic'],units=d['units'],records=records,primary_fields=d['primary_fields'],provenance=d.get('provenance'))
  item=dict(id=c['id'],title=title,category=category,description=desc,look=look,note=note,source=source,target=target,methods={})
  for cond in methods:
   entries=[]
   for repeat in [1,2]:
    row=next(x for x in results['candidates'] if x['case']==c['id'] and x['condition']==cond and x['repeat']==repeat)
    stem=f'{c["id"]}_{cond}_r{repeat}';first_folder=RUN/'jobs'/('scene_'+stem);first_review=read(RUN/'jobs'/('review_'+stem)/'result.json')
    selected=version(RUN/row['folder'],row['render_review']);first=version(first_folder,first_review)
    repair_folder=RUN/'jobs'/('repair_'+stem);repair=None
    if (repair_folder/'checks.json').exists():
     rp=RUN/'jobs'/('rereview_'+stem)/'result.json';repair=version(repair_folder,read(rp) if rp.exists() else None)
    entries.append(dict(repeat=repeat,adopted=bool(row['revision']),repair_attempted=bool(row.get('repair_attempted')),first=first,selected=selected,repair=repair))
   item['methods'][cond]=entries
  export['cases'].append(item)
 # Copy only the requested report and method explanation. Do not publish worker
 # logs, prompts, login metadata, credentials, or the user's source repository.
 export['documents']={}
 for name in ['RESULTS.md','INTENT_PIPELINE.md','CLOSED_LOOP.md']:
  text=(ROOT/name).read_text(encoding='utf-8')
  (DIST/name).write_text(text,encoding='utf-8')
  export['documents'][name]=text
 font=ROOT/'assets/fonts/ShowcaseCJK.woff'
 fontkey=asset(font);fontpath=assets.pop(fontkey)
 shutil.copyfile(ROOT/'assets/fonts/LICENSE',DIST/'FONT-LICENSE.txt')
 (DIST/'experiment-data.js').write_text('window.EXPERIMENT='+json.dumps(export,ensure_ascii=False).replace('</','<\\/')+';',encoding='utf-8')
 for src,dest in [('index.html','index.html'),('style.css','style.css'),('app.js','app.js')]:shutil.copyfile(SITE/src,DIST/dest)
 css='@font-face{font-family:"Noto Sans CJK SC";src:url("'+fontpath+'") format("woff");font-display:swap}\n'+(SITE/'style.css').read_text(encoding='utf-8')
 (DIST/'style.css').write_text(css,encoding='utf-8')
 # A complete offline HTML document: all images and editable SVG downloads are
 # embedded once in the asset map, and no fetch or external library is required.
 offline=copy.deepcopy(export)
 for key,rel in assets.items():
  raw=(DIST/rel).read_bytes();mime=mimetypes.guess_type(rel)[0] or 'application/octet-stream'
  offline['assets'][key]='data:'+mime+';base64,'+base64.b64encode(raw).decode('ascii')
 page=(SITE/'index.html').read_text(encoding='utf-8')
 offline_css=css.replace(fontpath,'data:font/woff;base64,'+base64.b64encode(font.read_bytes()).decode('ascii'))
 page=page.replace('<link rel="stylesheet" href="style.css">','<style>'+offline_css+'</style>')
 page=page.replace('<script src="experiment-data.js"></script>','<script>window.EXPERIMENT='+json.dumps(offline,ensure_ascii=False).replace('</','<\\/')+';</script>')
 page=page.replace('<script src="app.js" defer></script>','<script>document.addEventListener("DOMContentLoaded",function(){'+(SITE/'app.js').read_text(encoding='utf-8').replace('</','<\\/')+'});</script>')
 (DIST/'analogy-experiment-report.html').write_text(page,encoding='utf-8')
 print(json.dumps(dict(cases=len(export['cases']),candidates=sum(len(a) for c in export['cases'] for a in c['methods'].values()),assets=len(assets),offline_html_bytes=(DIST/'analogy-experiment-report.html').stat().st_size),ensure_ascii=False))
if __name__=='__main__':main()
