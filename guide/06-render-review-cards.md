# 06 渲染测试 S5、评审 S6、设计卡片 S7

## S5 模板渲染与测试（`online/render/`）

**输入**：`gate_passed` 状态的候选。**输出**：`s5-render/<candidate_id>/`，包括 `glyph.svg`、`level-<k>.svg`、`preview.png` 和 `render.json`。

总体思路：LLM 只负责画**单个元素**（一颗果子、一层蒸笼），由代码模板根据数值把元素排出来，这样数值不会画错。

### 1. 生成单元图形（`glyph.py`）

调用 `s5_glyph`（角色 `generator`），输入 `primary_encoding.unit_glyph_hint`、调色板和模板类型，输出：

```json
{"svg": "<svg viewBox=\"0 0 100 100\">...</svg>",
 "layout": {"arrangement": "row", "spacing": 0.2, "backbone": true}}
```

- `arrangement` 的取值：`row`、`column`、`grid`、`arc`；
- `spacing` 是单元间距与单元尺寸之比，取值 0.1–0.5；
- `backbone` 表示是否画一条贯穿所有单元的线，例如竹签或绳子。

**SVG 清理规则**（用 defusedxml 解析）：

| 项目 | 规则 |
| --- | --- |
| 允许的元素 | `svg`、`g`、`path`、`circle`、`ellipse`、`rect`、`polygon`、`polyline`、`line` |
| 允许的属性 | `d`、`cx`、`cy`、`r`、`rx`、`ry`、`x`、`y`、`width`、`height`、`points`、`x1`、`y1`、`x2`、`y2`、`fill`、`stroke`、`stroke-width`、`stroke-linecap`、`stroke-linejoin`、`transform`、`opacity`、`viewBox` |
| 颜色 | `fill` 和 `stroke` 只能是调色板中的颜色或 `none`；不符合时替换为主色 |
| 其他 | 删除其他元素和属性（包括 `script`、`style`、`text`、`image`、外部引用）；强制 `viewBox="0 0 100 100"`；清理后体积不超过 4 KB，且至少保留一个可绘制元素 |

清理后不合格时，重新调用一次；仍不合格就使用该模板的默认图形（主色圆形），并在 `render.json` 中记录 `glyph_fallback: true`。

### 2. 四个模板（`templates.py`）

先定义档位：`levels = brief.value_range.levels`，共渲染 `k = 0..levels` 共 `levels + 1` 档。数值到档位的换算为 `k = ceil((v - min) / (max - min) × levels)`，结果截断到 `[0, levels]`。

如果 `direction = more_means_smaller`，第 k 档按 `levels - k` 来画。

所有档位使用同一块画布：`viewBox="0 0 100 100"`，背景为调色板中的背景色。每一档都生成两个版本：

- **展示版**：包含背景线（backbone）、轨道等辅助元素，写入 `level-<k>.svg`。
- **测试版**：只包含承载数值的部分，只在内存中使用，供像素测试。

| 模板 | 承载数值的部分 | 布局与计算 |
| --- | --- | --- |
| `count` | 第 k 档显示 k 个单元 | 单元尺寸 `u = min(60, 90 / (levels × (1 + spacing)))`。row 布局时水平居中排列，column 时垂直排列，grid 时按 `ceil(sqrt(levels))` 列排列，arc 时沿半径 35 的上半圆弧均匀分布。所有档位的单元位置固定，空位不画。backbone 在展示版中始终画满全长 |
| `length` | 沿一条直线平铺单元，再裁剪到 `L_k = 90 × k / levels` | 展示版额外画一条全长轨道，使用描边色，透明度 0.25 |
| `area` | 把单元放大到 80×80，先用描边色画出轮廓，再从底部往上填充，填充高度为 `k / levels` | 用 `clipPath` 裁剪填充部分；测试版只保留填充部分 |
| `position` | 一个单元作为标记，横坐标 `x = 10 + 80 × k / levels` | 展示版画出轨道线；测试版只保留标记 |

