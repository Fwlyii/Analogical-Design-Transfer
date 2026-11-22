# 03 离线建库（L1–L3）

命令：`analogy build-library [--exemplars data/exemplars] [--out library] [--review]`

目标：把示例转成**不含表面意象**的关系结构，存进 `library/structures/`。建库与具体需求无关，只需运行一次；新增示例后再运行，只会处理新增的部分。

```mermaid
flowchart LR
    A["L0 自动找示例（可选）"] -.-> E2["data/exemplars-auto/accepted/"]
    E2 --> L1
    E["data/exemplars/*.json"] --> L1["L1 校验合并"] --> L2["L2 采样 5 次 → 共识"]
    L2 -->|一致性 ≥ 0.7| L3["L3 抽象 → 泄漏检查"]
    L2 -->|一致性 < 0.7| NR["needs-review/"]
    L3 -->|通过| M["合并去重"] --> S["structures/"]
    L3 -->|重写 3 次仍失败| RJ["rejected-structures/"]
```

## L1 示例采集

**输入**：`data/exemplars/*.json`（手工示例）和 `data/exemplars-auto/accepted/*.json`（L0 自动示例，见 09），每个文件一个 `Exemplar`。

**步骤**：

1. 逐个读取并用 `Exemplar` 模型校验。校验失败的文件记入 `build-log.md` 后跳过。
2. 检查 `exemplar_id` 是否唯一，以及是否与文件名一致。
3. 写入 `library/exemplars.json`，内容为按 `exemplar_id` 排序的列表。

**示例写作要求**（写给整理示例的人）：

- `description` 写 2–4 句话：画面里有什么、怎么变化、想表达什么。
- 不需要附图。只要能写清楚变化方式，通用设计惯例也可以作为示例。
- 首批目标是 30 个示例，并尽量覆盖不同的关系类型。下面是一些可以选用的主题（已提供的种子示例标了 ✓）：

| 关系类型 | 可选示例主题 |
| --- | --- |
| 不可逆耗尽 | 蒲公英 → 时间 ✓；蜡烛燃烧 → 时间；冰块融化 → 流逝；落叶 → 季节流逝；燃香 → 计时 |
| 单调增减 | 温度计 → 热度；电池 → 电量；信号格 → 强度；气球充气 → 增长；火焰大小 → 热度 |
| 分层累积 | 年轮 → 历史 ✓；积木塔 → 累积；阶梯 → 进步；珠串 → 打卡天数；书本叠高 → 阅读量 |
| 周期循环 | 月相 → 周期进度；潮汐 → 周期；钟摆 → 节奏 |
| 阈值突变 | 交通灯 → 状态；水壶鸣笛 → 临界；体温计变红 → 超限 |
| 部分-整体 | 拼图 → 完成度；水杯水位 → 完成度；饼图切片 → 占比 |
| 守恒转移 | 沙漏 → 倒计时 ✓；天平 → 平衡；算盘珠拨动 → 计数转移 |

## L2 结构提取

**输入**：`library/exemplars.json`。**输出**：`library/mms/<exemplar_id>.json`。

**步骤**（每个示例）：

1. **采样**：用模板 `l2_extract`（角色 `extractor`）独立调用 `extraction_samples` 次（默认 5 次），`sample_index` 分别取 0..4。原始结果写入 `mms-samples/<exemplar_id>/<k>.json`。
2. **字段校验**：`source_domain` 必须是 taxonomy 中存在的子领域编号；`relation_type` 和 `channel` 必须在词表中。不合格的样本丢弃，不计入后续投票。
3. **关系聚类**：把所有有效样本的关系放在一起聚类。两条关系属于同一类，需要同时满足：
   - `relation_type` 相同；
   - `channel` 相同；
   - `target_attribute` 的嵌入余弦相似度 ≥ 0.8。
4. **共识**：在 ≥ `consensus_min_votes`（默认 3）个样本中出现的类，构成共识关系集合 C。每一类取出现次数最多的那条表述作为代表；次数相同时取最短的一条。
5. **一致性**：对每个样本计算 `Jaccard(该样本覆盖的类, C)`，再取平均，得到 `extraction_consistency`。C 为空时，一致性记为 0。
6. **其他字段**：
   - `target`：取出现次数最多的值；
   - `source_surface`：取所有样本的并集，再去重；
   - `source_domain`：投票取多数，平票时取第一个样本的值；
   - `affect`、`cultural_assumptions`：取并集；
   - `why_it_works`：取第一个有效样本的值。
