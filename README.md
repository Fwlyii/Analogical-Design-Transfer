# Analogical Design Transfer：类比设计迁移与数据驱动隐喻海报

这个项目研究如何把优秀信息设计中的视觉表达方式迁移到新数据：例如用玻璃罐水位表达食物用水量，用纸雕台阶表达风电增长，让画面中的物件本身承担数据编码。

仓库保存了从早期抽象结构迁移、直接生图与自动筛选，到“生成素材 + 代码渲染”的完整探索过程，包括源码、数据、提示词、实验协议、生成图片、失败记录、评审结果和汇报材料。部分流程自动执行，v31 至 v37 包含 Codex 直接编写、审看和修改程序的设计开发。

**最新实验 [v37 · 如何在换形时保持读数](runs/scene-design-v37/README.md)**。12 个场景、四类编码、同题四条件对照，附三维投影回读、换数测试、可复现的离线编辑器与盲评页。

![v37 十二张分层成图](runs/scene-design-v37/overview.jpg)

**[v36 · 可替换的数据场景](runs/scene-design-v36/README.md)**。三组同题对照和一组气球迁移，支持分层换数、替换主体、导出参数和重建三维部件。

![v36 四组分层成图](runs/scene-design-v36/preview.jpg)

**[v35 · 换数据后的遮挡、连接与支撑](runs/scene-design-v35/README.md)**。日食、桥梁、港口三组新样本，含几何检查和成图回读。

![v35 三组代码成图](runs/scene-design-v35/gallery.jpg)

**[v34 · 六个新场景，六种数据读法](runs/scene-design-v34/README.md)**。从 12 张参考卡出发，新生成 6 张设计稿，用代码重建三维场景，逐题换数与回读。

![v34 六张代码成图](runs/scene-design-v34/six.jpg)

**[v33 · 从思路卡到三维代码](runs/scene-design-v33/README.md)**。核查 v32 的创意来源，回放 v11 的 12 个候选与生图稿，用代码重建电缆场景，并实测曝光反馈和换数结果。

![v33 历史稿与三维执行](runs/scene-design-v33/comparison.jpg)

**[v32 · 生图设计稿到可编辑的三维场景](runs/scene-design-v32/README.md)**。食物用水、用电普及率、风电三题，含五组对照、Blender 工程、数据与换数测试。

![v32 修订稿](runs/scene-design-v32/selected.jpg)

[截至 v31 的代码路线生图方法与对应效果](代码路线成图总览.md) 包含 **16 种方法或实验条件、12 个版本、94 张不同输出**，每种方法下面直接展示对应图片，向下滚动即可查看。

