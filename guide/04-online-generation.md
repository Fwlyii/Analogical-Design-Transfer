# 04 在线生成：编排器与 S1–S3

命令：`analogy run --brief "<一句需求>" [--auto]`，也可以用 `--brief-file <brief.json>` 直接提供简报。

## 1. 编排器主循环（`online/orchestrator.py`）

```text
run_dir = 创建运行目录（或在 resume 时打开已有目录）
state = load_or_init_state(run_dir)
try:
    if "s1-brief" not in done: S1(); mark_done
    if "s2-match" not in done: S2(); mark_done
    state.active, state.reserve = matches.active, matches.reserve
    while state.round <= max_rounds:
        new = S3(state.active, state.round)                 # 生成、校验、去重
        gate(new)                                           # S4，见 05
        passed_this_round = [c for c in new if c.status == "gate_passed"]
        render(passed_this_round)                           # S5，见 06；里程碑 M2 时跳过
        update_fail_streak_and_swap(state, new)             # 见下文
        if count(status == ready) >= 2 * target_cards: break
        if not state.active: break                          # 没有可用结构
        state.round += 1
    if count(ready) > 0:
        S6(); S7(); state.status = "done"
    else:
        near_miss_report(); state.status = "no_result"
except BudgetExceeded:
    用已有的 ready 候选执行 S6、S7（S6 也超出预算时只执行 S7，并按 mean_score 排序）
    state.status = "budget_exceeded"
```

- **ready**：M2 阶段指 `gate_passed`；M3 起指 `rendered`（通过了 S5 测试）。
- **结构轮换**：如果某个结构在本轮没有任何候选达到 ready，`fail_streak[该结构] += 1`，否则清零。`fail_streak` 达到 `swap_after_empty_rounds`（默认 2）时，把该结构移出 active，并从 reserve 中按顺序补入一个；reserve 为空时不再补充。
- **断点续跑**：每完成一个阶段、每完成一轮，都写一次 `state.json`。`analogy resume <run_dir>` 从 `current_stage` 继续执行；各阶段按条目保持幂等（见 guide/README 规则 5）。
- **人工确认点 H2**：不加 `--auto` 时，S6 结束后在终端显示排名，让用户输入要保留的编号（如 `1,3`），再执行 S7。加 `--auto` 时，直接取前 `target_cards` 个。

## 2. S1 设计简报（`online/brief.py`）

**输入**：一句需求（`--brief`）或简报文件（`--brief-file`）。
**输出**：`s1-brief/request.txt`、`s1-brief/brief.json`。

1. 使用 `--brief-file` 时，直接用 `Brief` 模型和 `schemas/design-brief.schema.json` 校验后复制，跳过第 2 步。
2. 否则调用模板 `s1_brief`（角色 `judge`），把需求扩写成完整的 `Brief`：
   - 需求中没有说明档位数时，`levels` 默认为 5；
   - `forbidden` 必须列出该指标最常见的 3–6 个俗套意象（例如表示时间时的时钟、沙漏、进度条），用来逼出新意象；
   - `brief_id` 由英文小写字母和连字符组成，长度不超过 40 个字符。
3. 校验 `value_range.min < value_range.max`。

## 3. S2 结构匹配（`online/match.py`）

**输入**：`brief.json`、`library/structures/*.json`。**输出**：`s2-match/matches.json`。

1. 调用 `s2_attribute_map`（角色 `judge`），把 `brief.attributes` 映射为 `required_relations`。每一项包含关系类型、权重（主要 1.0，次要 0.5）和理由。关系类型只能从词表中选；`external_cause` 和 `other` 不能作为主要关系。
2. 对每个结构计算：

```text
types(s)  = 结构 s 中所有关系的 relation_type 集合
coverage  = Σ{w | r ∈ required, r.type ∈ types(s)} / Σ{w | r ∈ required}
renderable(s) = 存在一条关系：encodes_value = true，且 channel 可渲染
score     = coverage + 0.05 × min(len(s.source_exemplars), 3)
```

3. 排除 `renderable(s) = false` 的结构，以及 `coverage < min_coverage`（默认 0.5）的结构。
4. 按 `score` 降序排列，排名相同时按 `structure_id` 字母序。前 `top_k`（默认 3）个作为 active，之后的 `reserve_k`（默认 3）个作为 reserve。
5. 如果 active 为空：写入 `matches.json`（`active` 为空），生成 near-miss 报告说明“结构库中没有匹配的结构”，以退出码 2 结束。

## 4. S3 候选生成（`online/generate.py`）

