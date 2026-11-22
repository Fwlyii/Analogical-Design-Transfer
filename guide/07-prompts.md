# 07 提示词模板

每个模板保存为 `prompts/<模板名>.j2`，使用 Jinja2 语法。文件内用 `{# system #}` 和 `{# user #}` 两行注释分隔 system 和 user 两段，由 `prompts.py` 负责拆分。

**通用约定**：

- 所有模板的 system 段末尾都加上一句：`只输出一个 JSON 对象，不要输出任何解释、Markdown 或代码块标记。`（下文省略）
- `{{ relation_types }}` 渲染为词表中每一项的 `id：名称——定义`，每行一项；`{{ channels }}` 同理。
- `{{ taxonomy_subdomains }}` 渲染为 `子领域编号：顶层名称 / 子领域名称`，每行一项，只列出调用方允许的范围。
- 每个模板下方的“输出模型”是代码中用于校验的 pydantic 类。没有在 02 中定义的类，要在 `models.py` 中按这里给出的字段补上。
- 校验失败重试时，在 user 段末尾追加：`上一次的输出没有通过校验，错误如下：{{ error }}。请修正后重新输出完整的 JSON。`

## 模板一览

| 模板名 | 阶段 | 角色 | 输出模型 |
| --- | --- | --- | --- |
| `l0_queries` | L0 | judge | `L0QueriesOut` |
| `l0_screen` | L0 | vision | `ScreenOut` |
| `l0_describe` | L0 | vision | `DescribeOut` |
| `l2_extract` | L2 | extractor | `ExtractOut` |
| `l3_forbidden_terms` | L3 | judge | `ForbiddenTermsOut` |
| `l3_abstract` | L3 | judge | `AbstractOut` |
| `l3_reverse_guess` | L3 | decoder | `GuessOut` |
| `s1_brief` | S1 | judge | `Brief` |
| `s2_attribute_map` | S2 | judge | `AttributeMapOut` |
| `s3_generate` | S3 | generator | `GenerateOut` |
| `s3_rewrite_description` | S3 | judge | `RewriteOut` |
| `g3_decode` | S4/G3 | decoder | `DecodeOut` |
| `g3_judge` | S4/G3 | judge | `DecodeJudgeOut` |
| `g4_queries` | S4/G4 | judge | `QueriesOut` |
| `g4_judge` | S4/G4 | judge | `PriorJudgeOut` |
| `s5_glyph` | S5 | generator | `GlyphOut` |
| `s5_full_svg` | S5（仅消融） | generator | `FullSvgOut` |
| `s6_review` | S6 | judge | `PersonaReview` |
| `s6_pairwise` | S6 | judge | `PairwiseOut` |

---

## l0_queries

```jinja
{# system #}
你擅长为图片检索编写关键词。
{# user #}
我想在开放许可的图片库中，找到用某种具体事物来表达抽象概念的设计（插画、图标、信息图）。
本次要找的关系类型：{{ relation_type.id }}：{{ relation_type.name }}——{{ relation_type.definition }}
这类关系常见的目标概念：{{ relation_type.typical_attributes | join("、") }}

请编写中文和英文检索词各 {{ n }} 条：
- 每条 2–5 个词，要能搜到“表达某个概念的画面”，而不是普通的物品照片；
- 可以组合“隐喻 / 插画 / 图标 / 信息图”或“metaphor / illustration / icon / infographic”；
- 各条之间的目标概念尽量不同。

输出格式：{"queries": [{"lang": "zh", "q": "..."}, {"lang": "en", "q": "..."}]}
```

## l0_screen

```jinja
{# system #}
你是视觉设计研究员，负责从图片中挑出“视觉隐喻设计”。
{# user #}
请看这张图片（来源标题：{{ hit.title }}），回答：
1. is_metaphor_design：这张图是否用一种具体事物（source）的性质，来表达另一个抽象概念或数值（target）？普通的物品照片、纯装饰图案、Logo、以文字为主的海报，都算 false。
2. 如果是，target 和 source 分别是什么？
3. contains_identifiable_person：画面中是否有能认出具体身份的真人？
4. confidence：你对第 1 题判断的把握，0–1。
5. reason：一句话说明判断依据。

输出格式：{"is_metaphor_design": true, "target": "...", "source": "...", "contains_identifiable_person": false, "confidence": 0.0, "reason": "..."}
```