[快速入口](#start) · [方法概览](#methods) · [仓库目录](#directories) · [数据与参考库](#inputs) · [源码与脚本](#implementation) · [全部实验目录](#runs) · [运行方法](#usage) · [配置说明](#configuration) · [结果与边界](#results) · [资料与版权](#provenance)

<a id="start"></a>

## 快速入口与阅读顺序

| 你想了解什么 | 推荐打开 | 内容说明 |
| --- | --- | --- |
| 先看代码路线用了什么方法、生成得怎么样 | [代码路线成图总览](代码路线成图总览.md) | 方法讲解与对应图片连续展示，包含原数据、历史迭代和换数据结果 |
| 在浏览器中直接看全部代码图 | [内嵌图片 HTML](docs/代码路线成图总览.html) | 下载后打开；图片已内嵌，可点击放大 |
| 看三维场景与二维对照 | [v32 结果](runs/scene-design-v32/README.md) | 三题五组、换数测试和 Blender 源文件 |
| 看两张二维代码成品与开发结论 | [v31 结论](runs/scene-design-v31/conclusions.md) | 用水 r03、风电 r05；含修改过程、换数据和局限 |
| 看更广的场景代码对照 | [v29 结果](runs/scene-data-v29/results.md) | 直接生图、自由代码、部件约束代码的逐题结果和缺失情况 |
| 理解早期“构思 → 生图 → 筛选”流程 | [实验流程详解](docs/46-实验流程详解.md) | 配图讲解，主要对应直接生图与自动筛选阶段 |
| 浏览交互式讲解网页 | [pre/index.html](pre/index.html) | 配图和互动小测，反映早期汇报时的方法与结果 |
| 查看阶段汇报 | [PPT](docs/ppt/类比设计迁移-阶段汇报.pptx) · [PDF](docs/ppt/类比设计迁移-阶段汇报.pdf) · [讲稿说明](docs/ppt/README.md) | 22 页，内容截至 2026-11-23 |
| 按时间查研究方案与协议 | [文档索引](docs/README.md) | 阅读动机、方法变化、实验条件和结论 |
| 查某次运行的原图、程序和模型记录 | [实验目录索引](#runs) | 下文逐项列出 `runs/` 下的 62 个目录 |
| 开始阅读实现 | [源码与脚本说明](#implementation) | 区分核心模块、实验入口、渲染程序与检查脚本 |

第一次阅读可以依次看：**[成图总览](代码路线成图总览.md) → [v31 结论](runs/scene-design-v31/conclusions.md) → [v29 对照结果](runs/scene-data-v29/results.md) → [核心源码](src/chartmeta/)**。需要追溯早期设计思路时，再看 [流程详解](docs/46-实验流程详解.md) 和 [文档索引](docs/README.md)。

GitHub 可以直接显示 Markdown 和图片。HTML 文件需要下载或通过本地 HTTP 服务打开；在 GitHub 文件页点击 HTML，看到的是文件内容。

<a id="methods"></a>

## 方法概览：从直接生图到代码合成

项目中的“代码路线”包含几类不同的尝试。下表说明各阶段让模型和程序分别做什么；详细流程及对应图片见 [完整方法图集](代码路线成图总览.md)。

| 阶段 | 生图或视觉模型负责什么 | 代码负责什么 | 进一步阅读 |
| --- | --- | --- | --- |
| 抽象结构迁移 | 从参考设计提取关系结构，再适配新需求 | 结构校验、模板渲染、评审卡片与实验编排 | [早期运行说明](docs/06-running-experiments.md) · [src/analogy](src/analogy/) |
| 直接生图与自动筛选 | 产生构想、绘制完整海报、读图评价 | 数据规则、OCR、遮数估读、趋势与矛盾检查、多稿筛选 | [流程详解](docs/46-实验流程详解.md) · [历史消融结果](docs/44-ablation-results.md) |
| v18–v20：修正已有设计稿 | 解析图中的物件、数据载体和部件关系 | 分割、测量、调整比例、修补背景、按层组装与修复连接 | [v18](runs/chart-code-value-v18/report.md) · [v19](runs/chart-asset-assembly-v19/report.md) · [v20](runs/chart-asset-repair-v20/README.md) |
| v21–v23：模型生成绘图或编辑代码 | 根据数据、设计要求及可选参考图生成 Python 程序 | 隔离执行、素材准备、保护区与数据几何检查、重放 | [v21](runs/chart-vlm-codegen-v21/README.md) · [v22](runs/chart-vlm-codegen-v22/README.md) · [v23](runs/chart-vlm-codegen-v23/report.md) |
| v26：参考布局与通用渲染 | 提取参考的布局、配色与装饰方向，生成主题装饰 | 固定 Python/SVG 渲染器绘制数据载体和文字 | [v26 报告](runs/chartgalaxy-v26/report.md) |
| v27–v28：独立素材与可编辑 HTML | 生成独立物件素材，再生成拼装程序 | 去底、图标计数、HTML/CSS 排版、浏览器渲染与编辑器检查 | [v27](runs/editable-design-v27/report.md) · [v28](runs/editable-design-v28/report.md) |
| v29–v30：素材驱动的场景合成 | 规划素材、部件规则和场景程序；依据截图反馈修订 | 根据数据控制水位、地形、物件位置、文字和合成顺序 | [v29](runs/scene-data-v29/results.md) · [v30](runs/scene-design-v30/conclusions.md) |
| v31：代理参与的代码视觉打磨 | 复用已有素材与设计参照，Codex 编写并迭代程序 | 玻璃材质、真实水位、水平台阶、阴影、标签、重放与换数据检查 | [v31](runs/scene-design-v31/conclusions.md) · [最终渲染程序](scripts/scene-design-v31/) |

下面的联系图展示不同题目和代码方案的外观；每张图的编号可以在 [完整图集](代码路线成图总览.md) 中追溯。

![代码路线的 16 张设计总览](docs/code-gallery/overview.jpg)

<a id="directories"></a>

## 仓库目录：每个文件夹做什么

### 主要目录

| 目录 | 用途 | 什么时候看 |
| --- | --- | --- |
| [docs/](docs/) | 研究文档、实验协议、阶段结论、配图、PPT 和图库 | 理解方法、查看结果和寻找研究记录时 |
| [src/](src/) | 可复用的 Python 实现，分为早期 `analogy` 与后续 `chartmeta` | 阅读或修改算法、渲染与检查逻辑时 |
| [scripts/](scripts/) | 各轮实验入口，以及取参考、生成、恢复、审计和制作报告的脚本 | 运行某个实验或重新生成已有报告时 |
| [tests/](tests/) | 数据结构、几何、接口适配、素材合成、浏览器检查等 pytest 测试 | 修改实现后验证局部行为时 |
| [data/](data/) | 任务需求、原始数据快照、示例和结构词表 | 核对某个数值的来源，或添加新任务时 |
| [library/](library/) | 参考作品筛选、设计思路卡，以及早期抽象结构库 | 检查设计套路的出处、检索或建库过程时 |
| [prompts/](prompts/) | 可复用的提示词模板；部分后续提示也冻结在各轮运行目录中 | 理解模型输入或调整提示词时 |
| [schemas/](schemas/) | 需求、隐喻映射、关系结构的 JSON Schema | 核对早期结构化输入输出格式时 |
| [examples/](examples/) | 最小 JSON 示例 | 快速理解需求、映射和关系结构的写法时 |
| [runs/](runs/) | 每轮实验的实际产物，包括图片、程序、请求、回答、评审和失败记录 | 查看某次实验到底执行了什么时 |
| [reports/](reports/) | 早期结构迁移 v1–v6 的实验报告和试验协议 | 追溯最初的抽象迁移研究时 |
| [reviews/](reviews/) | 早期人工复核网页、题目映射和页面生成脚本 | 复核早期小图标实验的可识别性时 |
| [guide/](guide/) | 早期结构迁移流水线的开发指南与里程碑 | 理解 `src/analogy/` 的原始设计规范时 |
| [pre/](pre/) | 可独立打开的交互讲解网页及静态素材 | 演示早期流程和实验结果时 |
| [archive/](archive/) | 2026 年 10 月原型的冻结快照 | 阅读历史版本、原始实验和旧报告时 |

这些目录可以按用途串起来理解：**[data](data/) 提供任务 → [library](library/) 提供参考 → [prompts](prompts/) 定义模型输入 → [src](src/) 与 [scripts](scripts/) 执行 → [runs](runs/) 保存证据 → [docs](docs/) 与 [reports](reports/) 解释结果**。

### 文档、图集与演示的子目录

| 路径 | 内容 |
| --- | --- |
| [docs/README.md](docs/README.md) | 按编号组织的研究文档索引；编号表示历史顺序 |
| [docs/code-gallery/](docs/code-gallery/) | 代码路线的 16 宫格总览、18 页方法拼图，以及来源清单 [manifest.json](docs/code-gallery/manifest.json) |
| [docs/代码生成图版本预览.md](docs/代码生成图版本预览.md) | 与根目录 [成图总览](代码路线成图总览.md) 同步生成的文档入口 |
| [docs/assets/](docs/assets/) | 研究说明、筛选页面与人工复核所用的配图 |
| [docs/assets/explainer/](docs/assets/explainer/) | 问题示意、方法流程和历史结果图 |
| [docs/assets/reference-review/](docs/assets/reference-review/) | 参考作品筛选用的审阅图片 |
| [docs/assets/relation-review/](docs/assets/relation-review/) · [figurative-review/](docs/assets/figurative-review/) · [contour-review/](docs/assets/contour-review/) | 关系构图、隐喻化和轮廓路线的复核素材 |
| [docs/assets/formal-review/](docs/assets/formal-review/) · [formal-review-v10/](docs/assets/formal-review-v10/) · [formal-review-v11/](docs/assets/formal-review-v11/) | 不同正式实验轮次的复核图片 |
| [docs/assets/screen-v5/](docs/assets/screen-v5/) · [screen-v6/](docs/assets/screen-v6/) · [screen-v7/](docs/assets/screen-v7/) · [screen-v8/](docs/assets/screen-v8/) | 早期自动筛选轮次的结果预览 |
| [docs/assets/overlay-probe/](docs/assets/overlay-probe/) | 轮廓与数据叠加探测的对照图 |
| [docs/ppt/](docs/ppt/README.md) | 汇报 PPT、PDF、逐页讲稿和生成说明 |
| [pre/assets/](pre/assets/) | 交互讲解网页用到的示意图、结果图和小测素材 |
| [reviews/2026-11-17-v6/](reviews/2026-11-17-v6/README.md) | v6 人工复核页面、放大查看页和题目编号映射 |
| [archive/2026-10-prototype/](archive/2026-10-prototype/README.md) | 早期原型说明、依赖和仓库快照清单 |
| [archive/2026-10-prototype/experiments/analogy-transfer/](archive/2026-10-prototype/experiments/analogy-transfer/README.md) | 原型的研究方案、旧源码、素材和运行产物；内部 `source/`、`assets/`、`build/` 分别保存实现、输入与输出 |

<a id="inputs"></a>

## 数据、参考库与结构化输入

### data/：任务和数据从哪里来

| 子目录 | 用途 | 示例入口 |
| --- | --- | --- |
| [data/briefs/](data/briefs/) | 早期结构迁移的文字需求 | [剩余时间](data/briefs/01-remaining-time.json) · [会员等级](data/briefs/02-membership-level.json) |
| [data/chart-briefs/](data/chart-briefs/) | 海报实验的任务 JSON 和配套 CSV；包含单位、主题、受众、编码要求和来源 | [食物排放需求](data/chart-briefs/b-food.json) · [配套数据](data/chart-briefs/b-food.csv) |
| [data/chart-sources/](data/chart-sources/) | OWID、NASA GISTEMP 等数据的本地 CSV 快照 | 用于追溯原始值和任务文件的处理方式 |
| [data/chart-references/](data/chart-references/) | 小规模参考迁移的来源记录 | [mini-sources.json](data/chart-references/mini-sources.json) |
| [data/exemplars/](data/exemplars/) | 蒲公英、沙漏、台阶、年轮等早期文字示例 | [蒲公英与时间](data/exemplars/ex-dandelion-time.json) |
| [data/taxonomy/](data/taxonomy/) | 主题领域分类 | [domains.json](data/taxonomy/domains.json) |
| [data/vocab/](data/vocab/) | 视觉通道和关系类型词表 | [channels.json](data/vocab/channels.json) · [relation-types.json](data/vocab/relation-types.json) |

早期海报对照使用 15 组任务。后续代码实验还使用了单独保存的合成数据或任务快照，具体输入见对应 `runs/` 子目录中的 `brief.json`、`input/` 或 `manifest.json`。

### library/：参考思路与中间结构

| 子目录 | 用途 |
| --- | --- |
| [library/reference-screening/](library/reference-screening/) | 参考作品目录、筛选记录、视觉描述和思路卡；主要入口是 [catalog.json](library/reference-screening/catalog.json)、[screening.json](library/reference-screening/screening.json)、[cards.json](library/reference-screening/cards.json) |
| [library/reference-screening/review-size/](library/reference-screening/review-size/) | 保留在仓库中的审阅尺寸参考图 |
| [library/reference-screening/card-calls/](library/reference-screening/card-calls/) · [screen-calls/](library/reference-screening/screen-calls/) | 参考卡提取与筛选的模型调用记录 |
| [library/chart-patterns/](library/chart-patterns/) | 较早的人工定义图表设计模式，包括叠加、融合和替换 |
| [library/structures/](library/structures/) | 早期流程接受的抽象关系结构 |
| [library/mms/](library/mms/) | 隐喻映射结构的机器可读结果 |
| [library/mms-samples/](library/mms-samples/) | 按示例保存的映射候选和中间记录 |
| [library/abstract-state/](library/abstract-state/) | 抽象结构提取阶段的状态文件 |
| [library/needs-review/](library/needs-review/) | 需要进一步人工复核的结构条目 |
| [library/rejected-structures/](library/rejected-structures/) | 被结构检查拒绝的候选，保留失败原因 |

### prompts/、schemas/ 与 examples/：格式和提示词

| 路径 | 用途 |
| --- | --- |
| [prompts/](prompts/) | 抽取、抽象、匹配、适配、组合、解码和复核提示词，例如 [extract.txt](prompts/extract.txt)、[adapt.txt](prompts/adapt.txt)、[review.txt](prompts/review.txt) |
| [prompts/chart/](prompts/chart/) | 海报迁移与读图检查模板，例如 [transfer.txt](prompts/chart/transfer.txt)、[screen.txt](prompts/chart/screen.txt)、[blind_read.txt](prompts/chart/blind_read.txt) |
| [schemas/design-brief.schema.json](schemas/design-brief.schema.json) | 设计需求的数据格式 |
| [schemas/metaphor-mapping.schema.json](schemas/metaphor-mapping.schema.json) | 隐喻映射的数据格式 |
| [schemas/relation-structure.schema.json](schemas/relation-structure.schema.json) | 抽象关系结构的数据格式 |
| [examples/brief-remaining-time.json](examples/brief-remaining-time.json) | 一份最小设计需求 |
| [examples/mms-dandelion-time.json](examples/mms-dandelion-time.json) | 一份隐喻映射示例 |
| [examples/structure-discrete-depletion.json](examples/structure-discrete-depletion.json) | 一份离散耗减结构示例 |

后续各轮的提示、实现与配置常会冻结到自己的运行目录。复核历史实验时，应同时阅读该轮协议和冻结副本。

<a id="implementation"></a>

## 源码与脚本：从哪里读起

### src/chartmeta/：海报、素材和代码路线

| 模块 | 职责 |
| --- | --- |
| [pipeline.py](src/chartmeta/pipeline.py) · [data.py](src/chartmeta/data.py) · [schemas.py](src/chartmeta/schemas.py) | 编排较早的海报流程、加载任务和组织结构化输出 |
| [image_api.py](src/chartmeta/image_api.py) · [vision_api.py](src/chartmeta/vision_api.py) · [imagegen.py](src/chartmeta/imagegen.py) | 图像与视觉模型接口、生成请求、结果记录和复用 |
| [safety.py](src/chartmeta/safety.py) · [screen.py](src/chartmeta/screen.py) | 生图前安全预审，以及 OCR、数值、比例、趋势与矛盾检查 |
| [charts.py](src/chartmeta/charts.py) · [compose.py](src/chartmeta/compose.py) | 数据图层、基本版式、合成和文字可读性处理 |
| [mini.py](src/chartmeta/mini.py) · [relations.py](src/chartmeta/relations.py) · [figurative.py](src/chartmeta/figurative.py) · [contour.py](src/chartmeta/contour.py) | 小规模迁移、关系构图、隐喻化和轮廓路线的实现 |
| [correct.py](src/chartmeta/correct.py) | 分割后测量载体、求目标比例、修补与重测；对应代码修图探索 |
| [assembly.py](src/chartmeta/assembly.py) · [asset_repair.py](src/chartmeta/asset_repair.py) | 分层素材组装及液体边界、部件连接等修复 |
| [dynamic_codegen.py](src/chartmeta/dynamic_codegen.py) | 模型程序的准备、执行与诊断等公共支持 |
| [preservation.py](src/chartmeta/preservation.py) · [preservation_gate.py](src/chartmeta/preservation_gate.py) | 原图像素保留审计和修补接受条件的合并 |
| [design_compile.py](src/chartmeta/design_compile.py) | 资产准备、设计保留约束及数据驱动编译的支持逻辑 |
| [reference_layout.py](src/chartmeta/reference_layout.py) | 参考布局计划、素材处理、SVG 渲染与成图测量；用于 v26 |

### src/analogy/：早期抽象结构迁移

| 模块 | 职责 |
| --- | --- |
| [cli.py](src/analogy/cli.py) · [core.py](src/analogy/core.py) · [models.py](src/analogy/models.py) | 命令行、配置、模型客户端和数据模型 |
| [library.py](src/analogy/library.py) · [gates.py](src/analogy/gates.py) | 抽象关系建库与结构闸门 |
| [pipeline.py](src/analogy/pipeline.py) · [protocol.py](src/analogy/protocol.py) | 任务编排、实验协议和运行记录 |
| [composition.py](src/analogy/composition.py) · [assembly.py](src/analogy/assembly.py) · [render.py](src/analogy/render.py) | 早期场景组合、素材装配和模板渲染 |

该部分配套规范见 [guide/README.md](guide/README.md)：[架构](guide/01-architecture.md)、[数据与配置](guide/02-data-and-config.md)、[在线生成](guide/04-online-generation.md)、[闸门](guide/05-gates.md)、[CLI 与测试](guide/08-cli-tests-milestones.md)。指南描述早期流程及里程碑，后续代码路线的具体条件以各轮协议为准。

### scripts/：按用途找入口

| 用途 | 脚本入口 |
| --- | --- |
| 参考作品收集、下载、筛选和卡片提取 | [harvest-iib-catalog.py](scripts/harvest-iib-catalog.py) · [download-iib-images.py](scripts/download-iib-images.py) · [screen-references.py](scripts/screen-references.py) · [extract-reference-cards.py](scripts/extract-reference-cards.py) |
| 早期图表与关系路线 | [chart-m1.py](scripts/chart-m1.py) · [chart-relations-v2.py](scripts/chart-relations-v2.py) · [figurative-pilot.py](scripts/figurative-pilot.py) · [contour-pilot.py](scripts/contour-pilot.py) |
| 筛选实验、正式实验与原始直接生图对照 | [screen-pilot.py](scripts/screen-pilot.py) · [formal-pilot.py](scripts/formal-pilot.py) · [raw-direct.py](scripts/raw-direct.py) |
| 历史四组消融汇总 | [ablation-analysis.py](scripts/ablation-analysis.py) |
| v17–v20 修图与素材组装 | [correct-v17.py](scripts/correct-v17.py) · [code-value-v18.py](scripts/code-value-v18.py) · [asset-assembly-v19.py](scripts/asset-assembly-v19.py) · [asset-repair-v20.py](scripts/asset-repair-v20.py) |
| v21–v23 代码生成、保留设计和编译 | [vlm-codegen-v21.py](scripts/vlm-codegen-v21.py) · [vlm-codegen-v22.py](scripts/vlm-codegen-v22.py) · [design-compile-v23.py](scripts/design-compile-v23.py) |
| v24 审计与 v25 协议检查 | [preservation-v24-audit.py](scripts/preservation-v24-audit.py) · [validate-image-code-v25-protocol.py](scripts/validate-image-code-v25-protocol.py) |
| v26–v28 参考布局与可编辑设计 | [chartgalaxy-v26.py](scripts/chartgalaxy-v26.py) · [editable-design-v27.py](scripts/editable-design-v27.py) · [editable-design-v28.py](scripts/editable-design-v28.py) |
| v29–v30 场景代码实验 | [scene-data-v29.py](scripts/scene-data-v29.py) · [scene-design-v30.py](scripts/scene-design-v30.py) |
| v31 渲染、审计与汇总 | [scene-design-v31.py](scripts/scene-design-v31.py) · [scene-design-v31-audit.py](scripts/scene-design-v31-audit.py) · [scene-design-v31-report.py](scripts/scene-design-v31-report.py) |
| v31 两个具体渲染器 | [scripts/scene-design-v31/](scripts/scene-design-v31/) 下的 [common.py](scripts/scene-design-v31/common.py)、[water.py](scripts/scene-design-v31/water.py)、[wind.py](scripts/scene-design-v31/wind.py)；分别提供公共合成工具、用水渲染和风电渲染 |
| 模型程序的隔离执行 | [codegen-sandbox.sh](scripts/codegen-sandbox.sh) · [codegen-sandbox-serial.sh](scripts/codegen-sandbox-serial.sh) |
| 重新生成本文推荐的完整图库 | [build-code-gallery.py](scripts/build-code-gallery.py) |
| 流程图、讲解图与 PPT | [draw-main-pipeline.py](scripts/draw-main-pipeline.py) · [build-explainer-figures.py](scripts/build-explainer-figures.py) · [build-ppt.py](scripts/build-ppt.py) |

带 `recover`、`resume`、`audit`、`report`、`browser` 或 `review` 的同族脚本通常分别用于恢复、续跑、审计、汇总、浏览器检查或评审。运行前应阅读脚本参数与该轮说明；其中一些会调用远程模型。

<a id="runs"></a>

## runs/：全部实验目录索引

下列索引覆盖当前仓库 `runs/` 下的 **62 个实验目录**。目录名表示一次具体运行或开发阶段；有些目录是预检、接口探测、协议冻结、恢复或中止记录。完成情况以该目录的报告、状态和原始记录为准。

### 早期结构迁移、会话桥接与本地预检

| 目录 | 用途 |
| --- | --- |
| [pilot-auto/](runs/pilot-auto/) | 早期自动结构迁移试验，包含条件、指标和图库 |
| [pilot-sol/](runs/pilot-sol/) | 使用 sol 模型的早期试验 |
| [pilot-sol-v3/](runs/pilot-sol-v3/) | v3 结构迁移实验与校准记录 |
| [pilot-sol-v4/](runs/pilot-sol-v4/) | v4 实验、冻结输入和执行记录 |
| [pilot-sol-v5/](runs/pilot-sol-v5/) | v5 组合与渲染改进实验 |
| [pilot-sol-v6/](runs/pilot-sol-v6/) | v6 结构迁移、装配预览与结果 |
| [pilot-sol-v6-mask-recheck/](runs/pilot-sol-v6-mask-recheck/) | 对 v6 的遮罩相关结果做补充核对 |
| [sol-library/](runs/sol-library/) | sol 模型建库的提取结果、索引和日志 |
| [sol-smoke/](runs/sol-smoke/) | 模型抽取的最小冒烟验证 |
| [sol-bridge/](runs/sol-bridge/) | 早期会话文件桥接请求和待处理状态 |
| [sol-v4-bridge/](runs/sol-v4-bridge/) | v4 会话桥接中间产物 |
| [sol-v5-bridge/](runs/sol-v5-bridge/) | v5 会话桥接中间产物 |
| [sol-v6-bridge/](runs/sol-v6-bridge/) | v6 会话桥接中间产物 |
| [preflight-1.5b/](runs/preflight-1.5b/) | 早期 1.5B 本地模型预检记录 |
| [preflight-bounded/](runs/preflight-bounded/) | 有界调用预检与调用日志 |

### 早期海报、关系表达、轮廓与叠加

| 目录 | 用途 |
| --- | --- |
| [chart-m1/](runs/chart-m1/) | 海报路线最初的实验、问题记录与冻结信息 |
| [chart-m1-bridge/](runs/chart-m1-bridge/) | 海报路线的会话桥接产物 |
| [chart-m1-dryrun/](runs/chart-m1-dryrun/) | 叠加、融合和替换等路线的本地试渲染 |
| [chart-m1-runtime-fix/](runs/chart-m1-runtime-fix/) | 运行环境修复、接口诊断和补充结果 |
| [chart-transfer-mini/](runs/chart-transfer-mini/) | 小规模参考迁移及其实现留档 |
| [chart-relations-v2/](runs/chart-relations-v2/) | 用关系构图表达数据的开发实验 |
| [chart-figurative-v3/](runs/chart-figurative-v3/) | 隐喻化构想、设计模式与结果 |
| [chart-contour-v4/](runs/chart-contour-v4/) | 让数据沿轮廓或主体形状表达的尝试 |
| [chart-contour-overlay-probe/](runs/chart-contour-overlay-probe/) | 轮廓与数据叠加的第一轮探测 |
| [chart-contour-overlay-probe-v2/](runs/chart-contour-overlay-probe-v2/) | 上述探测的第二轮 |
| [probe-contour/](runs/probe-contour/) | 轮廓骨架最小测试 |
| [probe-edits/](runs/probe-edits/) | 图像编辑、骨架和多图输入的接口探测 |

### 自动筛选、正式实验与历史消融

| 目录 | 用途 |
| --- | --- |
| [chart-screen-v5/](runs/chart-screen-v5/) | 初步筛选流程与修正后的结果记录 |
| [chart-screen-v6/](runs/chart-screen-v6/) | 食物等任务上的筛选扩展 |
| [chart-screen-v7/](runs/chart-screen-v7/) | 趋势与加速表达等筛选开发 |
| [chart-screen-v8/](runs/chart-screen-v8/) | 按数据类型约束载体的筛选实验 |
| [chart-formal-v9/](runs/chart-formal-v9/) | 首轮正式实验的任务与执行记录 |
| [chart-formal-v10-prelim-aborted/](runs/chart-formal-v10-prelim-aborted/) | v10 前置中止记录，保留已建立任务 |
| [chart-formal-v10/](runs/chart-formal-v10/) | 原五组任务的正式实验及补充评审 |
| [chart-formal-v11/](runs/chart-formal-v11/) | 扩大到额外十组任务的实验 |
| [chart-raw-v12/](runs/chart-raw-v12/) | 原始直接生图对照与四种方法汇总，关键文件为 [ablation.json](runs/chart-raw-v12/ablation.json) |

### 代码修图、动态程序、独立素材与场景合成

| 目录 | 用途与结果入口 |
| --- | --- |
| [chart-correct-v17/](runs/chart-correct-v17/) | 代码修正路线的环境准备与开发记录；方案见 [57](docs/57-code-correction-protocol.md) |
| [chart-code-value-v18/](runs/chart-code-value-v18/) | 原设计稿与代码修图比较；[报告](runs/chart-code-value-v18/report.md) |
| [chart-asset-assembly-v19/](runs/chart-asset-assembly-v19/) | 分割素材后按数据重组；[报告](runs/chart-asset-assembly-v19/report.md) |
| [chart-asset-repair-v20/](runs/chart-asset-repair-v20/) | 修复液体边界与灯杆连接；[说明](runs/chart-asset-repair-v20/README.md) |
| [chart-vlm-codegen-v21/](runs/chart-vlm-codegen-v21/) | 仅数据代码与参考设计代码两组；[报告](runs/chart-vlm-codegen-v21/report.md) |
| [chart-vlm-codegen-v22/](runs/chart-vlm-codegen-v22/) | 强调原图像素和语义元素保留；[报告](runs/chart-vlm-codegen-v22/report.md) |
| [chart-vlm-codegen-v23/](runs/chart-vlm-codegen-v23/) | 资产计划、数据约束编译和失败候选；[报告](runs/chart-vlm-codegen-v23/report.md) |
| [chart-preserve-v24/](runs/chart-preserve-v24/) | 历史修补候选审计；[说明](runs/chart-preserve-v24/README.md) |
| [chart-image-code-v25/](runs/chart-image-code-v25/) | 图像与代码协同实验的协议及实现冻结记录；当前图库中没有该轮成图 |
| [chartgalaxy-v26/](runs/chartgalaxy-v26/) | 参考布局、主题装饰和程序化数据图表；[报告](runs/chartgalaxy-v26/report.md) |
| [editable-design-v27/](runs/editable-design-v27/) | 独立生成素材、代码拼装和可编辑 HTML 的单例验证；[报告](runs/editable-design-v27/report.md) |
| [editable-design-v28/](runs/editable-design-v28/) | 四题素材拼装与直接生图对照；[报告](runs/editable-design-v28/report.md) |
| [scene-data-v29/](runs/scene-data-v29/) | 六题直接图、自由代码和部件约束代码对照；[结果](runs/scene-data-v29/results.md) |
| [scene-design-v30/](runs/scene-design-v30/) | 两素材、完整素材与专门视觉修改；[结论](runs/scene-design-v30/conclusions.md) |
| [scene-design-v31/](runs/scene-design-v31/) | 用水和风电的最终代码打磨、换数据和完整性检查；[结论](runs/scene-design-v31/conclusions.md) |
| [scene-design-v32/](runs/scene-design-v32/) | 三维主体与独立背景合成、三题五组对照、换数据和编辑检查；[结果](runs/scene-design-v32/README.md) |
| [scene-design-v33/](runs/scene-design-v33/) | 思路卡、匿名构思、生图设计与可编辑三维重建的单题回放，含换数与反馈检查。[结果](runs/scene-design-v33/README.md) |
| [scene-design-v34/](runs/scene-design-v34/) | 参考库迁移到六个新主题，含生图设计、可编辑 Blender 重建、换数测试和[原图对照](runs/scene-design-v34/README.md)。 |
| [scene-design-v35/](runs/scene-design-v35/) | 在三种新场景中检查遮挡面积、吊杆连接、箱体支撑和换数后的[成图效果](runs/scene-design-v35/README.md)。 |
| [scene-design-v37/](runs/scene-design-v37/) | 12 个场景中检验替换后的读数、遮挡和编辑稳定性，含[指标与复现说明](runs/scene-design-v37/README.md)。 |
| [scene-design-v36/](runs/scene-design-v36/) | 生图环境、三维部件和文字分层，含同题对照、换数、主体替换、压力测试和[复现说明](runs/scene-design-v36/README.md)。 |

### 模型与接口可用性验证

| 目录 | 用途 |
| --- | --- |
| [chart-inferera-smoke/](runs/chart-inferera-smoke/) | 图像接口的第一轮冒烟验证 |
| [chart-inferera-smoke-v2/](runs/chart-inferera-smoke-v2/) | 认证后的接口与模型目录验证；[说明](runs/chart-inferera-smoke-v2/README.md) |
| [chart-inferera-verified/](runs/chart-inferera-verified/) | 已验证生成路径与复用记录 |
| [inferera-model-check/](runs/inferera-model-check/) | 文字、视觉模型与已知图片答案的核对；[说明](runs/inferera-model-check/README.md) |
| [thuvis-model-check/](runs/thuvis-model-check/) | 图像模型名称及生成入口验证 |

### 打开某个实验后，内部文件怎么看

各轮结构有所不同，常见约定如下。一次具体运行是否具有这些文件，需要以该目录实际内容为准。

| 常见文件或子目录 | 保存什么 |
| --- | --- |
| `report.md`、`results.md`、`conclusions.md`、`README.md` | 执行情况、方法条件、逐题结果、开发观察与局限，建议优先读 |
| `results.json`、`summary.json`、`metrics.json` | 可供脚本读取的结果、计数和检查汇总 |
| `manifest.json`、`frozen-inputs.json`、`*-sha256.json` | 输入、实现、依赖文件或产物的冻结清单与哈希 |
| `brief.json`、`plan.json`、`selection.json` | 本题数据、素材或布局计划，以及实际选择了哪个候选 |
| `samples/`、`water/`、`wind/` 等任务子目录 | 逐题保存素材、候选、程序和结果 |
| `assets/`、`sources/`、`resources/` | 生成素材、来源资料、字体、第三方代码与许可证 |
| `first/`、`refined/`、`revised/`、`r01/` 等 | 初稿、修订稿或独立版本 |
| `input/`、`output/` | 程序实际输入与执行产物；常见程序为 `input/program.py` |
| `render.png`、`preview.jpg`、`*.preview.jpg` | 完整渲染图与压缩预览；查看整体效果时优先打开预览 |
| `scene.json`、几何或文字记录 | 程序导出的场景位置、端点、文字框等诊断信息 |
| `replay/`、`half_max/`、`rotate/`、`reversed/`、`zero/` | 原数据重放、最大值减半、轮换、逆序和全零输入检查 |
| `calls/`、`request*.json`、响应和日志文件 | 模型输入、回答、调用状态、已记录用量和运行错误 |
| `failures.json`、`interruption.json`、恢复记录 | 未完成、失败、中止及离线恢复的证据 |
| `review.html`、`gallery.html`、`editor.html` | 对照查看页、图库或可编辑成品；通常需要浏览器与配套资产 |

例如 v31 的最终用水图位于 [water/r03/original/output/](runs/scene-design-v31/water/r03/original/output/)，最终风电图位于 [wind/r05/original/output/](runs/scene-design-v31/wind/r05/original/output/)。这两个目录的原始输入、图片和场景记录可以结合 [渲染程序](scripts/scene-design-v31/) 一起阅读。

<a id="usage"></a>

## 如何查看与运行

### 只看已有图片和报告

无需配置模型密钥。直接在 GitHub 打开 [成图总览](代码路线成图总览.md)，或下载仓库后打开 [内嵌图片 HTML](docs/代码路线成图总览.html)。保留完整目录结构，可以继续查看各轮 `review.html` 与其相对路径图片。

也可以在仓库根目录启动本地静态服务：

```bash
python3 -m http.server 8000 --bind 127.0.0.1
```

随后用浏览器访问 `http://127.0.0.1:8000/`，进入 `docs/代码路线成图总览.html` 或 `pre/index.html`。该命令只提供本地文件，不调用生成模型。

### 安装 Python 依赖与运行测试

项目要求 Python 3.10 或更新版本，依赖定义见 [pyproject.toml](pyproject.toml)。

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[test,chart]"
.venv/bin/python -m pytest -q
```

`test` 安装 pytest；`chart` 补充海报流程使用的 OpenCV、OCR 和 Matplotlib。分割和修补实验还有 `correct` 可选依赖，并需要自行准备对应本地模型。浏览器实验额外依赖 Playwright 与可用浏览器；查看现有 PNG/JPG 和报告不需要安装这些工具。

### 重新制作图库

```bash
.venv/bin/python scripts/build-code-gallery.py
```

该脚本读取已有运行图片，不调用生图或视觉接口；生成根目录 [成图总览](代码路线成图总览.md)、[docs 下的预览文档](docs/代码生成图版本预览.md)、[离线 HTML](docs/代码路线成图总览.html) 和 [拼图来源清单](docs/code-gallery/manifest.json)。它需要现有实验图片和可用中文字体；换机器运行时，请检查脚本开头的 `FONT` 路径。

### 新建直接生图实验

下面是早期正式实验入口的示例，参数定义见 [formal-pilot.py](scripts/formal-pilot.py)。远程调用需要根据 [config.thuvis.toml](config.thuvis.toml) 配置接口，并通过环境变量 `THUVIS_API_KEY` 或本地 `.secrets/thuvis-api-key` 提供密钥。

```bash
.venv/bin/python scripts/formal-pilot.py \
  --config config.thuvis.toml \
  --execute \
  --out runs/my-formal-run \
  --briefs b-food,b-poverty \
  --stop-after safety
```

该示例运行到安全预审；去掉 `--stop-after safety` 才继续后续阶段。预审等模型请求也可能产生费用。各轮脚本的调用、重试和恢复策略不同，请采用新的运行目录，保留对应协议、请求记录与失败状态。

### 早期结构迁移命令行

安装后可查看 `analogy --help`，入口实现是 [src/analogy/cli.py](src/analogy/cli.py)，提供 `build-library`、`run`、`resume`、`experiment`、`report` 和 `doctor`。示例配置与实际运行条件见 [早期运行说明](docs/06-running-experiments.md)。

<a id="configuration"></a>

## 配置与本地文件说明

### 根目录配置文件

| 文件 | 用途 |
| --- | --- |
| [pyproject.toml](pyproject.toml) | Python 版本、依赖、可选依赖、`analogy` 命令和 pytest 配置 |
| [config.example.toml](config.example.toml) | 早期结构迁移的配置示例，包含模型、建库、生成、渲染和实验参数 |
| [config.pilot.toml](config.pilot.toml) | 早期 pilot 实验配置 |
| [config.sol.toml](config.sol.toml) | sol 模型版早期流程配置 |
| [config.sol-v4.toml](config.sol-v4.toml) · [config.sol-v5.toml](config.sol-v5.toml) · [config.sol-v6.toml](config.sol-v6.toml) | 不同早期实验版本的参数快照 |
| [config.chart-m1.toml](config.chart-m1.toml) | 初期海报流水线的语言模型和图表配置 |
| [config.image-inferera.toml](config.image-inferera.toml) | 图像接口、视觉接口和实验配置 |
| [config.thuvis.toml](config.thuvis.toml) | 直接生图阶段的图像、视觉、评审及安全配置 |
| [.gitattributes](.gitattributes) | 保持归档证据字节、将图像与字体作为二进制文件处理 |
| [.gitignore](.gitignore) | 定义密钥、环境、缓存、本地模型和原始返回文件等排除项 |

配置中的服务、模型别名和本地路径对应历史运行环境。新运行前应自行核对可用性；过去的接口探测结果保存在 [接口验证目录](#runs)。

### 仅在本机出现的目录

| 路径 | 用途与提交情况 |
| --- | --- |
| `.venv/`、`venv/` | Python 虚拟环境，不提交 |
| `.secrets/`、`.env`、`.env.*` | 本地密钥与环境变量文件，按忽略规则处理 |
| `runtime/` | 本地模型、运行依赖等，不提交 |
| `__pycache__/`、`.pytest_cache/`、`.cache/` | Python 和测试等缓存，不提交 |
| `runs/**/original.bin` | 图像接口原始返回二进制，不提交；仓库保留相应转换图或预览 |
| `library/reference-screening/large/`、`thumbnails/`、`contact-sheets/`、`raw-pages/` | 大尺寸参考图、批量缩略图和抓取页面，不提交 |

<a id="results"></a>

## 结果应该如何理解

### 早期直接生图与贡献拆分

[2026-11-22 的历史报告](docs/44-ablation-results.md) 比较了 15 组数据、合计 300 张图。在当轮冻结的规则和模型评审下，记录如下：

| 做法 | 合格数 | 报告中的合格率 |
| --- | ---: | ---: |
| 原始直接生图 | 6/60 | 10% |
| 规则化直接生图 | 46/60 | 77% |
| 自由构思后生图 | 59/90 | 66% |
| 参考库构思后生图 | 73/90 | 81% |

这些数值属于该轮直接生图实验；不同路线的稿数、额外数字规则和评审缺失处理会影响比较。完整条件与补充分析见 [历史报告](docs/44-ablation-results.md) 和 [原始汇总](runs/chart-raw-v12/ablation.json)。

### 后续代码路线

- [v23](runs/chart-vlm-codegen-v23/report.md) 保留了成功渲染但未通过验收的候选，说明运行成功、内部遮罩比例合格和最终设计可用是不同的检查层次。
- [v29](runs/scene-data-v29/results.md) 分别报告六题中各方法的完成、缺评和数据/设计结果，避免把中断算成数据错误。
- [v30](runs/scene-design-v30/conclusions.md) 比较素材完整度和一次视觉修改；风电曾出现自动评价通过但实际仍是斜坡的情况。
- [v31](runs/scene-design-v31/conclusions.md) 在两个已知开发题上继续打磨，最终选择用水 r03、风电 r05，并检查重放、减半、轮换和全零输入。

本项目保留模型代理评价、程序诊断和开发观察的来源。小样本开发结果、同一程序的换数据版本，以及 Codex 参与打磨的成品，应结合各自条件阅读；图集中的 94 张输出包含历史迭代和失败候选，不能直接当作 94 个独立测试样本或成功案例。

<a id="provenance"></a>

## 数据、参考作品与归档说明

- **数据来源**：真实任务的来源和处理方式写在 [任务 JSON](data/chart-briefs/) 中，原始快照保存在 [data/chart-sources/](data/chart-sources/)；合成数据在各轮任务中标注。
- **生成与渲染来源**：仓库同时包含直接生图、素材生成、代码修图、SVG/HTML 与 Python 渲染。以各轮协议和实际输入为准，可以从 [图库清单](docs/code-gallery/manifest.json) 追溯图片来源。
- **参考作品**：主要参考库来自 Information is Beautiful Awards 等原始来源，版权归原作者。来源链接保存在 [参考卡](library/reference-screening/cards.json) 中，仓库保留审阅尺寸素材供研究核对。
- **第三方实现与字体**：后续实验保留了所使用的来源、固定版本和许可证；请查看相应运行目录的 `sources/`、`resources/` 或 `upstream/`。
- **历史完整性**：后续实验通常另建运行目录，并保存输入、代码、素材和结果哈希；恢复与修订记录也一并归档。阅读历史结论时，应使用对应轮次的原始记录。

相关工作与引用见 [docs/references.md](docs/references.md)，完整探索记录从 [docs/README.md](docs/README.md) 进入，最早的原型从 [archive/2026-10-prototype/README.md](archive/2026-10-prototype/README.md) 进入。
