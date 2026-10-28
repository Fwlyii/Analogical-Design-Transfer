# 类比设计迁移实验工作区

本目录保存当前类比迁移研究及历次开发实验的完整材料。2026-10-27 从 otherprojection/ccfa-workfiles/experiments/analogy-transfer 整体迁入；内部路径保持一致，原始实验输出未改写。

## 先看哪些文档

| 文档 | 角色 |
|---|---|
| [PLAN.md](PLAN.md) | 当前研究路线：双入口、机制表示、三层循环、预期贡献与验证方法 |
| [EXECUTION.md](EXECUTION.md) | 正在执行的开发范围、队列上限、时间估计、停止恢复与验收入口 |
| [CORRECTIONS.md](CORRECTIONS.md) | 绘制兼容问题、代码修正、同方案重放结果与判断边界 |
| [LITERATURE.md](LITERATURE.md) | 已查文献、近邻方法、来源证据与差异边界 |
| [CLOSED_LOOP.md](CLOSED_LOOP.md) | 此前讨论的闭环方案，当前方向以 PLAN.md 为准 |
| [EXPERIMENT.md](EXPERIMENT.md) | 历史实验协议与方案记录 |
| [INTENT_PIPELINE.md](INTENT_PIPELINE.md) | 上一次意图迁移实验的实际执行流程 |
| [CODEX_BATCH.md](CODEX_BATCH.md) | 更早的 Codex 批处理实验说明 |
| [RESULTS.md](RESULTS.md) | 历史离线和意图迁移实验结果；不等于当前新实验汇总 |
| [ASSESSMENT.md](ASSESSMENT.md) | 早期实验评估，保留当时的证据与范围 |

## 各轮结果分开查收

| 实验 | 结果目录 | 看图入口 |
|---|---|---|
| 修正后的双入口闭环开发实验 | build/transfer_search_v2/ | [实时图集](build/transfer_search_v2/gallery.html)、[状态](build/transfer_search_v2/status.json) |
| 六条件首批，因模板变量遗漏而停止 | build/transfer_search/ | [完整效果图](build/transfer_search/report.html)、[修正重放](build/transfer_search/diagnostics/template_context/gallery.html) |
| 固定旧设计的绘制修正诊断 | build/compatibility_replay/ | [重放图集](build/compatibility_replay/gallery.html)；不是新方法效果比较 |
| 已停止并冻结的首批闭环实验 | build/mechanism_transfer/ | [原始图集](build/mechanism_transfer/gallery.html)、[停止时报告](build/mechanism_transfer/report.html) |
| 上一次设计意图迁移实验 | build/intent_transfer/ | [原始图集](build/intent_transfer/gallery.html)、[详细离线报告](source/showcase-site/dist/analogy-experiment-report.html) |
| 早期 Codex 方案与复核实验 | build/codex_batch/ | [图集](build/codex_batch/gallery.html) |
| 初期离线规则试验 | build/ 根目录及 renders/、model/ | [图集](build/gallery.html) |

修正版每项模型的原始提示、回复、检查、成图和调用耗时保存在 build/transfer_search_v2/jobs/；完整单元的选择轨迹位于 units/。阶段汇总是 [build/transfer_search_v2/RESULTS.md](build/transfer_search_v2/RESULTS.md)。旧批次和重放诊断不混入新批次结果。

## 代码与素材

- source/analogy/：当前机制抽取、检索、分支搜索、分层绘制、评价与报告代码。
- source/intent/：上一轮实验代码；data/ 内的数据也被当前开发实验复用，不能视为新的独立测试集。
- source/codex_batch.py 等：早期批处理代码。
- source/showcase-site/：上一次验收页面的源码和构建结果。
- assets/references/ 与 assets/intent-references/：带出处记录的参考图。
- assets/fonts/：显示所需字体及许可证。
- cache/：网页、文献和构建工具缓存。

不要把缓存、编译器验证、模型自评或历史结果当作新方法已通过独立评价的证据。目录整理不改变实验结论。