消融开关 `disable_templates = true` 时，不使用模板，改为调用 `s5_full_svg` 让 LLM 直接写出每一档的完整 SVG，再经过同样的清理和测试。

### 3. 像素测试（`checks.py`）

用 cairosvg 把每一档的测试版分别转为 `sizes`（默认 96 和 48）两种尺寸的位图，再用 numpy 计算：

- **墨迹像素**：与背景色在任一 RGB 通道上相差超过 40 的像素。
- **指标 m_j**（j 为绘制量，即实际画出的单元数或比例档）：`count`、`length`、`area` 模板取墨迹占比；`position` 模板取墨迹的质心横坐标除以画布宽度。

| 测试 | 规则 | 适用模板 |
| --- | --- | --- |
| `monotonic` | 96px 下，按**绘制量** j = 0..levels（不是档位 k）排列后，m_j 严格递增 | 全部 |
| `distinguishable` | 96px 下，相邻绘制量的 `|m_{j+1} - m_j| ≥ min_adjacent_diff`（`position` 模板要求 ≥ 0.02） | 全部 |
| `count_exact` | 96px 和 48px 下，用 `scipy.ndimage.label`（8 连通，忽略小于 4 像素的块）数出的连通块数，都等于该档应显示的单元数 | `count` |
| `small_size` | 48px 下重新执行 `monotonic` 和 `distinguishable` | 全部 |
| `colorblind` | 用 colorspacious 模拟红色盲、绿色盲、蓝色盲（严重程度 100）。模拟前后，主色与背景色的 WCAG 对比度都要 ≥ `min_contrast` | 全部 |
| `visual_distance` | 用 `clip-ViT-B-32` 计算 `preview.png` 的向量，与 `library/visual-embeddings/` 中所有向量比较，最大余弦相似度 ≤ `tau_visual`。没有任何图像特征向量时记为 `skipped` 并视为通过 | 全部 |

全部通过 → `rendered`；任意一项失败 → `render_failed`，同时写入失败记忆（`stage` 记为 `S5/<测试名>`）。

`preview.png`：用 Pillow 把 96px 的各档展示版横向拼接，档与档之间留 8px 间隔，不添加文字。

## S6 评审排名（`online/review.py`）

**输入**：`rendered` 状态的候选（M2 阶段为 `gate_passed`）。**输出**：`s6-review/` 下的各个文件。

### 1. 四个角色评审

对每个候选，调用 `s6_review`（角色 `judge`，温度 0.3）四次，分别扮演以下角色：

| 角色 | 重点 | 额外提供的信息 |
| --- | --- | --- |
| `designer` 设计师 | 美观、新意 | 无 |
| `user` 普通用户 | 是否一眼能看懂 | 无 |
| `plagiarism` 抄袭审查员 | 与来源示例是否过于接近 | 该结构的来源示例描述 |
| `culture` 文化顾问 | 对目标人群是否合适，有无忌讳 | `brief.context.audience` |

所有角色都会拿到：简报、`imagery`、`visual_description`、映射表、闸门摘要和 S5 测试摘要。暂时不提供图片；如果以后接入视觉模型，可以加上 `preview.png`。

- 任意一个角色给出 `fatal_issue = true` → 标记为 `review_failed`，写入失败记忆。
- `mean_score` = 四个角色各自五项评分的平均值，再取平均。

### 2. 两两比较与 Elo 排名

