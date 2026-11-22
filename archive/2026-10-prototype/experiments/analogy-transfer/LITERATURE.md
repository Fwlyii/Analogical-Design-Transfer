# 类比设计迁移的相关工作与定位

首轮检索：2026-10-23；最近扩展：2026-10-27。使用公开的任务关键词、论文题名和作者项目页检索，优先核对 arXiv、会议/作者页面及正式代码仓库。检索范围覆盖例子驱动设计、隐喻理解与迁移、图形风格复用、数据到视觉绑定、可执行生成与验证。**当前机制定位见 [PLAN.md](PLAN.md)；下文各日期段保留当时的研究推断，读者误推现作为辅助模块。**

关键结论：**“参考图 → 抽取创意关系 → 换对象生成”已有非常直接的研究。** 下一步需要明确新数据给类比引入了什么额外约束，以及这些约束如何改变设计决策。

## 1 已核对的主要近邻

| 工作 | 年份及来源状态 | 类型 | 已覆盖的内容 | 对本方向的作用 |
|---|---|---|---|---|
| [Beyond Pixels](https://arxiv.org/abs/2602.01335v2) | 2026；v1 为 2 月 1 日，v2 为 8 月 27 日；arXiv 及作者仓库标注 SIGGRAPH Asia 2026 | 系统/方法 | 从参考提取关系结构、选择新载体、生成与诊断回溯 | 最接近的一项；不能把抽象创意迁移本身当成新任务 |
| [Vistylist](https://virtual.ieeevis.org/year/2022/paper_v-full-1197.html) | 2022；IEEE VIS 官方项目介绍 | 系统/工具 | 参考图形的风格与内容分离、字段通道映射及调整 | 风格迁移和数据忠实都已有研究基础 |
| [DataQuilt](https://dataquilt.github.io/) | 2020；CHI，作者项目及论文 | 系统/工具 | 提取图像元素，绑定数据并交互调整 | 区分视觉资产复用与抽象关系迁移 |
| [Retrieve-Then-Adapt](https://www.microsoft.com/en-us/research/publication/retrieve-then-adapt-example-based-automatic-generation-for-proportion-related-infographics/) | 2020；Microsoft Research 标注 IEEE VIS 2020，2026-10-26 复核并更正旧表年份 | 系统/工具 | 检索已有例子、替换用户内容、迭代适配比例与布局 | 例子迁移到另一组数据并非空白 |
| [MetaMap](https://sunzhida.github.io/MetaMap/) | 2021；CHI，作者项目及 DOI | 系统/工具 | 多维探索视觉隐喻案例 | 参考检索与构思支持的直接前序 |
| [MetaGlyph](https://yulingyun.com/publications/metaglyph/) | 2023；TVCG 29(1)，作者页及 arXiv 2209.05739 | 系统/工具 | 按数据语义选择隐喻图像并探索数据到 glyph 的映射 | 与 MetaMuse 一起构成数据驱动基线脉络 |
| [ChartSpark](https://arxiv.org/abs/2304.14630) | 2024 TVCG；预印本始于 2023 | 系统/工具 | 用文本及图表信息约束图形生成，提供编辑与评价 | 语义化生成与数据信息保留已有近邻 |
| [ChartMimic](https://arxiv.org/abs/2406.09961) | 2024 预印本，2025 修订；本文不据此推断会议状态 | 纯基准 | 图表到代码，包含直接与定制模仿任务 | 可借鉴分层自动检查；不能仅靠视觉相似度评类比 |
| [Show Me the Infographic I Imagine](https://arxiv.org/abs/2604.07989) | 2026 预印本，作者[项目页](https://infographicretrieval.github.io/) | 系统/工具 | 设计意图分面检索与例子驱动的适配 | “检索 + 自动适配”也需进一步收窄 |
| [InfoAgent](https://arxiv.org/abs/2609.39380) | 2026-09 预印本 | 方法 | 类型化依赖、证据关联、分层执行及局部修复 | 追溯与验证不能单独作为新贡献 |
| [Infomages](https://www3.cs.stonybrook.edu/~mueller/research/pages/Infomages/) | 2020；Computer Graphics Forum / EuroVis，作者项目页 | 系统/工具 | 将图表嵌入主题图像 | 区分关系重设计与主题图片中的图表嵌入 |
| [Unpacking Visual Metaphors in Infographics](https://doi.org/10.1145/3772318.3790840) | 2026；CHI DOI 页面，摘要级筛选 | 设计空间研究 | 目标、来源与重构策略的分类 | 新设计空间必须和它及 MetaMuse 明确对应 |
| [ReDash](https://www.tableau.com/research/publications/redash) | 2026；EuroVis，Tableau Research 页面 | 系统/工具 | 来自多来源的仪表板风格与布局部分复用 | 多参考复用自身并不足以区分方向 |

表中是定位与机制层面的摘要，不混用各论文不同任务、数据和模型下的结果数字。完整来源集合位于 `source/catalog.json`，下载状态与内容摘要在 `build/retrieved_sources.json`。

## 2 最接近工作的证据与推断

Beyond Pixels 的 [正式仓库](https://github.com/ICTMCG/Beyond-Pixels) 描述了 Schema Grammar，以及感知、迁移、生成、诊断四类角色。其任务将关系不变量与具体视觉对象分开，在新对象上重新实例化。作者报告的应用包括广告与媒体创意。

本轮还获取了其 v2 HTML 正文，并定位任务、关系表示、迁移与评价部分。它是需要实际比较的近邻。**新数据的数值、类型、关系拓扑与意图冲突是否形成独立且有价值的任务差异，仍然是本项目的研究假设。** 不能只因为作者应用示例偏广告，就断言其方法不能做数据可视化。

Vistylist 已把视觉表现与数据忠实放在一起讨论；Retrieve-Then-Adapt 已处理参考内容与新数据的适配；InfoAgent 又把验证与局部修复明确化。因此，“加一个检查 Agent”“输出可追溯 JSON”都不足以单独完成定位。

## 3 可以继续推进的机会

| 研究机会 | 来源支持的观察 | 本项目提出的推断 | 最小区分性实验 |
|---|---|---|---|
| 数据约束下的关系迁移 | 参考创意迁移、风格复用、数据适配已有各自研究 | 数据与来源关系冲突可能需要单独建模 | 固定参考，改变正负、分母、字段类型和连接 |
| 选择性保留与最小重构 | 关系不变是近邻的一种重要组织方式 | 用户意图可能允许部分关系变化，避免全保留或全抛弃 | 固定不变量、自由改写、最小必要重构三者比较 |
| 可解释的拒绝与改选 | 检索与生成系统会遇到不兼容任务 | 拒绝、改选参考和重构的决策本身可以测量 | 正确拒绝率、误拒率、覆盖率及设计师接受度 |
| 设计意图的可执行继承 | 图形复用与数据验证分别有成熟近邻 | “继承了哪条关系、如何绑定到新数据”可成为共同评价单位 | 独立关系标注 + 数据检查 + 读者理解任务 |

这些机会不是新颖性结论。优先做能推翻自身假设的小实验，再决定写成方法、系统还是诊断任务集。

## 4 参考图的首轮检索

选择依据是可解释的关系、可读的编码、意象在表达中的作用和可核对出处；尚未形成独立专家的审美评分。

| 作品 | 原作者与出处 | 本轮抽取的关系 | 使用注意 |
|---|---|---|---|
| Poppy Field | Valentina D'Efilippo、Nicolas Pigelet；[作者案例](https://apostrophe.one/case-studies/poppy-field) | 起止时间、持续时间与规模 | 纪念象征属于原场景，不能机械迁移到能源主题 |
| Film Flowers | Shirley Wu；[项目](https://sxywu.com/filmflowers/) | 每个实体的多个属性由不同花形特征编码 | 已查看下载截图中的图例；当前实验只迁移一般关系 |
| The Rhythm of Food | Moritz Stefaner 等；[项目](https://rhythm-of-food.net/) | 年度周期中的时序与强度 | 周期含义与普通顺序要区分 |
| OneZoom | OneZoom 团队；[说明](https://www.onezoom.org/introduction) | 父子与演化连接 | 不能把平级记录人为连成树 |
| Wind Map | Fernanda Viégas、Martin Wattenberg；[作者介绍](https://www.bewitched.com/windmap.html) | 方向与运动强度 | 连续场到离散网络是较弱的人工抽象，需单列验证 |
| Dear Data | Giorgia Lupi、Stefanie Posavec；[作者项目](https://www.dear-data.com/theproject) | 自定义标记与解码图例 | 当前参考是项目集合，不代表已复原某一张明信片编码 |

用户的“树 → 油桶”另建一张明确标记的合成来源卡；它不计为网络检索到的作者作品。

图像与作者出处在图集中分开标明。图库筛选将继续区分“真正的数据图”“宣传封面”“不相关网页缩略图”，不把页面抓到任意图片当成合格设计样本。

## 5 检索覆盖与后续动作

公开查询覆盖 visual metaphor transfer、example-based pictorial visualization、visual style transfer、retrieve-then-adapt、data-to-glyph mapping、reference infographic authoring、evidence-grounded infographics 和各近邻题名。未采用 MDPI 来源。跨页面重复记录按题名与 arXiv/DOI 合并。

优先深读 Beyond Pixels、Vistylist、Retrieve-Then-Adapt 和新的意图检索工作，核对其输入、输出、数据约束、修复与评价细节。正文下载失败的来源仍保留访问状态；不能把访问失败解释成不存在相关能力。

随后按 [EXPERIMENT.md](EXPERIMENT.md) 做同任务输入并显式记录额外提取成本的模型对照。当前离线诊断可以检验数据结构和渲染流程，不能替代这些比较。


## 2026-10-24 扩展：逐阶段补充方法依据

本次新增整理 13 条阶段性相关文献，重点是任务抽象、参考使用、图形结构、显式绑定、设计约束与实际图修复。以下为主来源中已核实的方向和可借鉴机制，不意味着所有论文均完成全文复现。近邻系统与理论支撑分开使用；预印本不写成已正式发表。检索与具体落地见 [详细流程](INTENT_PIPELINE.md)。

| 文献与主来源 | 状态 | 对当前流程的作用 | 借鉴边界 |
|---|---|---|---|
| [A Multi-Level Typology of Abstract Visualization Tasks](https://www.cs.ubc.ca/labs/imager/tr/2013/MultiLevelTaskTypology/) (2013) | TVCG / InfoVis | 在选择意象前明确阅读目标、操作与数据输入输出 | 任务类型学，不是类比生成的效果证据 |
| [Understanding how Designers Find and Use Data Visualization Examples](https://www.zcliu.org/papers/Examples_Interview_VIS22.pdf) (2023) | TVCG; author paper published online 2022 | 按例子的用途、可解释性与可迁移机制组织素材，警惕设计固着 | 访谈发现，不代表本轮素材的审美质量已经验证 |
| [Formalizing Visualization Design Knowledge as Constraints: Actionable and Extensible Models in Draco](https://dig.cmu.edu/publications/2018-draco.html) (2018) | InfoVis / TVCG | 将必须满足的数据与意象要求和可调整的设计偏好区分开 | 仅使用显式检查，没有复现约束求解器或学习权重 |
| [StructGraphics: Flexible Visualization Design through Data-Agnostic and Reusable Graphical Structures](https://virtual.ieeevis.org/year/2020/paper_f-info-1011.html) (2020) | IEEE VIS / TVCG | 把可复用的图形组织从某一份具体数据中分离 | 新图重新绘制；不能把可复用图形结构本身称为新贡献 |
| [Data Illustrator: Augmenting Vector Design Tools with Lazy Data Binding for Expressive Visualization Authoring](https://data-illustrator.cs.umd.edu/papers/DataIllustratorCHI18.pdf) (2018) | CHI | 字段、图形部件和通道之间建立具体绑定，保留非绑定属性的设计自由 | 有限 SVG 语法，没有复刻完整交互设计工具 |
| [Charticulator: Interactive Construction of Bespoke Chart Layouts](https://www.microsoft.com/en-us/research/wp-content/uploads/2018/08/Charticulator-InfoVis2018.pdf) (2018) | InfoVis / TVCG | 让布局、字形与连接成为可执行声明 | 固定支持六类布局，没有复现通用布局求解器 |
| [GraphScape: A Model for Automated Reasoning about Visualization Similarity and Sequencing](https://idl.cs.washington.edu/files/2017-GraphScape-CHI.pdf) (2017) | CHI | 把保留、释放和修改写成可以检查的改变 | 只是显式变更记录，没有导入或验证其相似性编辑成本 |
| [Epigraphics: Message-Driven Infographics Authoring](https://arxiv.org/abs/2404.10152) (2024) | CHI | 先明确要传达的信息，再协调数据、图形与注释 | 信息目标必须有数据依据；并非复现该创作系统 |
| [Mystique: Deconstructing SVG Charts for Layout Reuse](https://arxiv.org/abs/2307.13567) (2023) | IEEE VIS / TVCG | 用分组、空间关系、编码、约束来拆解来源，定义可复用的结构 | 布局复用是已有能力；本轮没有执行其 SVG 反编译算法 |
| [DataWink: Reusing and Adapting SVG-based Visualization Examples with Large Multimodal Models](https://arxiv.org/abs/2507.17734) (2025) | VIS 2025 per primary arXiv record | 识别多模态分析、SVG 中间表示和新数据适配的最近重叠 | 不能将 LMM+IR+SVG 适配当成本方案独有的创新 |
| [Structured Visualization Design Knowledge for Grounding Generative Reasoning and Situated Feedback](https://arxiv.org/abs/2512.20306) (2026) | arXiv v3; first version 2025 | 规则附上适用情境、来源和例外，而非绝对设计口号 | 情境化规则与生成反馈本身已有直接工作 |
| [De-rendering, Reasoning, and Repairing Charts with Vision-Language Models](https://arxiv.org/abs/2602.20291) (2026) | arXiv preprint | 检查实际渲染后的图，再定位问题与修复 | 使用同模型复核，不宣称模型修复已获独立验证 |
| [From Reality to Recognition: Evaluating Visualization Analogies for Novice Chart Comprehension](https://arxiv.org/abs/2506.03385) (2025) | EuroVis education DOI in primary arXiv record | 把类比是否帮助理解作为后续人评目标 | 类比教学研究的发现不能直接证明新图生成效果 |

最近的直接近邻仍须结合前表的 Beyond Pixels、Vistylist 和 Retrieve-Then-Adapt 比较。拟发展的角度是“目标变化时的意图保持与受控重构”：来源规则先于目标冻结，新意象要求显式化，设计规格要真正执行。这个组合是否形成足够的新研究增量仍待近邻全文对照与实验，不能靠换术语解决。

检索入口为作者主页、官方实验室/会议页、作者 PDF 与 arXiv 原记录；关键词覆盖 visualization task abstraction、example reuse、data-agnostic graphical structures、lazy data binding、bespoke chart layouts、visualization constraints、SVG adaptation、message-driven infographics、situated design knowledge、chart repair 与 visualization analogy comprehension。检索截止 2026-10-24，属于有目的的相关工作扩展，不是穷尽性系统综述。

新增作品使用作者原项目页，并记录下载失败和图片实际内容；详见 `source/intent/references.json` 与 `source/intent/bundle.json`。Warming Stripes 的旧 OG 图地址已经失效，实际采用官网应用当前的 1850–2025 图片。Oddityviz 背景照片未被当作可视化，已改选作者的映射设计草图。


## 2026-10-26 路线同一性核查

结论：本次对最接近工作的有目的核查，没有确认某一篇与当前全部具体限定逐项一致；但核心路线存在直接、高度相似的既有工作，不能由“未找到九步完全相同”推出研究新颖。核查范围为下列主来源的相关方法节及补充公开关键词搜索，非穷尽性文献证明。

| 既有工作与核查位置 | 已直接覆盖 | 对当前定位的影响 |
|---|---|---|
| [Beyond Pixels v2](https://arxiv.org/html/2602.01335v2)，第3.3、4.1–4.4节 | 只从参考提取结构；保留抽象关系而选择新载体；生成图像；提示、部件、抽象层的分层诊断与回溯 | “参考→关系→新意象→生成→复核修复”的主干已覆盖；先解析来源本身不是新差异 |
| [DataWink](https://arxiv.org/html/2507.17734v1)，第2.2–2.4节 | SVG层次表示、数据与编码提取、可执行模板、新数据绑定、动态改造；明确优先最小修改 | IR、数据绑定和最小修改本身已有直接近邻 |
| [Mystique作者正文](https://hdi.cs.umd.edu/papers/Mystique_VIS23.pdf)，第6.4、7节 | 图形约束、数据模式推断和兼容性、分步映射到新数据 | 不能简单声称已有方法不考虑新数据约束 |
| [Show Me the Infographic I Imagine](https://arxiv.org/html/2604.07989v1)，第4节 | 意图检索、选择/组合参考、结构摘要、按需读取SVG子树、数据适配、迭代SVG成图 | 检索到适配的完整产品工作流也已有近邻 |
| [Retrieve-Then-Adapt官方页](https://www.microsoft.com/en-us/research/publication/retrieve-then-adapt-example-based-automatic-generation-for-proportion-related-infographics/) | 比例信息图的检索、内容替换和迭代适配 | 例子迁移到新数据已是成熟问题；官方年份为2020，已更正旧表2017 |
| [MetaMuse仓库](https://github.com/diamonddai/ideation-v2)，README | 数据主题/tenor理解、Guided和Blind意象探索、收敛映射与预览 | 当前仓库可作数据驱动构思工具参考；公开仓库陈述不直接等同于已核对的正式论文证据 |

可继续检验的差异是：**当目标表格的符号、关系或任务与来源关系发生真实冲突时，如何在明确的约束下选择保留、释放或改选，并衡量这种选择的代价与读者收益。** 例如非负累计量变成正负净变化时，保持原有“容器填充”会失效，系统需说明改成零基线计量后，保留了哪些机制、放弃了哪些机制。

该差异目前是本项目的推断与发展方向。Beyond Pixels 的任务定义要求抽象关系G保持一致，但诊断也允许重新抽取抽象关系，因此不能简化为它完全不会调整关系。Mystique和DataWink已覆盖部分数据适配约束，必须在具体冲突案例及决策规则上直接比较。仅加一个检查器、增加阶段数量、换用JSON或将隐喻改称类比均不足以说明新贡献。

## 2026-10-27 扩展：从关系保持转向选择性迁移与读者推断

本次结合已完成实验、当前绘制器和10月26日规划，检索隐喻生成、结构类比、信息图设计空间、读者理解和错误推断。新增发现中，PRISM 直接覆盖“关系图评分驱动迭代”；Unpacking 则覆盖从大型隐喻案例库归纳设计空间并指导生成。两者都进一步缩小了仅靠增加流程阶段的创新空间。

### 影响机制选择的证据

| 主来源 | 年份、状态与类型 | 本次核对范围与来源支持的结论 | 对本项目的影响 |
|---|---|---|---|
| [PRISM: A Category-Theoretic Framework for Measuring and Refining Multimodal Analogies](https://arxiv.org/html/2610.01383v2) | 2026-10-04 v2；arXiv预印本；方法 | 全文第4节及第6节局限：从图像抽取两个领域的关系图，计算关系对应分数并反馈修正；作者指出元素堆积和文字捷径 | 关系图、结构评分、局部关系反馈都已有直接先例；可研究如何在读者理解约束下删减误导线索，不能把“多保留几条边”当质量 |
| [Unpacking Visual Metaphors in Infographics: A Design Space](https://doi.org/10.1145/3772318.3790840) | CHI2026；设计空间与生成方法 | ACM索引可访问的正文第4–7节、作者主页：2,029幅隐喻信息图；target/source/reconstruction strategy；以设计空间指导生成 | 素材分类和结构化提示并非新点；将其用作语料与强提示对照。作者说明其分类不能直接判断隐喻质量 |
| [Belidor](https://vis.csail.mit.edu/pubs/belidor/) | CHI2026；规格语言/系统 | MIT项目页、作者PDF的任务与表示说明：关联概念、呈现与交互行为以操作化UI结构类比 | 把类比写成可执行或结构化语言本身已有相邻工作；其任务是UI，本项目拟检验数据语义与读者推断 |
| [The Language of Infographics](https://arxiv.org/abs/2407.13416) | IEEE VIS2024；TVCG卷期2025；分类与实证分析 | arXiv记录、作者正文的分类/流程：区分多种概念隐喻并分析科学信息图 | 参考分解要覆盖空间组织、对象作用和信息表达，不能只描述形状；分类不是生成效果证明 |
| [MetaGlyph](https://arxiv.org/abs/2209.05739) | 预印本2022；TVCG29(1),2023；系统 | 原始摘要、作者PDF系统设计：语义检索、数据到部件映射、MCTS探索与重叠约束 | 搜索新意象和部件组合已有方法；增加树搜索或多候选不能单独构成创新 |
| [The impact of metaphors on information visualization](https://link.springer.com/article/10.1007/s12650-016-0371-9) | 在线2016，卷期2017；Journal of Visualization；实证研究 | 出版社摘要与元数据，全文订阅受限：隐喻可帮助理解，也可能引入干扰属性影响推断 | “隐喻可能误导”是既有问题；本项目的机会是把具体误推变成有定位证据的自动重构信号，不宣称发现该现象 |
| [The Shaping of Information by Visual Metaphors](https://kosara.net/papers/2008/Ziemkiewicz-InfoVis-2008.pdf) | InfoVis/TVCG2008；实证研究 | 作者PDF，实验与摘要：问题措辞的隐喻与树图表达方式相互作用 | 盲读题目本身也能提示答案；题干需中性、平衡并在条件间相同 |
| [From Reality to Recognition](https://arxiv.org/html/2506.03385v1) | EuroVis Education2025；实证研究 | 正文设计/研究结构及官方会议记录：类比图教学、任务表现及迁移到普通图表 | 需要测读者完成任务，不能只测模型喜欢。教学情境的收益不能直接推广到自动生成图 |
| [DataSway](https://arxiv.org/html/2507.22051v2) | 所读版本为2025预印本；[作者主页](https://shellywhen.github.io/)确认DIS2026；系统 | 第5–6节，尤其6.1：动画片段生成、协调，以及动画与既有数据编码的兼容性检查 | 动画及其数据一致性检查也有直接先例；不把“动起来”作为当前主创新 |
| [Beyond Pixels](https://arxiv.org/html/2602.01335v2) | 2026 v2；方法/系统 | 重读第4.1–4.4节：来源解析、意象迁移、三层回溯，还检查意义歧义 | 不能声称近邻没有语义反馈。要比较的是可由目标数据判定的错误/无依据推断，以及局部干预是否真的修复它 |
| [Show Me the Infographic I Imagine](https://arxiv.org/html/2604.07989v1) | 2026-04预印本；检索/创作系统 | 第3–4节：多维意图检索和SVG适配；沿用此前核对 | 参考检索、组合和适配是已有产品能力；可测按结构检索与按外形检索的不同作用 |
| [Surfacing Visualization Mirages](https://arxiv.org/abs/2001.02316) | CHI2020；方法/诊断 | 本次核对原始记录，方法依据沿用已读作者正文 | 变换检查是基础工具；新方案的假设在于用它与误推诊断一起决定类比适用边界 |

PRISM第4.1节的独立类比识别结果中，结构分数的正确率并未超过该文直接提示基线。因此，本项目不能把结构评分当成天然优于强模型的评判器；更不能用本方法优化的分数作为唯一最终指标。

### 证据与本项目推断分开

**来源支持的事实：** 已有工作覆盖关系抽取与回溯、关系分数指导生成、设计空间提示、数据绑定与动画检查；已有实证研究讨论语义帮助和推断干扰，近期方法报告了拥挤与文字捷径。

**本项目据此提出的机会：** 新数据不仅决定应该表达哪些关系，还决定哪些熟悉意象暗示没有依据。让系统显式预测这些暗示，以不知道真值的读者反馈发现问题，通过受控的视觉修改选择保留、替换或抑制相关部件。这是“选择性类比设计”的机制假设，尚未证明效果或穷尽性新颖。

| 工作簇 | 已覆盖/拥挤部分 | 拟检验的具体差异 | 最小区分证据 |
|---|---|---|---|
| 结构类比生成：Beyond Pixels、PRISM、Belidor | 抽象关系、结构表示、诊断回溯 | 数据事实、意象常识与读者推断之间的不一致，驱动关系的选择性删改 | 固定数据与模型，误推诊断替换成通用批评后，隐藏读者题是否变差 |
| 案例检索与生成：Unpacking、MetaGlyph、Show Me… | 策展、分类、检索、映射探索 | 结构相近但外形不同的参考是否比外形相近参考更有帮助；多解是否真正改变机制 | 匹配预算与参考可用性，比较可用方案的机制多样性和参考增益 |
| 隐喻理解研究：Li等、Ziemkiewicz/Kosara、Huang等 | 语义兼容、推断影响、教学理解 | 把读者误推定位到可修改的视觉线索，用于自动设计 | 单一线索干预能否减少特定误读，同时保留正确读数和设计吸引力 |
| 鲁棒性与动态表现：Mirages、DataSway | 数据/规格变换检查、动画编码兼容 | 同一画法在语义改变前后何时需要重构 | 数值相同但单位/关系不同的配对任务中，决策与实际输出同步改变 |

### 素材与评测入口

- Unpacking的[作者主页](https://libricardo.github.io/)提供[设计空间数据集入口](https://drive.google.com/drive/folders/17SZimaMw0d1WVS7OKRNRMADKo147AIWv?usp=sharing)。已核对链接存在；本次未批量下载或逐张验收，不能把论文的2,029张计作本项目素材。
- [DataSway材料页](https://datasway.notion.site/)提供动态和静态案例及编码表，可发现整体场景、组合部件等不同于单glyph重复的表达。这里只确认入口和可见介绍。
- [ChartGalaxy官方项目](https://chartgalaxy.github.io/)关联图像—数据配对、InfoDet元素标注和InfoChartQA问题集。适合作为候选素材与评测工具来源，需分别核对数据版本、来源重叠与题型；普通信息图不自动满足隐喻素材资格。
- 继续使用现有来源的原作者页面。原作说明可用时留存；没有说明的作品照样进入观察与假设分支。仅图像作品的原始编码真值未知，不参与“恢复作者真实意图”准确率。

建议第一阶段策展24幅参考，按六种机制家族各4幅覆盖，再依据可访问性和设计质量调整。这是采集计划，不是完成数量。纳入非英语来源，并在材料中分别标记作者解释、图例与图像观察；外观近似、同作者系列和重复数据跨集合隔离。

### 检索范围与尚未确定事项

公开关键词包括 visual metaphor transfer、structural analogy、infographic design space、metaphor inference、chart comprehension、counterfactual visualization 和各论文题名。按题名与DOI/arXiv编号去重；未采用MDPI条目、聚合站AI摘要或无主来源的二手结论。

关键方法深读以Beyond Pixels、PRISM为主；Unpacking的直接ACM请求返回403，但检索服务提供了ACM正文相关段落，正式身份另经两位作者主页确认；Li等论文只能支持摘要级结论。未完成各系统复现，也未覆盖全部认知科学与程序合成文献。本次结论是有依据的机制改进建议，不能解释为“世界上没有同类方法”。

## 2026-10-27 用户澄清后的补充：创意机制、抽象与设计多样性

用户确定第一版为“参考图＋新数据，自动提出新意象与设计”。当前主线已从误推诊断回到创意机制的提取与推广，具体见PLAN.md。新增公开关键词包括 design by analogy abstraction、infographic program synthesis、visual metaphor quality diversity，并补查下列公开题名。这里采用定向补充检索，不把未检索到相同系统当成不存在近邻的证明。

| 来源 | 身份与阅读范围 | 有依据的内容 | 本项目可借鉴之处与边界 |
|---|---|---|---|
| [Scaling up analogical innovation with crowds and AI](https://pmc.ncbi.nlm.nih.gov/articles/PMC6369801/) | PNAS 2019；研究框架与方法讨论；已读目的／机制表征相关段落 | 将用途与实现机制区分以支持类比发现，讨论固着和规模化困难 | 支持把设计作用与具体物体分开；迁移到信息图机制搜索是本项目推断 |
| [The Effects of Generative AI on Design Fixation and Divergent Thinking](https://arxiv.org/abs/2403.11164) | CHI 2024；实证研究；摘要与正式身份已核对 | 60人视觉构思实验中，该AI辅助条件出现更强固着及较少、较不多样的创意 | 多生成不必然更有创意；结果只针对其研究条件，不能当作本模型的实测结论 |
| [Illuminating search spaces by mapping elites](https://arxiv.org/abs/1504.04909) | 2015预印本；方法；摘要已核对 | MAP-Elites在不同描述维度区域保留高质量解，兼顾质量与多样性 | 可以启发候选档案；初版分层束搜索不等于正式MAP-Elites，移植算法本身不算新点 |
| [InfoAgent: Traceable Generation and Repair of Evidence-Grounded Infographics](https://arxiv.org/html/2609.39380v1) | 2026-09-30预印本；方法与评测；本轮核对摘要及章节范围，未深入复现 | 使用带类型的依赖图表示事实与校验义务，分层执行并按依赖局部修复 | 可执行规格、生成与绘制结合、局部修复均有新近先例；正式比较前仍需方法深读 |
| [Knowledge augmented generalizer specializer](https://doi.org/10.1016/j.aei.2025.103141) | Advanced Engineering Informatics 2025，65A，103141；方法／系统；出版社索引摘要与章节摘要，全文请求403 | KAGS结合Function-Behavior-Structure表征与Graph-of-Thought，支持早期工程设计的分解、原型生成、评价和合并 | 泛化／具体化、层次化设计探索不是新概念；其海底设施布局任务不同于参考信息图再创作，不据摘要声称其没有某项能力 |

再次核对Beyond Pixels与PRISM：前者已经包含抽象层回退，后者已经包含关系图反馈。当前假设不能仅写成“自适应抽象＋关系评分＋循环”。需要更具体地验证：跨意象试设计提供的反馈是否帮助选择可迁移的机制粒度；在数据变化下保留的机制是否真的支持新设计；相同预算下候选是否具有新的视觉组织而非仅换名词或配色。

参考贡献、表达复用与新设计质量分别评价。来源解释的置信度不等于作者意图真值；对没有说明的参考，允许有证据的多种解释，并明确新提出的设计解读。技术系统不输出侵权判定；[WIPO版权说明](https://www.wipo.int/en/web/copyright/faq-copyright)支持区分思想与表达这一基本边界，不能由此推出任一具体生成图必然合规。

新增文献的全文覆盖有限，尤其InfoAgent与KAGS尚不足以支持逐功能排除性比较。已检索的文献支持机制选择与边界说明，尚不支持“该路线没有先例”或“新增模块必然提高质量”的结论。本轮没有下载新的参考图集、实现新算法或运行模型实验。

## 2026-10-27 定向核查：同一论文是否支持指定参考和自动检索

用户已决定将两种模式纳入同一系统。此次核查区分三个层次：L1，用户自带图片与系统检索图片；L2，用户指定可视化设计与系统自动检索设计，再适配新数据；L3，在两种入口之后统一提取创意机制、改变意象与表达，并验证迁移。主题图片、旧设计作品、库内选择、外部上传、未来设想和已实现功能分别记录。

结论：L1有明确的同篇先例；L2已有检索后人工／AI选择并适配数据的近邻；L3的完整组合在此次核对中尚未确认。不能据此宣称没有先例，更不能将增加上传入口或素材库本身作为主要创新。

### 逐项证据

| 工作与身份 | 已核对位置 | 与指定参考／自动检索有关的实际内容 | 对完整类比目标的边界 |
|---|---|---|---|
| [Infomages: Embedding Data into Thematic Images](https://darius-coelho.github.io/assets/publications/EuroVis___Infomages.pdf)，EuroVis / Computer Graphics Forum 2020，39(3)，593–606；系统 | 作者PDF第6页，§4.2–4.3；[作者项目页](https://www3.cs.stonybrook.edu/~mueller/research/pages/Infomages/) | 根据数据标题和属性描述检索主题图像；用户可选检索结果，也可加载自己的图片，再用填充／叠加嵌入图表 | 明确的同篇双图片入口。仍需用户选择与编辑，参考是主题图片，不是从完整信息图抽取机制并换意象 |
| [Show Me the Infographic I Imagine](https://arxiv.org/html/2604.07989v1)，2026-04-09预印本；系统 | §4.1–4.3、§5.3；[补充材料](https://infographicretrieval.github.io/assets/pdfs/supplementary.pdf)§4；[作者页](https://vicayang.cc/)仍列arXiv | 检索信息图后可人工选择；AI模式对前10项重排并选1–3个参考。固定参考后适配新表格、组合元素和风格，并通过对话继续修改SVG | 是人工指定库内案例与自动选案例共享后续适配的强近邻。所读正文和补充未明确证实任意外部参考上传；主要操作包含直接修改SVG及恢复原图资源，不能视作脱离具体表达的机制再创作 |
| [InfoAgent](https://arxiv.org/html/2609.39380v1)，2026-09-30预印本；方法与评测 | 本轮补读§3.1、§3.2、附录D.1，超出前一轮的摘要级覆盖 | 从4,481幅信息图构建设计先验库；屏蔽主题信息后对布局／风格描述聚类，归纳成卡片；在线检索卡片指导生成，并检查、修复 | “收集很多作品→提炼信息→检索后生成”已有明确近邻。未在所读方法中确认用户单张旧设计的机制迁移入口；卡片以信息结构、布局与审美约束为主 |
| [Unpacking Visual Metaphors in Infographics: A Design Space](https://doi.org/10.1145/3772318.3790840)，CHI 2026；设计空间与生成方法评估 | 出版社索引提供§6.1及讨论／未来工作正文；直接DOI打开403；正式身份此前经作者页核对 | 当前方法从设计意图提取目标概念，检索案例归纳出的常见源属性与重构策略组合以指导构思。未来工作明确讨论从其数据集检索案例、分析设计并迁移到新场景 | 设计知识辅助生成已实现；逐例检索与再迁移的完整系统不能从未来工作段落计为已实现。对适配性、隐喻核心保留与组合自由度的提问与本项目高度相关 |
| [Beyond Pixels v2](https://arxiv.org/html/2602.01335v2)，2026；方法／系统 | §3.3、§4.1–4.4 | 输入参考图和目标主体，抽取抽象关系、寻找新载体、生成并分层诊断回退 | 单图创意迁移直接近邻；所读方法未描述设计案例库的在线检索入口，也不能仅凭全文没有retrieval字样证明不存在相关扩展 |
| [Retrieve-Then-Adapt](https://arxiv.org/html/2008.01177v1)，VIS 2020 / TVCG 27(2), 2021；方法 | §4–8、引言；[MSR期刊记录](https://www.microsoft.com/en-us/research/publication/retrieve-then-adapt-example-based-automatic-generation-for-proportion-related-infographics-2/?lang=ko-kr) | 建库、依据输入信息检索、用新信息替换内容，再迭代调整布局 | 自动检索后适配早有先例，主要限定比例类信息图；不将方法上可绕过检索当成论文已演示的外部上传模式 |
| [DataWink](https://arxiv.org/html/2507.17734v1)，VIS 2025；系统 | §2.4、§3，图2说明 | 用户上传SVG参考，可浏览收藏设计，转换成可调整模板并更换数据 | 上传与收藏浏览不等于依据新数据自动检索最适合案例；重点保留原有视觉设计 |
| [Vistylist](https://idvxlab.com/papers/2022TVCG_Picto_Shi.pdf)，VIS 2022 / TVCG 2023；系统 | §4及引言；[VIS官方说明](https://virtual.ieeevis.org/year/2022/paper_v-full-1197.html) | 上传来源图提取颜色、字体、图标；绑定新数据，并推荐替代图形设计 | 图标检索、替代设计推荐和完整来源作品检索是不同能力，不能因含Suggestion模块就计为所需双入口 |
| [PaperBanana](https://arxiv.org/html/2601.23265v1)，2026预印本；方法与基准 | §3；[官方代码](https://raw.githubusercontent.com/google-research/papervizagent/main/agents/retriever_agent.py) process与_load_manual_references | 论文包含参考库检索、规划、绘制和反馈。当前官方实现另有auto/manual选项，manual读取预设few-shot文件，plot分支未准备manual参考 | 不能将代码中的manual或上传图片做编辑功能解释成论文已验证任意参考图迁移。学术插图生成的机制仍可作邻域对照 |

### 对本项目定位的影响

已覆盖：双图片入口、检索后案例适配、人工／自动选择参考、从作品归纳可检索设计卡、单参考隐喻逻辑迁移，以及迭代修复。

待发展的差异应明确到决策机制，例如：检索得到的机制先在目标数据与不同意象上做低成本试设计，再用可迁移性证据重新排序；指定参考模式也使用同一套证据选择抽象粒度。这是候选研究方向，尚未完成它与所有相关方法的全面差异核验。不能把“表面相似检索”概括为全部已有方法：Show Me已经考虑布局、插图、内容等多维意图，PaperBanana也优先考虑结构。

最低区分证据是固定参考库、模型、渲染能力和总预算，比较语义／意图检索后直接适配，与试设计反馈驱动的机制选择；同时比较指定参考模式中的固定抽象与可调整抽象。评价创意继承、具体表达复用、数据质量与设计多样性，避免只用方法自己的排序分数证明有效。

### 检索范围与状态

截至2026-10-27，检索使用infographic authoring / reference image / retrieval / user-provided / visual metaphor transfer等公开关键词，并追踪上述论文的作者页面、正文、补充和必要代码。部分搜索命中同名推荐系统论文、图片素材站和聚合站，均未作为本结论证据；意外返回的MDPI来源排除。未复现任何外部方法，未启动实验，未以源码选项代替论文中的功能与评价证据。此次定位为定向近邻核查，不是全领域不存在性证明。
