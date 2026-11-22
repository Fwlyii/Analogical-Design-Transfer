# 08 命令行、测试与里程碑

## 1. 命令行（`src/analogy/cli.py`）

所有命令都支持 `--config <path>`（默认依次查找 `./config.toml`、`./config.example.toml`）、`--fake-llm`（等同于把 `llm.fake` 设为 true）和 `--no-cache`。

| 命令 | 作用 | 主要参数 |
| --- | --- | --- |
| `analogy find-exemplars` | 自动找示例 L0（见 09） | `--max-new 50`、`--relation-types <id,...>`、`--review` |
| `analogy build-library` | 离线建库 L1–L3 | `--exemplars data/exemplars`、`--out library`、`--review` |
| `analogy run` | 在线生成 S1–S7 | `--brief "<需求>"` 或 `--brief-file <json>`（二选一）、`--auto`、`--run-id <id>`、`--library library` |
| `analogy resume` | 从断点继续运行 | `<run_dir>` |
| `analogy gate-check` | 对单个候选单独执行闸门，用于调试 | `<candidate.json>`、`--run <run_dir>` |
| `analogy render-preview` | 对单个候选单独渲染，用于调试 | `<candidate.json>`、`--levels 5`、`--out <dir>` |
| `analogy calibrate` | 阈值校准 | `--labels data/calibration/pairs.jsonl` |
| `analogy baseline` | 运行对比方法 | `--method b1\|b2\|b3`、`--brief-file <json>`、`--n 20` |
| `analogy report` | 汇总评估指标 | `--runs runs/`、`--out reports/<日期>.md` |

**退出码**：0 表示成功（至少产出 1 张卡片，或建库成功）；2 表示正常结束但没有结果（near-miss，或建库后结构数为 0）；3 表示预算耗尽；1 表示程序错误或配置错误。

**终端输出**：每个阶段开始和结束时各打印一行，格式如 `[S4] 54 个候选 → 通过 7（G1 失败 3，G2 失败 18，G3 失败 22，G4 失败 4）`。结束时打印运行目录和 `s7-cards/index.md` 的路径。

## 2. 对比方法与消融（M5）

对比方法的产物放在 `runs/<run_id>-<method>/`，输出 `candidates/*.json`，格式与 S3 相同，以便用同一套 G1–G4、S5 和 S6 来评估：

| 方法 | 实现方式 |
| --- | --- |
| B1 直接生成 | 只给简报，提示词为“为该指标设计 n 个视觉隐喻”，并要求按候选格式输出 |
| B2 单次类比提示 | 在一次调用中给出来源示例的描述，要求模型自己抽象并迁移；不执行泄漏检查、闸门回路和失败记忆 |
| B3 检索后改编 | 用嵌入检索与指标最相近的 3 个示例，直接给出示例描述，要求“改编成适合本指标的设计” |

消融实验通过 `[ablation]` 配置开关实现，各开关的含义见 02 第 5 节。`analogy report` 统计 docs/04 中列出的所有指标，并为每个方法或消融设置输出一张表。

## 3. 测试计划（`tests/`）

### FakeLLM

- 按模板名读取 `tests/fixtures/llm/<模板名>/` 下的 JSON 文件，按 `sample_index` 取第 `sample_index % 文件数` 个文件作为回复。
- 可以在测试中用 `fake.queue(template, reply)` 临时注入回复，用于构造异常情况。
- FakeLLM 同样计入预算，并写入 `calls.jsonl`。

### 其他 Fake 实现

- **FakeEmbedder**：使用 `char_ngram` 实现（字符 2–3 gram 的 TF-IDF，L2 归一化）。测试中可以通过注入字典强制指定某些文本的相似度。
- **FakeSearch**：从 `tests/fixtures/search/<sha256(query)>.json` 中读取结果；没有对应文件时返回空列表。
- **FakeImageSearch**：从 `tests/fixtures/imagesearch/<sha256(query)>.json` 中读取 `ImageHit` 列表，`thumb_url` 指向 `tests/fixtures/images/` 中的小图（测试时生成的几何图形 PNG，不使用真实作品）。

### 单元测试（`tests/unit/`）

| 模块 | 必须覆盖的情况 |
| --- | --- |
| `vocab`、`taxonomy` | 词表与 schema 枚举一致；`neighbors` 补成对称；`domain_distance` 返回 0、1、2 三种情况 |
| `llm` | JSON 解析失败时重试；超过重试次数后返回 `llm_invalid`；缓存命中时不调用接口；预算超出时抛出 `BudgetExceeded` |
| `library/extract` | 关系聚类、共识投票、一致性计算；一致性不足时进入 `needs-review/` |
| `library/leak` | 规范化处理；单字禁用词被忽略；反猜命中 |
| `library/abstract` | 重写 3 次后被拒；合并去重 |
| `online/match` | coverage 和 score 计算；排除不可渲染的结构；active 为空时以退出码 2 结束 |
| `online/generate` | 6 项校验各有正反两个用例；去重；编号格式；失败记忆写入提示词 |
| `online/gates` | 见 05 验收标准 |
| `online/render` | 见 06 验收标准 |
| `online/review` | Elo 结果可复现；`fatal_issue` 导致淘汰；预算不足时减少比较数量 |
| `online/cards` | 卡片中的数值与各阶段 JSON 一致；near-miss 的排序规则 |
| `state` | 原子写入；`resume` 从正确的阶段继续 |
| `library/find_exemplars` | 见 09 验收标准 |