7. **分流**：一致性 ≥ `extraction_consistency_min`（默认 0.7）时写入 `mms/`，否则写入 `needs-review/`。用 `examples/mms-dandelion-time.json` 的格式输出，并用 `schemas/metaphor-mapping.schema.json` 校验。

**人工处理**：`needs-review/` 中的文件可以人工修改后移到 `mms/`，下次建库时会被直接采用。

## L3 去表面抽象

**输入**：`library/mms/*.json`。**输出**：`library/structures/<structure_id>.json`。

### 步骤 1：生成禁用词表

用模板 `l3_forbidden_terms`（角色 `judge`）列出 `source_surface` 中每个词的同义词、别称、英文名和上位词，结果写入 `forbidden-terms/<exemplar_id>.json`。

最终禁用词集合 F 包括：`source_surface` 中的词、上面生成的所有词，以及 `source_domain` 的顶层和子领域中文名（例如“植物”“花草”）。

### 步骤 2：抽象与泄漏检查（最多 `abstract_max_attempts` 次，默认 3 次）

```text
feedback = ""
for attempt in 1..3:
    draft = LLM(l3_abstract, mms, forbidden_terms=F, feedback)            # 角色 judge
    hits = lexical_check(draft.abstract_description + 所有 role 文本, F)
    if hits:
        feedback = f"出现了禁用词：{hits}"
        continue
    guesses = LLM(l3_reverse_guess, draft.abstract_description)          # 角色 decoder，返回 5 个猜测
    guessed = [g for g in guesses if matches_any(g, F)]
    if guessed:
        feedback = f"另一个模型根据你的描述猜出了：{guessed}，请进一步抽象"
        continue
    return draft + leak_check(passed=True)
写入 rejected-structures/<exemplar_id>.json，记录所有尝试和失败原因
```

**`lexical_check`**：先对文本和禁用词做规范化（小写化、去掉空白和标点、全角转半角），再做子串匹配，返回命中的禁用词。为减少误伤，单个汉字的禁用词不参与匹配。

**`matches_any(g, F)`**：规范化后与 F 中的任意词完全相等，或者 g 包含 F 中的某个词，或者嵌入余弦相似度 ≥ 0.85。

这两个函数放在 `library/leak.py`，S3 会复用。

### 步骤 3：填写结构字段

- `structure_id`：由 LLM 在 `l3_abstract` 中给出英文短语，代码负责规范化为 `structure-<小写连字符>`。如果与已有编号冲突但不属于同一结构，加后缀 `-2`、`-3`……
- `fits_attributes`：汇总各条关系对应的 `relation-types.json` 中的 `typical_attributes`，再加上 LLM 给出的适合表达的属性。
- `source_exemplars`：`[exemplar_id]`。
- `excluded_domains`：`[source_domain 的顶层编号]`。

### 步骤 4：合并去重

满足以下两个条件时，把新结构视为与已有结构相同：

1. 两者关系的 `(relation_type, channel)` 多重集合完全相同；
2. `abstract_description` 的嵌入余弦相似度 ≥ `merge_cos`（默认 0.85）。

合并时，把 `source_exemplars` 和 `excluded_domains` 取并集，保留原有的 `abstract_description`。

最后用 `schemas/relation-structure.schema.json` 校验，并更新 `library/index.json`。

## 建库摘要与人工确认点 H1

`build-log.md` 应包含：示例总数（分别列出手工示例和自动示例的数量及 L2 通过率）、L2 通过数和待人工确认数、L3 通过数和被拒数、合并后的结构数，以及每种关系类型对应的结构数。

如果使用了 `--review`，建库结束后会在终端列出每个结构的 `abstract_description`，并询问“是否接受全部结构？[Y/n]”。选 n 时，只列出编号，由人工把不要的文件移到 `rejected-structures/`。不加 `--review` 时，跳过这一步。

## 验收标准

- 用 3 个种子示例和 FakeLLM 运行：`structures/` 中至少生成 2 个结构，且全部通过 schema 校验。
- 再次运行时，不产生任何新的 LLM 调用（全部命中缓存或跳过已有文件）。
- 人为把“蒲公英”写进一份 FakeLLM 的 `l3_abstract` 回复：词汇层泄漏检查应当拦截，并触发重写。