输出模型 `ScreenOut`：字段同输出格式；`is_metaphor_design` 为 false 时，`target` 和 `source` 可以为空字符串。

## l0_describe

```jinja
{# system #}
你是视觉设计研究员，负责把隐喻设计转写成简洁的文字示例。
{# user #}
请用 2–4 句中文描述这张图片，依次写清楚：
1. 画面中有什么（具体事物、数量、排列）；
2. 它们怎么变化，或者不同状态之间有什么区别（例如“越……越……”“随着……逐渐……”）；
3. 这个设计想表达什么概念。
不要照抄图中的文字或水印，不要评价好坏。

输出格式：{"description": "...", "title": "用不超过 12 个字概括：<事物>表示<概念>"}
```

输出模型 `DescribeOut`：`description: str`，`title: str`。`title` 只在来源标题为空或是纯文件名时，用来填写 `source_ref.title`。

## l2_extract

```jinja
{# system #}
你是视觉隐喻分析专家，擅长拆解一个设计“借用了什么事物的什么性质，来表达什么”。
{# user #}
请分析下面这个设计示例，拆解它的隐喻映射结构。

示例描述：
{{ exemplar.description }}

要求：
1. target：示例要表达的目标概念，用一个短语。
2. source_surface：画面中出现的所有具体物件、材料、动作和自然现象，列出 3–8 项，每项是一个词或短语。
3. source_domain：从下列子领域中选出最贴切的一个，只填编号：
{{ taxonomy_subdomains }}
4. relations：逐条说明“源事物的哪个性质（source_property）”对应“目标的哪个属性（target_attribute）”。
   relation_type 只能从下列选项中选：
{{ relation_types }}
   channel 只能从下列选项中选：
{{ channels }}
   至少要有一条关系的 relation_type 能够编码数值。
5. why_it_works：用一句话说明这个设计为什么有效，不要提到任何具体物件的名字。
6. affect：它传达的情绪，1–3 个词。
7. cultural_assumptions：理解它需要的文化前提，可以为空。

输出格式：
{"target": "...", "source_surface": ["..."], "source_domain": "...",
 "relations": [{"source_property": "...", "target_attribute": "...", "relation_type": "...", "channel": "..."}],
 "affect": ["..."], "why_it_works": "...", "cultural_assumptions": ["..."]}
```

输出模型 `ExtractOut`：即 `MMS` 去掉 `exemplar_id`、`source_ref`、`extraction_consistency` 三个字段。

## l3_forbidden_terms

```jinja
{# system #}
你是中英文词汇专家。
{# user #}
对下面每个词，列出它的同义词、俗称、方言常用叫法、英文名，以及 1–2 个上位词（更大的类别）。每个词最多列 10 项。

词语：{{ terms | join("、") }}

输出格式：{"terms": {"<原词>": ["...", "..."]}}
```

输出模型 `ForbiddenTermsOut`：`terms: dict[str, list[str]]`。

## l3_abstract

```jinja
{# system #}
你擅长把具体的设计提炼成可以迁移到任何领域的抽象关系。
{# user #}
下面是一个设计示例的映射结构：
{{ mms | tojson(indent=2) }}

请把它改写成只描述“关系”的抽象结构：读者看完能明白这个设计的道理，但猜不出原来用的是什么事物。

要求：
1. abstract_description：2–3 句话，用“整体”“单元”“层”“外力”“容器”等抽象词描述元素，说明它们如何变化，以及变化如何对应数值。
2. relations：对原结构中的每条关系，给出一个抽象角色名 role（不能出现具体事物），relation_type 和 channel 保持不变。
3. fits_attributes：这个结构还适合表达哪些指标属性，列出 3–6 个词。
4. structure_name：用 2–4 个英文单词概括这个结构，例如 "discrete depletion"。
5. 以下词语绝对不能出现在任何字段中：{{ forbidden_terms | join("、") }}
{% if feedback %}
上一次的问题：{{ feedback }}
{% endif %}

输出格式：
{"abstract_description": "...", "relations": [{"role": "...", "relation_type": "...", "channel": "..."}],
 "fits_attributes": ["..."], "structure_name": "..."}
```

输出模型 `AbstractOut`：字段同输出格式。

## l3_reverse_guess

