# 08 v3 执行方案（交给会话模型执行）

你是本轮实验的执行者。目标：用 `codex/gpt-6.1-sol` 跑完 v3 流水线，得到真实结果和报告，**不改动实验代码去迁就结果**。

## 0. v3 相对上一轮的变化（只需理解，不要修改）

| 问题（上一轮） | v3 做法 | 代码位置 |
|---|---|---|
| 渲染只复制单个物件，画不出“容器/外力/转移” | 候选必须给出 `scene`：7 种布局 + 部件槽位（unit/container/agent/core/layer/marker） | `src/analogy/models.py`、`src/analogy/render.py` |
| 关系与画面脱节（守恒却画成单组） | G1 检查关系类型是否能由所选布局画出；`external_cause` 必须有 agent | `src/analogy/gates.py` |
| 盲读只看文字描述 | `decode_input="image"`：盲读者只看渲染出的帧序列图 `preview.png` | `prompts/decode_visual.txt` |
| 骨架照搬，不管目标是否成立 | transfer 生成前先做“目标适配” `adapt`：逐条决定保留/舍弃并改写角色名，检查来源物件泄漏 | `pipeline.adapt_structure` |
| “不可逆/分层”无从检查 | G5 过程检查：相邻帧是否嵌套（单元离开不换位置、旧层保留） | `gates.process_checks` |
| 叙事关系和数值关系混算 | 盲读拆为数值关系还原、叙事关系还原两项分别统计 | `gates.blind_check` |
| 自动判分无人校准 | 报告附 `calibration.csv`，留空人工列 | `pipeline.write_calibration` |

## 1. 准备

```bash
cd /home/wenli/science/Analogy-Based
.venv/bin/python -m pytest -q          # 必须全部通过，否则停止并报告
grep -n "vision\|decode_input" config.sol.toml   # 应为 vision = true, decode_input = "image"
```

输出目录固定为 `runs/pilot-sol-v3`。**不要**删除或覆盖 `runs/pilot-sol`、`runs/sol-library`、`runs/sol-bridge/responses` 中已有文件。

## 2. 主循环

重复以下步骤，直到 `pending.json` 为空且命令输出不再新增请求：

```bash
.venv/bin/python scripts/session-experiment.py online --out runs/pilot-sol-v3
```

1. 读取 `runs/sol-bridge/pending.json`。
2. 按 `task` 分组，每组分派给**独立的子任务上下文**（模型 `codex/gpt-6.1-sol`）。每个子任务只拿到它负责的请求文件路径。
3. 子任务的工作方式：
   - 打开请求 JSON，按 `messages` 里的系统提示和用户数据作答；
   - 若 `images` 非空，**必须用看图工具实际查看每张图片**再作答；看不到图就写 `{"element":"无法确定",...,"confidence":0}`，不得根据文件名或其他文件猜测；
   - 输出严格符合 `output_schema` 的 JSON，写入 `output_path`；
   - 不读取其他请求、`runs/` 下其他文件、`evaluated/`、旧报告、源代码。
4. 回到第 1 步。

各任务的隔离要求：

| task | 能看到的 | 禁止看到的 |
|---|---|---|
| `match` `adapt` `generate` | 请求本身 | 其他方法的候选、旧结果 |
| `glyph` | 请求本身（部件描述） | 映射表、评分 |
| `decode_visual` | 指标名 + 帧序列图 | 候选文本、映射表、方法名、其他候选的图 |
| `recovery` | 请求本身 | 生成器的推理过程 |

同一个上下文不要既生成又盲读同一候选。`decode_visual` 最好每个请求一个新上下文。

## 3. 异常处理

- 响应校验失败（`InvalidOutput`）：保留失败记录，不要手改响应让它通过；该候选会被记为失败，这是结果的一部分。
- 某请求反复无法作答：写入 `runs/pilot-sol-v3/blocked.md` 说明原因，继续其他请求。
- 若命令报 `Existing experiment has different inputs`：说明配置被改过，停止并报告，不要换目录重跑来掩盖。
- 不要修改 `src/`、`prompts/`、`config.*.toml`、`tests/`。发现代码缺陷时记录到 `runs/pilot-sol-v3/issues.md`（复现步骤 + 现象），停止相关部分。

## 4. 产出检查

完成后确认存在：`runs/pilot-sol-v3/report.md`、`metrics.json`、`gallery.html`、`calibration.csv`，以及每个候选的 `s5-render/<id>/preview.png`。

逐个打开 `preview.png`（全部候选，含失败项），在 `runs/pilot-sol-v3/visual-audit.md` 记录：

- 画面是否与 `visual_description` 一致；
- 布局部件是否画对（容器是否空心、外力是否出现、守恒是否两组互补）；
- 48px 下能否辨认；
- 是否出现来源范例的物件（如蒲公英、沙漏、台阶、年轮）。

这是执行者的观察记录，不要改写自动评分。

## 5. 报告

写 `reports/2026-11-XX-sol-v3.md`，包含：

1. 三种方法（direct / reference / transfer）的指标表（直接引用 `report.md`）。
2. 与上一轮 `reports/2026-11-16-sol-pilot.md` 的对照：哪些问题被修复、哪些仍在。
3. transfer 中 `adapt` 的情况：每个结构保留/舍弃了哪些关系，是否有 `adaptation_errors`。
4. 各布局被选用的次数、各自的通过率。
5. 2–3 个最好和最差的候选，附图与原因。
6. 局限：样本量、同模型生成与评判、模型看图不等于真人、未做公开查新。不得声称“原创”或“优于”，除非有数据支撑并给出置信区间。

## 6. 完成标准

- 测试全部通过；`pending.json` 为空；
- 第 4 节的文件齐全，`visual-audit.md` 覆盖所有候选；
- 报告中的每个数字都能在 `metrics.json` 或运行目录中找到来源。

完成后在对话中给出：报告路径、三种方法的关键数字、最主要的 3 条发现、仍存在的问题。
