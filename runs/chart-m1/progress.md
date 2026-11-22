# M-1 最小链路进度

## 2026-11-18

- 数据：`data/chart-briefs/b-plastic`（OWID 全球塑料年产量，8 个时间点）与 `b-food`（Poore & Nemecek 2018，6 种食物的每千克排放）。原始下载保存在 `data/chart-sources/`。
- 模式卡：`library/chart-patterns/` 中手写 3 张（叠加、替换、融合 F1），不对应任何真实作品。
- 代码：`src/chartmeta/`；测试 `tests/test_chartmeta.py`（11 个）。全量 `pytest -q`：78 passed。
- 冻结：`runs/chart-m1/freeze.json` 记录 24 个文件的 SHA-256。
- 占位图试跑：`runs/chart-m1-dryrun/contact.png`。根据试跑结果，在冻结前修了版面：叠加区上移，单位与图例分行，crop 物件加高。

### 生图后端探测（阻塞项）

| 途径 | 结果 |
|---|---|
| `codex/gpt-6.1-sol` 子任务内置 `image_gen` | 不可用（子任务报告没有该工具） |
| `agy-cli/gemini-4-hydrogen` 子任务 | 不可用（只有看图工具） |
| OpenAI Images API（`OPENAI_API_KEY`） | 环境中没有密钥 |

因此生图任务只导出到 `runs/chart-m1/image-jobs/`，需要用户提供可用的生图途径后才能继续 C3 之后的步骤。

### 文字阶段（已完成）

- 6 个 transfer + 6 个 screen，共 12 个 `gpt-6.1-sol` 回答，每个回答使用独立的新上下文。
- 选择结果：5 个单元有合格方案；`b-food-fusion` 三个方案都没通过筛选（两个被判不满足约束，一个被判为套路），按规则强制取分数最高的 0 号方案，标记 `forced_selection: true`。
- 已知瑕疵：`b-plastic-replacement` 方案自述“2 袋到 460 袋”，实际代码按每个物件 = 40 百万吨堆叠（2019 年约 11.5 个），以图例为准。
- 生图任务清单：`runs/chart-m1/image-jobs/README.md`。