```jinja
{# system #}
你是一个猜谜高手。
{# user #}
下面这段话是对某个视觉设计的抽象描述，原设计用一种具体事物来表达某个概念。

描述：{{ abstract_description }}

请猜出原设计最可能使用的 5 种具体事物，按可能性从高到低排列。

输出格式：{"guesses": ["...", "...", "...", "...", "..."]}
```

输出模型 `GuessOut`：`guesses: list[str]`，长度为 5。

## s1_brief

```jinja
{# system #}
你是资深的信息设计师，负责把一句模糊的需求整理成清晰的设计简报。
{# user #}
需求：{{ request }}

请输出设计简报：
1. brief_id：用英文小写字母和连字符概括指标，不超过 40 个字符，例如 remaining-time。
2. metric：要表达的指标名称（中文）。
3. value_range：min、max、unit、levels。需求中没有说明档位数时，levels 取 5。
4. attributes：这个指标的语义属性，3–6 个，例如“递减”“不可逆”“有界”“需要一眼看懂”。
5. affect：希望传达的情绪，1–3 个词。
6. context：medium 写明展示媒介和尺寸；audience 写明目标人群及其文化背景。需求中没有提到时，默认为“手机界面小图标，48–96px”和“中文用户”。
7. forbidden：表达这个指标时最常见、最俗套的 3–6 个意象。

输出格式：
{"brief_id": "...", "metric": "...", "value_range": {"min": 0, "max": 0, "unit": "...", "levels": 5},
 "attributes": ["..."], "affect": ["..."], "context": {"medium": "...", "audience": "..."}, "forbidden": ["..."]}
```

## s2_attribute_map

```jinja
{# system #}
你熟悉视觉编码中的关系类型。
{# user #}
指标：{{ brief.metric }}
指标属性：{{ brief.attributes | join("、") }}

可选的关系类型：
{{ relation_types }}

请找出表达这个指标需要的关系类型。最能体现指标本质的 1–2 个，weight 为 1.0；其余起辅助作用的，weight 为 0.5。external_cause 和 other 的 weight 只能是 0.5。每项用一句话说明理由（because）。

输出格式：{"required_relations": [{"relation_type": "...", "weight": 1.0, "because": "..."}]}
```

输出模型 `AttributeMapOut`：`required_relations: list[RequiredRelation]`。

## s3_generate

```jinja
{# system #}
你是富有想象力的视觉隐喻设计师。你的任务是为一个抽象的关系结构寻找全新的具体意象：道理要一致，外观要完全不同。
{# user #}
## 要表达的指标
{{ brief.metric }}（{{ brief.value_range.min }}–{{ brief.value_range.max }} {{ brief.value_range.unit }}，分 {{ brief.value_range.levels }} 档）
展示媒介：{{ brief.context.medium }}；目标人群：{{ brief.context.audience }}
希望传达的情绪：{{ brief.affect | join("、") }}

## 要借用的关系结构
{{ structure.abstract_description }}
结构中的角色：
{% for r in structure.relations %}- {{ r.role }}（{{ r.relation_type }}，{{ r.channel }}）
{% endfor %}

## 约束
1. 意象必须来自以下子领域，domain 字段填编号：
{{ taxonomy_subdomains }}
2. 不能使用这些意象：{{ brief.forbidden | join("、") }}
3. 意象要具体，并且目标人群一眼就能认出来。
4. mapping：结构中的每个角色都要有且只有一项对应。只有不编码数值的角色（external_cause、other）可以写 "omitted": true 并说明原因。
5. primary_encoding：指出哪个元素承载数值。channel 只能是 {{ renderable_channels | join("、") }}，并且要与结构中能编码数值的某个角色的 channel 一致。direction 写 more_means_larger 或 more_means_smaller。unit_glyph_hint 用一句话描述单个元素的外形，用于画成简单的图标。
6. visual_description：只描述画面上看得到的东西（元素、数量、排列、变化），不能出现“{{ brief.metric }}”，也不能出现“表示、代表、象征、对应、意味、说明”这类解释含义的词。
7. 这 {{ n }} 个候选之间要尽量不同，不要集中在同一个子领域。
{% if memory %}
## 不要再生成（之前因为以下原因被淘汰）
{% for m in memory %}- {{ m.imagery }}：{{ m.reason }}
{% endfor %}
{% endif %}
{% if g3_hint %}写作提醒：{{ g3_hint }}{% endif %}

请输出 {{ n }} 个候选：
{"candidates": [{"imagery": "...", "domain": "...", "visual_description": "...",
  "mapping": [{"element": "...", "role": "...", "relation_type": "...", "channel": "...", "meaning": "...", "omitted": false}],
  "primary_encoding": {"element": "...", "channel": "...", "direction": "...", "unit_glyph_hint": "..."},
  "rationale": "为什么这个意象和结构契合，一两句话"}]}
```

