# 07 使用当前会话模型进行测试

当前会话提供了可以显式请求 `codex/gpt-6.1-sol` 的模型子任务工具。本机 Codex CLI 没有登录不影响这个会话通道。它与 Python 可直接调用的 HTTP API 是两种不同入口。

本轮使用文件桥接：Python 导出真实阶段请求，指定模型的工作上下文读取请求并写回 JSON，Python 再校验、继续编排、渲染和统计。响应由模型实际生成，测试代码不提供预设答案。

## 文件约定

- 配置：`config.sol.toml`。
- 交换目录：`runs/sol-bridge/requests/`、`responses/`，请求与响应通过内容哈希配对。
- 每个请求包含任务提示词、数据、输出 Schema、模型名和应写入的响应路径。
- `pending.json` 列出尚未完成的推理请求。
- 模型任务按阶段分派；生成、盲读、回译判断使用不同上下文。盲读输入只有指标名和画面描述，不提供生成器的映射表或条件标签。
- 结构库：`runs/sol-library/`；实验：`runs/pilot-sol/`。上一轮小模型产物不覆盖。

## 编排命令

```bash
.venv/bin/python scripts/session-experiment.py library
.venv/bin/python scripts/session-experiment.py pending
.venv/bin/python scripts/session-experiment.py online
```

这些命令负责导出请求、读取已经返回的结果和推进流程，**命令本身不会自行调用聊天会话**。在具备当前模型工具的会话中，由助手按 `pending.json` 分派指定模型处理；独立终端无人值守仍需要 HTTP 模型服务或单独配置可用的 CLI 登录。

分派时，每个工作上下文只读取分配给它的请求，不读取其他方法的候选、旧实验报告或未授权的文件。每个响应都用 Pydantic 与 JSON Schema 校验，不能把待推理状态算作生成失败。

## 结果边界

- 工具能指定请求的模型名，但没有暴露 API 的温度、随机种子、token 用量和账单信息，报告不虚构这些数值。
- 配置中的种子仍用于本地条件顺序和标识；不能声称控制了会话模型的采样随机数。
- 一个工作上下文可能处理同阶段多个记录；这是分阶段批处理，和上一轮逐次 HTTP 推理不是严格等同的实验环境。
- `model_calls` 在这个后端表示被消费的逻辑响应记录数，不能当作计费次数或成本。
- 使用同一个模型的不同上下文有助于隔离答案，但不能消除共同偏差。数值图形通过不代表隐喻在人类用户中可读，更不代表公开查新通过。

## v3 变化

- 候选必须给出 `scene`（布局 + 部件），渲染器按布局组合完整场景；`glyph` 任务一次返回所有部件。
- `config.sol.toml` 开启 `vision = true`、`decode_input = "image"`：盲读请求带 `images` 字段，图片复制到 `runs/sol-bridge/images/`，执行者必须实际查看图片。
- transfer 新增 `adapt` 任务；新增 G5 过程检查；报告附 `calibration.csv`。
- 运行：`.venv/bin/python scripts/session-experiment.py online --out runs/pilot-sol-v3`。执行步骤见 [08 执行方案](08-gpt-execution-plan.md)。
- 旧运行目录（`runs/pilot-sol`）的候选没有 `scene`，不能用 `scripts/rebuild-renderings.py` 重建。