### 集成测试（`tests/integration/`）

1. **建库**：用 3 个种子示例和 FakeLLM 运行 `build-library`，`library/structures/` 中至少有 2 个文件，且全部通过 schema 校验。
2. **端到端**：用 FakeLLM、FakeEmbedder、FakeSearch 运行 `run --brief-file examples/brief-remaining-time.json --auto`，退出码为 0，`s7-cards/` 中至少有 1 张卡片。
3. **无结果**：构造全部候选在 G2 失败的情形，退出码为 2，并生成 `near-miss.md`。
4. **断点续跑**：在 S4 之后人为抛出异常，再执行 `resume`，最终结果与一次跑完的结果相同。
5. **预算**：把 `max_llm_calls` 设得很小，退出码为 3，并且已经产出的 ready 候选会生成卡片。

所有测试都必须在断网时通过：`pytest -q` 运行时不访问网络。

## 4. 里程碑与验收清单

### M0 基础设施

- [ ] `pyproject.toml` 和 `config.example.toml`；`analogy --help` 能正常运行。
- [ ] `models.py` 实现 02 第 2 节中的所有模型，并通过 schema 一致性测试：`examples/` 中的 3 个文件能用对应的模型和 schema 校验通过。
- [ ] `llm.py`（包括 OpenAI 兼容实现、FakeLLM、缓存、重试、预算）、`embed.py`、`search.py`（包括 none 实现）。
- [ ] `paths.py`、`state.py`（原子写入）、`calls.jsonl` 日志。

### M1 离线建库

- [ ] L1–L3 全部实现；`prompts/` 中有 `l2_extract`、`l3_forbidden_terms`、`l3_abstract`、`l3_reverse_guess` 四个模板。
- [ ] 补齐 30 个示例（由用户或协作者整理，见 03 中的主题表）。
- [ ] 用真实模型建库：L2 通过率 ≥ 70%，最终结构数 ≥ 15，生成 `build-log.md`。
- [ ] 再次运行时没有新的模型调用。

### M2 纯文字闭环

- [ ] 编排器、S1–S4（G1–G3）、失败记忆、文字版卡片（不含 S5 小节）。
- [ ] 用真实模型运行 `examples/brief-remaining-time.json`，产出至少 1 张卡片。
- [ ] 卡片中的每个数值都能在对应的 JSON 文件中找到。

### M3 渲染

- [ ] 实现 `count` 和 `length` 两个模板、SVG 清理和全部像素测试；`area` 和 `position` 可以放到 M4。
- [ ] `render-preview` 能输出各档的 SVG 和 `preview.png`。
- [ ] 编排器中的 ready 判定改为 `rendered`。

### M4 查新与评审

- [ ] G4（至少接入 Semantic Scholar；网页检索服务待用户确定）、S6、完整卡片、near-miss 报告。
- [ ] 补齐 `area` 和 `position` 模板。
- [ ] 完成 `calibrate`；用户标注 20–30 条样本后得到阈值，并写入配置。

### M5 评估

- [ ] 实现 B1–B3 和 4 个消融开关。
- [ ] 准备 10–15 个不同指标的测试简报，放在 `data/briefs/`。
- [ ] `analogy report` 生成评估报告；人工评审的材料（打乱顺序、匿名化的卡片）输出到 `reports/human-eval/`。

### M6 自动找示例（可选扩展）

- [ ] `imagesearch.py`：Wikimedia Commons 实现（带 User-Agent 和请求间隔）、FakeImageSearch；Openverse 和 web_image 按需实现。
- [ ] `vision` 角色可以发送图片；缓存中只保存文字输出。
- [ ] L0.1–L0.6 全部实现，`prompts/` 中有 `l0_queries`、`l0_screen`、`l0_describe` 三个模板。
- [ ] 通过 09 中的全部验收标准，尤其是“磁盘上没有残留图片”。
- [ ] 用真实 API 运行一次 `find-exemplars --max-new 20 --review`，人工确认后重新建库，`build-log.md` 中分别列出手工示例和自动示例的通过率。
- [ ] （可选）开启 `store_visual_embedding`，S5 的 `visual_distance` 测试能够生效。
