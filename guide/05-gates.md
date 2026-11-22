# 05 闸门 S4（G1–G4）与阈值校准

实现位置：`online/gates.py`。每个候选按 G1 → G2 → G3 → G4 的顺序执行，**任意一道不通过就停止**，后面的闸门记为 `skipped = true`。

**输出**：`s4-gate/<candidate_id>.json`（GateReport）；全部候选处理完后，更新汇总文件 `s4-gate/gate-report.json`。

**状态与记忆**：通过全部闸门 → `gate_passed`；任意一道失败 → `gate_failed`，在 `failures` 中追加 `S4/G<n>`，并写入失败记忆。

## G1 示例库查重（本地，无模型调用）

目的：拦截“同一个指标、同一个意象”的直接重复。

```text
fail if 满足以下任意一条：
  (a) 存在示例 e：cos(brief.metric, e.target) ≥ g1_target_cos(0.75)
      且 max_t∈e.source_surface cos(candidate.imagery, t) ≥ g1_imagery_cos(0.85)
  (b) prior-art-memory.jsonl 中存在记录 p：cos(brief.metric, p.target) ≥ 0.75
      且 cos(candidate.imagery, p.imagery) ≥ 0.85
```

`detail` 中要记录命中的示例编号或先例记录，以及两个相似度值。`score` 记为最大的意象相似度。

## G2 表面距离（本地，无模型调用）

目的：确保新意象与“这个结构的来源示例”在外观上拉开距离。

```text
S = 该结构 source_exemplars 对应的所有 MMS 的 source_surface 的并集
surface_distance = 1 - max_t∈S cos(candidate.imagery + "：" + candidate.visual_description, t)
domain_ok = 对所有 d ∈ structure.excluded_domains：domain_distance(candidate.domain, d) ≥ 1
pass if surface_distance ≥ tau1_surface_distance 且 domain_ok
```

`score` 记为 `surface_distance`；`detail` 中记录与之最相近的表面词。

## G3 盲解码回译（模型调用）

目的：让一个**没有看过对应表**的模型判断，能否从画面描述中读出预期的结构。这一项同时检查结构保真度和可理解性。

```text
hits_primary = 0; rates = []
for k in 0..g3_decodes-1:                                   # 默认 3 次
    reading = LLM(g3_decode, metric=brief.metric,
                  visual_description=candidate.visual_description,
                  relation_types=词表, sample_index=k)       # 角色 decoder
    judged  = LLM(g3_judge, intended=candidate.mapping 中 omitted=false 的项
                  + candidate.primary_encoding,
                  reading=reading)                           # 角色 judge
    rates.append(judged.recovered_count / judged.total_count)
    hits_primary += judged.primary_recovered
recovery = mean(rates)
pass if recovery ≥ tau2_recovery 且 hits_primary ≥ g3_primary_min_hits(2)
```

`primary_recovered` 为真，需要同时满足：解码出的主元素与 `primary_encoding.element` 指的是同一个东西，并且方向一致。

`detail` 中记录每次的 reading、judged 结果，以及没被读出来的关系 `missed_roles`。失败记忆的 reason 写成“读不出：<missed_roles>”，供下一轮生成参考。

消融开关 `disable_g3 = true` 时，G3 直接记为 `skipped` 并视为通过。

## G4 联网查新（检索调用）

目的：在公开网页和论文中查找有没有相同的（目标，意象，映射方式）三元组。

```text
if web_provider == "none" and scholar_provider == "none":
    记为 skipped，prior_art_verdict = "not_checked"，视为通过
queries = LLM(g4_queries, triple)              # 中文 2 条、英文 2 条
hits = []
for q in queries:
    hits += web.search(q, top_k) + scholar.search(q, top_k)   # 每次检索都计入 search_queries 预算
hits = 按 URL 去重
labels = LLM(g4_judge, triple, hits)           # 角色 judge；每条结果标为 same_triple / related / unrelated
verdict = "prior_found" if 有任意一条 same_triple else "no_prior_found"
pass if verdict == "no_prior_found"
```

- `triple` 为 `{target: brief.metric, source: candidate.imagery, mapping: primary_encoding.element + 方向的文字描述}`。
- 把查询、检索时间、结果和标签写入 `s4-gate/prior-art/<candidate_id>.json`，格式见 [docs/03-originality-gates.md](../docs/03-originality-gates.md) 第 3 节。`closest_match` 取第一条 `related` 的结果，并由 judge 写出 `why_different`。
- `prior_found` 时，追加写入 `library/prior-art-memory.jsonl`（见 04 第 5 节）。
- 只有一个检索服务可用时照常执行；检索请求失败（超时或 5xx）重试 2 次，仍失败就记为 `not_checked` 并视为通过，同时在卡片中醒目标注。

## 汇总文件 gate-report.json

```json
{
  "total": 54,
  "passed": 7,
  "failed_by_gate": {"G1": 3, "G2": 18, "G3": 22, "G4": 4},
  "candidates": [{"candidate_id": "cand-r1-01-007", "passed": true, "failed_gate": null, "verdict": "no_prior_found"}]
}
```

## 阈值校准（`analogy calibrate`）

**输入**：`data/calibration/pairs.jsonl`，需要人工标注 20–30 条，每行一条：

```json
{"exemplar_id": "ex-dandelion-time", "structure_id": "structure-discrete-depletion", "metric": "剩余等待时间",
 "imagery": "冰糖葫芦", "visual_description": "...", "mapping": [...], "primary_encoding": {...},
 "label": "analogy"}
```

`label` 的取值：`analogy`（好的类比）、`copy`（照抄或换皮）、`unrelated`（结构没对上）。

**步骤**：

1. 对每条样本计算 G2 的 `surface_distance` 和 G3 的 `recovery`（使用真实模型）。
2. **τ₁**：在 `copy` 与 `analogy ∪ unrelated` 之间，以 0.01 为步长网格搜索，选二分类准确率最高的值。
3. **τ₂**：在 `unrelated` 与 `analogy` 之间，用同样的方法选值。
4. 输出 `data/calibration/result.json`，内容包括建议阈值、两项准确率和混淆矩阵，并在终端打印可以直接粘贴进配置的 `[gates]` 片段。代码**不会**自动修改配置文件。

## 验收标准

- 单元测试：用 FakeEmbedder 构造“相同意象”的情形，G1 应当失败；构造“同一顶层领域”的情形，G2 应当失败。
- 用 FakeLLM 构造 3 次解码中只有 1 次读出主元素的情形：G3 应当失败，且 `detail.missed_roles` 不为空。
- `web_provider = "none"` 且 `scholar_provider = "none"` 时，G4 记为 `skipped`，`prior_art_verdict = "not_checked"`。
- `gate-report.json` 中的计数与各候选的 GateReport 一致。