输出模型 `GenerateOut`：`candidates: list[CandidateDraft]`。`CandidateDraft` 即 `Candidate` 去掉 `candidate_id`、`structure_id`、`round`、`band`、`status`、`failures`，这些字段由代码填写。

## s3_rewrite_description

```jinja
{# system #}
你是一位只描述画面、不做解释的图片描述员。
{# user #}
请改写下面这段画面描述：保留所有视觉信息（元素、数量、排列、变化），删去所有解释含义的内容，不能出现“{{ metric }}”，也不能出现“表示、代表、象征、对应、意味、说明”。

原文：{{ visual_description }}

输出格式：{"visual_description": "..."}
```

## g3_decode

```jinja
{# system #}
你是一位第一次看到这个图标的普通用户。
{# user #}
下面是一个小图标的画面描述。这个图标用来显示「{{ metric }}」。

画面描述：{{ visual_description }}

请凭直觉回答：
1. primary：画面中哪个元素在显示数值？这个元素怎样变化时，数值更大？（direction 填 more_means_larger 或 more_means_smaller）
2. readings：画面中还有哪些元素，你觉得它们分别想传达什么？relation_guess 从下列选项中选：
{{ relation_types }}
3. confidence：你对上面判断的把握，0–1。

输出格式：
{"primary": {"element": "...", "direction": "..."},
 "readings": [{"element": "...", "meaning": "...", "relation_guess": "..."}],
 "confidence": 0.0}
```

输出模型 `DecodeOut`：字段同输出格式。

## g3_judge

```jinja
{# system #}
你是严格、公正的评分员。
{# user #}
设计者预期的读法：
{{ intended | tojson(indent=2) }}

一位用户实际读出来的：
{{ reading | tojson(indent=2) }}

请逐条判断，预期读法中的每一项是否被用户读出来了。只要元素指的是同一个东西、含义基本一致，就算读出，不要求措辞相同。
另外判断用户读出的承载数值的元素和方向，是否与 primary_encoding 一致（primary_recovered）。

输出格式：
{"items": [{"role": "...", "recovered": true, "why": "..."}],
 "recovered_count": 0, "total_count": 0, "primary_recovered": true}
```

输出模型 `DecodeJudgeOut`：字段同输出格式。代码会用 `items` 重新计算 `recovered_count` 和 `total_count`，以重新计算的结果为准。

## g4_queries

```jinja
{# system #}
你擅长为查新编写检索词。
{# user #}
请为下面这个设计想法编写检索词，用来查找网上或论文中是否已经有人做过相同的设计：
目标：{{ triple.target }}；意象：{{ triple.source }}；映射：{{ triple.mapping }}

要求：中文 2 条，英文 2 条；每条都要同时包含意象和目标（或它们的近义词），可以加上“图标”“可视化”“隐喻”“icon”“visualization”“metaphor”等词。

输出格式：{"queries": [{"lang": "zh", "q": "..."}, {"lang": "en", "q": "..."}]}
```

## g4_judge

```jinja
{# system #}
你是严格的查新审查员。
{# user #}
待查的设计想法：目标「{{ triple.target }}」，意象「{{ triple.source }}」，映射「{{ triple.mapping }}」。

检索结果：
{% for h in hits %}[{{ loop.index }}] {{ h.title }} | {{ h.url }} | {{ h.snippet }}
{% endfor %}

逐条判断：
- same_triple：用同一种意象表达同一个（或几乎相同的）目标，且映射方式基本一致；
- related：意象相同但目标不同，或者目标相同但意象不同；
- unrelated：其他情况。
只能根据标题和摘要判断，不确定时选 related。对第一条 related 的结果，另外用一句话说明它与待查想法的区别（why_different）。

输出格式：{"labels": [{"index": 1, "label": "unrelated", "reason": "..."}], "why_different": "..."}
```

