# 文档索引

导师汇报成品：[PPT、PDF 与讲稿](ppt/README.md)（22 页，内容截至 2026-11-23）。

文档按时间编号，保留了完整的探索过程。**第一次阅读建议只看前三份**：

1. [46-实验流程详解.md](46-实验流程详解.md)：最新方法，配图，通俗讲解（对应网页版 [../pre/index.html](../pre/index.html)）
2. [44-ablation-results.md](44-ablation-results.md)：贡献拆分实验的结果
3. [45-工作汇报.md](45-工作汇报.md)：从零开始的思路和下一步计划

## 按阶段分类

### 阶段 1：抽象结构迁移、小图标实验（2026-11-16，最后放弃）

| 文档 | 内容 |
| --- | --- |
| [00-stage1-readme.md](00-stage1-readme.md) | 阶段 1 的原始项目说明 |
| [01](01-feasibility.md)—[05](05-roadmap.md) | 可行性、流程、原创性闸门、评估、路线图 |
| [06](06-running-experiments.md)—[08](08-gpt-execution-plan.md) | 运行方式、会话模型测试、执行方案 |
| [09](09-v4-guide.md)—[12](12-mask-recheck-guide.md) | v4—v6 迭代指南 |
| [../reports/](../reports/) | v1—v6 各轮实验报告 |

### 阶段 2：隐喻海报（2026-11-17）

| 文档 | 内容 |
| --- | --- |
| [13](13-poster-metaphor-pipeline.md) | 隐喻海报类比迁移流程 |
| [14](14-poster-pilot-execution-plan.md) | 海报预实验执行方案 |

### 阶段 3：带真实数据的隐喻图表，摸索画法（2026-11-18—19）

| 文档 | 内容 |
| --- | --- |
| [15](15-chart-metaphor-transfer-plan.md)、[16](16-experiment-overview.md) | 图表迁移方案、实验总览 |
| [17](17-inferera-smoke-test.md) | 接入生图和视觉模型接口 |
| [18](18-mini-experiment-results.md) | 第一轮：程序合成，隐喻偏弱 |
| [19](19-relational-pilot-protocol.md)—[21](21-human-image-review.md) | 第二轮：保留物件关系 |
| [22](22-reference-library-review.md) | 参考库重建：1017 件获奖作品 → 110 件 |
| [23](23-figurative-pilot-protocol.md)—[25](25-figurative-pilot-results.md) | 第三轮：12 种套路、骨架引导 |
| [26](26-contour-pilot-protocol.md)、[27](27-contour-human-review.md)、[29](29-contour-pilot-results.md) | 第四轮：沿轮廓排布数据 |
| [28](28-overlay-probe-results.md) | 先画插画、后叠数据 |

### 阶段 4：生成 → 检验 → 筛选（2026-11-20）

| 文档 | 内容 |
| --- | --- |
| [30](30-screen-pilot-results.md) | 孕产妇组：“门槛”方案 4/4 通过 |
| [31](31-screen-food-plastic-results.md) | 食物、塑料组 |
| [32](32-plastic-acceleration-results.md) | 时间序列：参照关系与台阶载体 |
| [33](33-typed-carrier-results.md) | 按数据类型选载体，新数据验证 |

### 阶段 5：正式实验、安全审核、评审模型（2026-11-20—21）

| 文档 | 内容 |
| --- | --- |
| [34](34-formal-pilot-protocol.md) | 正式实验方案（事先写定的标准） |
| [35](35-formal-human-review.md) | 第一次运行的盲评页（因密钥被停用而中断） |
| [36](36-safety-aware-pipeline.md) | 加入安全审核后的流程 |
| [37](37-formal-v10-human-review.md)、[38](38-formal-v10-results.md) | 第二次运行：盲评页、结果 |
| [39](39-deepseek-flash-vs-pro.md) | 第二评审：DeepSeek Flash 与 Pro 对比 |

### 阶段 6：扩大规模与贡献拆分（2026-11-21—22）

| 文档 | 内容 |
| --- | --- |
| [40](40-scale-up-protocol.md)—[42](42-scale-up-results.md) | 扩大到 15 组数据 |
| [43](43-ablation-protocol.md)、[44](44-ablation-results.md) | 补充“原始直接生图”，拆分三部分贡献 |
| [45](45-工作汇报.md)、[46](46-实验流程详解.md) | 汇报稿、流程详解 |

### 阶段 7：设计稿代码修正（2026-11-27 起）

| 文档 | 内容 |
| --- | --- |
| [57](57-code-correction-protocol.md) | 方案：生图模型负责设计，代码测量并修正数据元素（运行前写定） |
| [58](58-code-value-pilot-protocol.md) | v18：原图、模型编辑与代码修正的价值验证 |
| [59](59-asset-assembly-pilot.md) | v19：保留素材、分层组装的三张开发对比；含结果入口 |
| [60](60-asset-repair-development.md) | v20：水位边界、灯杆连接与挂牌归属修订；保留所有开发版本 |
| [61](61-vlm-codegen-pilot.md) | v21：VLM逐例生成绘图程序，比较无参考图与有生图参考；两例可行性验证 |
| [62](62-design-preserving-codegen.md) | v22：约束VLM局部编辑并复用原图语义元素；两例开发跟进 |
| [63](63-image-code-quality-route.md) | 生图与代码协同的保质机制调研；设计保留、数据约束与下一轮验证方案 |
| [64](64-design-compile-pilot.md) | v23：VLM规划资产、通用分割修复、动态代码合成与双重验收；[结果：两例均未通过](../runs/chart-vlm-codegen-v23/report.md) |
| [65](65-preservation-first-repair-protocol.md) | 生图与代码协同：生成可修补部件、局部对齐、独立成图验证；含历史候选审计，未运行新实验 |
| [66](66-image-code-synergy-experiment.md) | v25实验设计：6个合成开发输入、12个保留测试槽位；强纯生图/资产+代码/纯代码对照，另列同图修补；实现尚未冻结，未运行 |
| [67](67-chartgalaxy-small-reproduction.md) | v26：ChartGalaxy思路两例机制复现完成；代码比例与换数值重绘通过，尚未证明设计优势；[结果报告](../runs/chartgalaxy-v26/report.md) |
| [68](68-editable-visual-design-small-reproduction.md) | v27：Editable Visual Design单例机制复现完成；纯文字生成两类素材、模型代码拼装、换数据及图层编辑通过；[结果报告](../runs/editable-design-v27/report.md) |

### 其他

- [references.md](references.md)：参考文献（DOI 已核实）
- [AI对话工作记录.md](AI对话工作记录.md)：与 AI 协作过程的逐日记录
- [assets/](assets/)：文档中嵌入的图片；`assets/explainer/` 是流程详解的示意图

> 说明：仓库中的实验大图已转成预览 JPG（文件名形如 `raw.preview.jpg`），因此个别早期文档或 HTML 画廊里指向 `raw.png` 的链接会失效。
