# 类比设计闭环：后台执行与验收

## 当前批次

第二次修正版于 **2026-10-28 13:24:16，北京时间（UTC+8）** 启动。tmux 会话为 `analogy-closed-loop`，当前输出独立保存在 `build/transfer_search_v2/`。沿用现有 Codex CLI 登录与 gpt-6-astra / xhigh 配置，没有修改全局账号。

上一批 `build/transfer_search/` 于 05:25:12 因首批成图率 16/24 未达到门槛停止，实际完成六种条件各一单元。记录序号漏传已修正：固定24份设计重放全部成图，其中22份执行通过。更早批次 `build/mechanism_transfer/` 于 01:15 保存检查点并停止。旧成图、回复、失败记录和实现快照保留，不能与修正版混算。问题原因与固定方案重放结果见 [CORRECTIONS.md](CORRECTIONS.md)；原启动说明存入旧批次 `implementation/EXECUTION.md`。

## 时间与停止条件

- 本次沿用原硬截止，启动时剩余约 **24 小时**；最多 **840 次实际模型调用**，加上上一批已用60次，不超过原定900次。精确硬截止为 **2026-10-29 13:27:49，北京时间**。
- 首六个完整单元后检查基础成图率和接口错误比例。未达工程门槛则停止，不继续消耗扩大实验的预算。
- 首批预计需要数小时；不能用来源解析的速度推算整个设计队列。完成六个单元前 `estimated_finish` 留空，之后按规划、生成、复核等任务分别计时估算。
- 计划仍为 72 单元、最多 288 个候选；硬截止是保存已有结果的最晚上限，不是保证全部完成的承诺。
- 单次模型调用最多 12 分钟，每个任务每次启动最多尝试两次。连续服务失败、额度/登录问题会触发检查点停止。

## 实际范围

这是开发实验，保留两种输入入口：指定参考图与新数据；或根据数据从六张参考图的机制库检索。来源包括 OneZoom、Film Flowers、The Rhythm of Food、Poppy Field、Writing Without Words、Warming Stripes，出处保留在素材记录和协议中。

输入摘要完全一致的六份来源分析直接复用，均为不含目标任务的两个暂定机制假设；没有要求作者必须明确说明意图。目标是储量、正负变化、周期需求、多变量电池数据、项目区间、服务器层级六类已有合成数据。

| 条件 | 关键行为 |
|---|---|
| A_direct | 指定原图和新数据，直接设计并反馈改进 |
| A_fixed | 指定参考，固定一个机制假设，调整意象与构图 |
| A_adaptive | 指定参考，试设计反馈允许改变机制假设 |
| A_data | 只给新数据，设计并改进 |
| B_fixed | 检索后固定首选来源/机制，再设计 |
| B_feedback | 根据试设计反馈重新选择前三个候选来源/机制 |

6 条件 × 6 任务 × 2 次重复 = 72 单元。各单元两轮、每轮两个候选；第一轮展示结构，第二轮细化。六个条件共享模型、绘制器、规格长度限制和候选预算。先从周期需求任务开始检查工程稳定性，再扩展其他任务。

每单元最多 11 次模型任务：两次规划、四次规格生成、最多四次看图复核和一次来源对比。未成图的候选不作审美评价、不调用视觉模型。全部队列理论任务数最多 810，其中六份来源分析已缓存；实际调用/重试和 token 成本独立记录，不声称总成本已严格匹配。

## 修正版闭环

来源可见证据 → 多个机制假设 → 目标适配/检索 → 两个设计分支 → 编译及实际几何检查 → 基础图与内部数据变化图的看图复核 → 候选排序与第二轮修改 → 最终来源对比和留出扰动。

执行错误分成接口、布局、数据编码等类型。没有图片时视觉评价为未评价，不等同于低审美。数据测试包括非均匀数值、排名改变、记录增删、周期顺序和层级聚合；最终留出变化不反馈给生成器。

首次六个完整单元的工程门槛为成图率至少 75%、接口错误比例至多 10%。通过仅允许扩大运行，不能解释成类比设计方法已有效。

独立人工评价、留出作者/真实任务测试、完整消融、论文方法复现和栅格文生图对比仍未完成。SVG 数据绑定与模型自评不证明完整视觉语义、审美、创意或法律结论。

## 查收入口

- [实时图集](build/transfer_search_v2/gallery.html)：显示参考、候选、选择轨迹及失败。
- [实时状态与心跳](build/transfer_search_v2/status.json)：实际进度、正在执行的任务和截止时间。
- [结果汇总](build/transfer_search_v2/RESULTS.md)。
- [实验协议](build/transfer_search_v2/protocol.json)、[实际调用记录](build/transfer_search_v2/usage.json)、[输入和代码摘要](build/transfer_search_v2/manifest.json)。
- 每项原始任务：`build/transfer_search_v2/jobs/`；完整单元：`units/`。
- `report.html` 在每轮结束或检查点停止时生成图片内嵌离线版，早期可能尚未生成。
- [上批完整效果图](build/transfer_search/report.html)。
- [模板遗漏修正的同方案图集](build/transfer_search/diagnostics/template_context/gallery.html)。
- [原方案重放图集](build/compatibility_replay/gallery.html)：无新设计、无模型调用的程序诊断。
- [冻结的旧批次](build/mechanism_transfer/gallery.html)：保留当时失败及判断，非当前结果。

## 后台查看与停止

```bash
cd '/home/codex/fwl-temporay/science/Analogical Design Transfer/experiments/analogy-transfer'
tmux attach -t analogy-closed-loop
tail -f build/transfer_search_v2/worker.log
cat build/transfer_search_v2/status.json
```

请求在当前调用完成后停止：

```bash
touch build/transfer_search_v2/STOP
```

恢复前检查停止原因并确认旧进程已结束。若是工程门槛未通过，先检查失败，不直接重启扩展；修改实现需要独立批次，代码摘要会防止覆盖运行证据。不要恢复已冻结的 mechanism_transfer 或 transfer_search；历史结果和评分不得被覆盖。

关闭个人电脑或断开 SSH 不会结束服务器的 tmux；服务器自身需要保持运行与联网。