## s5_glyph

```jinja
{# system #}
你是图标设计师，只用简单的几何图形绘制扁平风格的 SVG 图标。
{# user #}
请画出单个元素：{{ unit_glyph_hint }}

要求：
- 画布 viewBox="0 0 100 100"，图形居中，四周留出约 10% 的空白；
- 只能使用 path、circle、ellipse、rect、polygon、polyline、line、g 元素；
- 颜色只能用 {{ palette[0] }}（主色）和 {{ palette[1] }}（描边色），背景保持透明；
- 不能使用文字、渐变、滤镜、图片或外部引用；
- 图形要完整、封闭，缩小到 10px 时仍然能看出是什么。

同时给出排列方式（用于把多个元素排成一个图标，模板：{{ template }}）：
- arrangement：row / column / grid / arc；
- spacing：元素间距与元素尺寸之比，取 0.1–0.5；
- backbone：是否需要一条贯穿所有元素的线（例如竹签、绳子）。

输出格式：{"svg": "<svg ...>...</svg>", "layout": {"arrangement": "row", "spacing": 0.2, "backbone": false}}
```

## s5_full_svg（仅用于消融实验 A4）

```jinja
{# system #}
你是图标设计师。
{# user #}
请根据以下描述，画出第 {{ k }} 档的完整图标（共 {{ levels }} 档，第 0 档最少，第 {{ levels }} 档最多）：
{{ visual_description }}
承载数值的元素：{{ primary.element }}；本档应画出的量：{{ amount }}。
要求：viewBox="0 0 100 100"；只用 {{ palette | join("、") }} 这几种颜色；不能使用文字。

输出格式：{"svg": "<svg ...>...</svg>"}
```

## s6_review

```jinja
{# system #}
{{ persona_intro }}
{# user #}
设计简报：{{ brief | tojson }}

候选设计：
- 意象：{{ c.imagery }}
- 画面：{{ c.visual_description }}
- 映射表：{{ c.mapping | tojson }}
- 承载数值的元素：{{ c.primary_encoding | tojson }}
- 闸门摘要：{{ gate_summary }}
- 渲染测试摘要：{{ render_summary }}
{% if source_exemplars %}
该设计借用结构的来源示例：
{% for e in source_exemplars %}- {{ e.title }}：{{ e.description }}
{% endfor %}
{% endif %}

请按 1–7 分评分（7 分最好）：
originality（新意）、clarity（一眼能否看懂）、appeal（美观与亲和）、cultural_fit（文化适切）、copy_risk（7 表示与来源示例几乎没有相似之处）。
如果存在必须淘汰的问题（例如冒犯、误导、与来源示例几乎一样、根本看不出数值），fatal_issue 填 true，并在 comment 中说明。

输出格式：{"persona": "{{ persona }}", "originality": 1, "clarity": 1, "appeal": 1, "cultural_fit": 1, "copy_risk": 1, "fatal_issue": false, "comment": "..."}
```

各角色的 `persona_intro`：

| persona | persona_intro |
| --- | --- |
| `designer` | 你是有十年经验的视觉设计师，重视美感、新意和细节完成度。 |
| `user` | 你是一位普通的手机用户，没有设计背景，只关心能不能一眼看懂。 |
| `plagiarism` | 你是设计比赛的抄袭审查员，专门判断一个设计是不是对来源作品的换皮。 |
| `culture` | 你是熟悉 {{ brief.context.audience }} 的文化顾问，关注意象在该文化中的含义、联想和忌讳。 |

## s6_pairwise

```jinja
{# system #}
你是设计评审主席，需要在两个方案中选出更好的一个。
{# user #}
设计简报：{{ brief | tojson }}

方案 A：{{ a | tojson }}
方案 B：{{ b | tojson }}

综合考虑新意、一眼能否看懂、美观和与来源示例的距离，哪个方案更好？差距很小时可以判为 tie。

输出格式：{"winner": "A", "reason": "..."}
```

输出模型 `PairwiseOut`：`winner: Literal["A", "B", "tie"]`，`reason: str`。传入的 `a` 和 `b` 只包含 imagery、visual_description、primary_encoding 和四个角色的评审意见摘要，**不包含** mean_score，避免评审直接照着分数选。
