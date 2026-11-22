# 使用现有 Codex 登录运行后台模型实验

更新日期：2026-10-23，北京时间。本轮使用本机已经登录 ChatGPT 的 Codex CLI 调用模型，Python 脚本负责排队、保存与核验，tmux 保持后台进程。没有提取登录 token，也不要求另行填写模型 API Key。

官方依据：[非交互运行](https://learn.chatgpt.com/docs/non-interactive-mode)、[身份验证](https://learn.chatgpt.com/docs/auth)。本机核查为 `codex-cli 0.162.0`，`codex login status` 返回 `Logged in using ChatGPT`。模型与推理设置沿用本机 Codex 配置，实际值保存于运行状态与每项元数据。

## 实验任务

计划队列共 156 项：

- 6 次真实参考图片理解：直接输入作者作品图片，抽取关系、图例映射、可迁移思路和不确定项；不向提取器提供预先写好的关系答案。
- 100 次设计计划生成：10 个参考—目标案例，5 种条件，各独立调用 2 次。
- 50 次单独调用的方案复核：对第一次生成的方案隐藏条件名称，检查关系、数据适配、数值绑定、差异和可读性。

5 种条件是参考图直接提示、只换意象、固定来源关系、数据约束的关系重设计、无参考的数据优先设计。案例包括树到油桶的库存表达，也包括树层级到库存、库存到含负值变化、区间到周期等冲突情形。

这些模型调用使用相同的 CLI 模型配置。两次重复不设 API 采样 seed；没有把它们描述为可完全复现的固定随机种子生成。复核使用同一模型的另一次调用，不能当作独立专家或不同模型提供者的评价。

本轮输出真实模型生成的关系卡、方案与复核。展示预览采用共同的有限 SVG 渲染器和目标标准值；模型原始数值绑定另行核查，不能因为程序图画得正确就判定模型输出正确。当前未调用文生图模型。

## 查收入口

- [当前状态](build/codex_batch/status.json)
- [模型方案图集](build/codex_batch/gallery.html)
- [实际输出汇总](build/codex_batch/summary.json)
- [逐项结果索引](build/codex_batch/results.json)
- [实验队列协议](build/codex_batch/protocol.json)
- 日志：`build/codex_batch/run.log` 和 `events.jsonl`
- 每项原始提示、CLI 事件、回复、调用耗时及核验：`build/codex_batch/jobs/`

图集随已完成项目更新。状态中的 completed 表示已经保存并通过 JSON 格式验证的任务数，planned 表示队列总数，不把排队任务计作已完成。

首轮离线规则试验仍保存在原来的 `build/summary.json`、`build/gallery.html` 和 [RESULTS.md](RESULTS.md)，不会把模型输出与 882 个离线条件混成一个实验。

## 启动、查看与恢复

在本工作目录运行：

```bash
tmux attach -t analogy-model
cat build/codex_batch/status.json
tail -f build/codex_batch/run.log
```

当前队列最多运行 8 小时、每个任务最多尝试 2 次、每次最多 15 分钟、单次队列最多 190 次实际模型调用。限流会有限等待；达到运行预算时保留检查点。它会消耗当前 Codex 登录账户的可用额度，不会无限循环。

已完成项按输入、图片、模型配置和输出结构摘要复用。重启继续剩余任务：

```bash
tmux respawn-pane -k -t analogy-model 'bash source/run-codex-background.sh --max-hours 8'
```

恢复命令应在原队列已经停止时使用；脚本另有文件锁，防止同一个目录同时跑两份队列。

要在当前调用结束后停止队列：

```bash
touch build/codex_batch/STOP
```

恢复前删除自己创建的 STOP 文件。正常完成后会标记 completed 并退出，tmux 留存已结束会话以便查收。

关闭聊天窗口或个人电脑不影响仍在线的服务器上的 tmux；运行任务的服务器关机或环境被回收会中断运行，已保存的项目可以恢复。

## 调用边界

每次 Codex 调用使用只读沙箱，禁用 shell、应用连接和多代理工具，并要求只返回指定 JSON。实验控制器写文件和绘图，不执行模型生成的代码。输入仅包含已下载的公开参考图片、署名和合成实验数据。

独立图像理解、数值输出和设计适配的真实结果，以各任务的 result.json、checks.json 和 meta.json 为准。计划数与配置本身不构成实验结论。
