# Analogy-Based：自动化类比设计迁移

> 一条全自动的设计流水线：从优秀设计中提取“为什么有效”的关系结构，去掉表面意象，迁移到新的意象上，并自动检查结构是否保留、外观是否拉开距离、数值能否读准、公开资料中是否有先例。

例：“蒲公英表示时间”背后的结构是“可数单元不可逆地离开，剩余数量代表剩余时间”。流水线借用这个结构，换成远领域的意象（例如冰糖葫芦逐颗变少），然后自动检查和渲染。

**定位**：抽象图式和远领域类比已有先行研究（见 [references.md](docs/references.md)）。本项目的贡献在于**端到端自动化、闭环自我修正和全程留痕**，不主张思路本身是首创。

## 当前状态

已实现可运行的研究原型：建库、三种生成方法、本地闸门、SVG 渲染、实验报告和完整候选画廊。尚未实现的能力和实验限制见 [运行说明](docs/06-running-experiments.md)。

运行入口：`.venv/bin/analogy --help`；测试：`.venv/bin/pytest -q`。

首轮真实模型预试验已完成。先读 [实验分析](reports/2026-11-16-pilot.md)，再看 [全部候选画廊](runs/pilot-auto/gallery.html)。本轮没有得到通过完整本地检查的设计，不能据此声称迁移优于直接生成。

已追加当前会话 `6.1-sol` 的真实预试验，见 [最新分析](reports/2026-11-16-sol-pilot.md) 和 [12个候选画廊](runs/pilot-sol/gallery.html)。接入方式见 [会话模型测试](docs/07-session-model-testing.md)。

**交给编码模型实现时，从 [guide/README.md](guide/README.md) 开始读。**

## 目录结构

```text
Analogy-Based/
├── README.md                           项目总览（本文件）
├── docs/
│   ├── 01-feasibility.md               可行性判断：先行工作、定位、风险
│   ├── 02-pipeline.md                  自动流程：离线建库 L0–L3，在线生成 S1–S7
│   ├── 03-originality-gates.md         泄漏检查与闸门 G1–G4
│   ├── 04-evaluation.md                评估方案：基线、指标、消融
│   ├── 05-roadmap.md                   最小可行版本的分周计划
│   └── references.md                   参考文献（DOI 已核实）
├── guide/                              实现指南：交给编码模型的规范
│   ├── README.md                       入口：阅读顺序、实现顺序、必须遵守的规则
│   ├── 01-architecture.md              技术栈、代码目录、模块与接口
│   ├── 02-data-and-config.md           数据模型、运行目录、配置、缓存与日志
│   ├── 03-library-build.md             离线建库 L1–L3 的算法
│   ├── 04-online-generation.md         编排器与 S1–S3
│   ├── 05-gates.md                     闸门 G1–G4 与阈值校准
│   ├── 06-render-review-cards.md       渲染测试 S5、评审 S6、设计卡片 S7
│   ├── 07-prompts.md                   全部 LLM 提示词模板
│   ├── 08-cli-tests-milestones.md      命令行、测试计划、里程碑验收清单
│   └── 09-exemplar-search.md           自动找示例 L0：合规检索参考图（可选扩展）
├── data/
│   ├── vocab/                          关系类型词表、视觉通道词表
│   ├── taxonomy/domains.json           两层领域分类表（含相邻关系）
│   ├── exemplars/                      手工示例（目前 4 个种子示例）
│   └── exemplars-auto/                 L0 自动找到的示例（生成产物）
├── schemas/
│   ├── design-brief.schema.json        S1 设计简报
│   ├── metaphor-mapping.schema.json    L2 隐喻映射结构（MMS）
│   └── relation-structure.schema.json  L3 关系结构（结构库条目）
└── examples/
    ├── brief-remaining-time.json       设计简报示例
    ├── mms-dandelion-time.json         映射结构示例：蒲公英 → 时间
    └── structure-discrete-depletion.json  关系结构示例：离散耗尽
```

## 阅读顺序

1. [01-feasibility.md](docs/01-feasibility.md)：方向是否可行，贡献在哪里。
2. [02-pipeline.md](docs/02-pipeline.md)：整条自动流程。
3. [03-originality-gates.md](docs/03-originality-gates.md)：防抄袭和质量把关。
4. 其余文档按需查阅。

## 命名约定

- 文档用 `序号-主题.md`，按阅读顺序编号。
- 数据结构用 `<对象>.schema.json`，示例用 `<类型>-<主题>.json`。
- 离线建库阶段编号 `L0`–`L3`（`L0` 为可选的自动找示例），在线生成阶段编号 `S1`–`S7`，闸门编号 `G1`–`G4`，所有文档使用同一套编号。
- 结构库放在 `library/`；运行产物放在 `runs/<日期>-<brief_id>/<阶段目录>/`，例如 `runs/2026-11-16-remaining-time/s3-generate/`。