**输入**：active 结构、`brief.json`、`memory.jsonl`。**输出**：`s3-generate/candidates/<candidate_id>.json`。

### 4.1 每个结构每轮的生成流程

```text
n = candidates_per_structure                  # 默认 20
for band in ["near", "far"]:                  # 每档各一半
    allowed = 与该结构所有 excluded_domains 的距离都等于 band 对应值的顶层领域
              （near：距离 1；far：距离 2），再去掉 brief.forbidden 中提到的领域
    若 allowed 为空，把这一档的名额并入另一档
    分批调用 s3_generate（角色 generator），每批 batch_size 个（默认 10）
```

`domain_distance` 对多个 excluded_domains 取**最小值**。例如结构排除了 `plant`，`food` 与 `plant` 相邻，距离为 1，属于 near；`machine` 与 `plant` 不相邻，距离为 2，属于 far。

提示词中要提供：结构的 `abstract_description` 和关系列表（**不提供**来源示例和源意象）、简报、本档允许的子领域列表、`brief.forbidden`、失败记忆摘要（见第 5 节）、可渲染通道列表。

### 4.2 逐个候选校验

按顺序检查，任意一项不通过，就把候选标记为 `invalid`，并在 `failures` 中写明原因（`stage` 记为 `S3/validate`）：

| 检查 | 规则 |
| --- | --- |
| 模型校验 | 能通过 `Candidate` 模型校验（`candidate_id`、`status` 等字段由代码填写，不由 LLM 生成） |
| 领域 | `domain` 是有效子领域，其顶层属于本档的 allowed |
| 映射完整 | 结构中的每条关系在 `mapping` 中都恰好有一项对应（按 `role` 匹配）；只有 `encodes_value = false` 的关系允许 `omitted = true` |
| 主编码 | `primary_encoding.channel` 可渲染，且与结构中某条 `encodes_value = true` 的关系的 channel 一致 |
| 禁用意象 | `imagery` 不与 `brief.forbidden` 中的任何一项匹配（使用 `leak.matches_any`） |
| 描述不泄露含义 | `visual_description` 不包含指标名，也不包含“表示 / 代表 / 象征 / 对应 / 意味 / 说明”等解释含义的词 |

最后一项如果不通过，不直接判为 invalid，而是调用 `s3_rewrite_description` 重写一次，重写后再检查一次。

### 4.3 去重

把 `imagery + "：" + visual_description` 转为嵌入。如果与本次运行中**任意已有候选**（包括失败的候选）的余弦相似度 ≥ `dedupe_cos`（默认 0.85），就标记为 `duplicate`，不进入闸门。

### 4.4 编号

`candidate_id = cand-r{round}-{结构在 active 中的序号:02d}-{本结构本轮的序号:03d}`。例如 `cand-r1-01-007`。只有通过校验的候选才写文件；`invalid` 和 `duplicate` 的候选也要写文件，以便统计和复查。

## 5. 失败记忆（`memory.jsonl`）

候选在以下任一环节失败时，追加一行记录：S3 校验、G1–G4、S5 测试、S6 中被判为 `fatal_issue`。

```json
{"round": 1, "candidate_id": "cand-r1-01-003", "structure_id": "structure-discrete-depletion", "imagery": "沙漏", "domain": "household.container", "stage": "S4/G1", "reason": "示例库中已有“沙漏表示倒计时”"}
```

**生成提示词中的用法**：

- 选出同一结构最近的 `memory_in_prompt`（默认 30）条记录，按 `stage` 分组，整理成“不要再生成：意象（原因）”的列表。
- 把 G3 失败记录中的 reason 单独汇总为一句写作提醒，例如“上一轮的设计让人看不出哪个元素在表示数值”。
- 消融开关 `disable_failure_memory = true` 时，不在提示词中加入失败记忆，但仍然写入文件。

**跨运行的先例记忆**：G4 判为 `prior_found` 的（目标，意象）组合，除了写入 `memory.jsonl`，还要追加到 `library/prior-art-memory.jsonl`，供以后所有运行的 G1 使用。

## 6. 验收标准

- 使用 FakeLLM 运行 `analogy run --brief-file examples/brief-remaining-time.json --auto`，`s3-generate/candidates/` 中能生成候选文件，且 `invalid` 和 `duplicate` 都有对应的单元测试覆盖。
- 运行中途用 Ctrl-C 中断后执行 `analogy resume`，不会重复生成已经存在的候选。
- 构造一个连续两轮都没有候选通过的结构：编排器会把它换成 reserve 中的下一个结构。