1. 按 `mean_score` 取前 `prerank_top`（默认 8）个候选。如果剩余预算不够做完所有比较，就减少到预算允许的数量。
2. 每一对都比较两次，A、B 的顺序各放一次（模板 `s6_pairwise`，角色 `judge`）。两次结果一致才算一方获胜，不一致记为平局。
3. Elo 计算：初始分 `elo_init = 1000`，`K = elo_k = 32`。期望得分 `E_A = 1 / (1 + 10^((R_B - R_A) / 400))`，更新规则 `R_A += K × (S_A - E_A)`，其中胜、平、负分别对应 `S_A` = 1、0.5、0。
4. Elo 的结果与比赛顺序有关。因此用固定种子把比赛顺序随机打乱 20 次，每次都从初始分开始计算，最后取平均分。
5. 按 Elo 排名；没有参加两两比较的候选排在后面，按 `mean_score` 排序。
6. `selected`：自动模式下取前 `target_cards` 个；交互模式下由人工确认点 H2 决定。

`ranking.json` 中每一项的格式为 `{candidate_id, mean_score, elo, rank}`。

## S7 设计卡片（`online/cards.py`）

### 1. 设计卡片 `s7-cards/<rank>-<candidate_id>.md`

模板（M2 阶段没有渲染结果，省略图片和 S5 小节）：

```markdown
# {{rank}}. {{imagery}} → {{metric}}

![各档预览](../s5-render/{{candidate_id}}/preview.png)

## 怎么读
- 承载数值的元素：{{primary.element}}，{{"越多表示数值越大" 或 "越多表示数值越小"}}
- 共 {{levels}} 档，对应 {{min}}–{{max}} {{unit}}

## 映射表
| 画面元素 | 结构角色 | 关系类型 | 含义 |
| --- | --- | --- | --- |

## 迁移链路
- 灵感来源：{{示例标题}}（{{作者}}，{{url}}）
- 借用的关系结构：{{abstract_description}}
- 新意象：{{imagery}}（领域：{{子领域中文名}}，距离：{{近 / 远}}）

## 检查结果
| 闸门 | 结果 | 关键数值 |
| --- | --- | --- |
| G1 示例库查重 | 通过 | 最大意象相似度 0.xx |
| G2 表面距离 | 通过 | 0.xx（阈值 τ₁） |
| G3 盲解码回译 | 通过 | 还原率 0.xx，主元素 3/3 |
| G4 联网查新 | no_prior_found / not_checked | 最接近的结果：标题与链接 |

渲染测试：monotonic ✓ distinguishable ✓ count_exact ✓ small_size ✓ colorblind ✓
评审：均分 x.x，Elo xxxx；各角色意见摘要

## 说明
- 查新结论 `no_prior_found` 只表示在上面列出的检索范围内没有发现相同设计，不代表确认原创。
- {{如果 glyph_fallback：单元图形使用了默认图形}}
- {{如果 not_checked：本候选没有做联网查新}}
```

### 2. 运行总结 `s7-cards/index.md`

内容包括：原始需求、简报摘要、使用过的结构、各阶段数量（生成 → 有效 → 去重后 → 各闸门通过数 → 渲染通过数 → 入选数）、预算用量、卡片链接，以及运行状态。

### 3. 未达标报告 `s7-cards/near-miss.md`

没有任何候选达到 ready 时输出这份报告：

- 按候选走到的位置排序，越靠后越优先：G4 失败 > G3 失败 > G2 失败 > G1 失败 > invalid。位置相同时，按该闸门的 score 排序。
- 列出前 5 个候选及其全部失败原因。
- 统计各闸门的失败数，并按失败最多的闸门给出建议：
  - G2 失败多：补充示例，或者增加远领域候选的比例；
  - G3 失败多：结构太复杂，建议增加 `required_relations` 中的次要关系，或者换用其他结构；
  - G4 失败多：该指标的常见意象已经被用过很多，建议扩充 `forbidden`。

## 验收标准

- `count` 模板在 `levels = 5` 时，6 档的测试版都通过 `count_exact`。
- 人为构造一个两单元相互重叠的图形：`count_exact` 应当失败。
- 包含 `<script>` 或外部 `href` 的 SVG 经过清理后，这些内容都被删除。
- Elo 计算对同一组输入和种子给出相同结果。
- 卡片中的每个数值，都能在对应阶段的 JSON 文件中找到。
