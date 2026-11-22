# 14 隐喻海报试点：实现与测试执行方案（交给 GPT 执行）

> 状态：执行方案，代码尚未编写（2026-11-17）。
> 设计依据：[13-poster-metaphor-pipeline.md](13-poster-metaphor-pipeline.md)。字段定义、技巧表、换层规则以 doc 13 为准，本文件只规定**怎么实现、怎么测、怎么跑、跑到什么程度算过关**。
> 旧的 48px 图标实验（`src/analogy/`、`runs/pilot-*`、doc 09–12）保持原样，不修改、不删除。

## 0. 已确定的决策

| 问题 | 决定 | 对实现的影响 |
|---|---|---|
| 生图模型 | GPT 图像模型 `gpt-image-2` | 两种后端：`api`（OpenAI Images API，需要 `OPENAI_API_KEY`）和 `session`（导出生图任务，由 Codex 子任务调用内置 `image_gen` 工具完成）。当前环境**没有** `OPENAI_API_KEY`，试点默认 `session`。 |
| 人工评审 | 只有用户一人做初步评审 | 不算评审间一致性；改为“同一人重测一致性”+“人与 AI 一致性”。所有结论标注“单评审初步结果”。 |
| 参考图来源 | 自动搜索 | 新增 `search` 任务：模型联网搜索候选作品，代码负责合规下载、去重、留档；人只做抽查（H0）。 |
| 尺寸与标题 | 不统一；标题不强制 | 每个思路自选画幅；生图一律不含文字；有标题时由代码另外排版出“展示版”，**所有评测只用无字版**。 |

## 1. 执行者守则

1. 工作目录 `/home/wenli/science/Analogy-Based`，Python 用 `.venv/bin/python`。没有 Git，不要初始化仓库、不要提交。
2. 新代码放在新包 `src/poster/`，可以 `import analogy.core` 复用 `Config`、`ModelClient`、`read_json`、`write_json`、`digest`、`PendingInference`、`InvalidOutput`。**不要修改** `src/analogy/` 和已有测试；确需改动时先在 `runs/poster-pilot/issues.md` 写明原因，并保证原有测试仍全部通过。
3. 每个里程碑先写代码和单元测试，`pytest -q` 全绿后再跑真实模型。测试不得联网、不得依赖 `runs/` 下的产物，全部用假后端和临时目录。
4. 真实实验开始前冻结代码、提示词、配置、需求集、思路库（记录 SHA-256）。冻结后发现缺陷：记录到 `issues.md`，停止相关部分，**不要改代码救分数**。失败结果全部保留并写进报告。
5. 不绕过登录、付费墙、验证码、反爬限制；不批量抓取禁止抓取的网站。拿不到图就只存链接。
6. 每完成一个里程碑，在 `runs/poster-pilot/progress.md` 追加：做了什么、命令、测试数、产物路径、遇到的问题。

## 2. 目录与命名

```text
src/poster/
  __init__.py
  schemas.py        所有 pydantic 数据结构
  imagegen.py       生图后端：FakeBackend / ApiBackend / SessionBackend
  search.py         A1 自动搜索 + 合规下载 + 去重
  corpus.py         A2–A6 预筛、拆解、共识、审卡、索引
  ideation.py       B1–B6 需求抽象、检索、构思、筛选、淘汰赛
  render.py         C1–C3 美术指导单、线框、提示词；C8 标题排版
  checks.py         C5–C7 盲读、元素、瑕疵、套路、原创检查
  experiment.py     分组实验、预算、选择器、冻结
  review.py         单人评审页面生成与结果导入
  cli.py            typer 命令入口 `poster`
prompts/poster/     每个任务一个 .txt，文件名 = 任务名
config.poster.toml  试点配置
poster/
  corpus/raw/ records/ decompositions/ cards/ review/ index/
  briefs/briefs.json            冻结需求集
runs/poster-pilot/<run_id>/<brief_id>/...   见 doc 13 第7节
runs/poster-bridge/             session 后端的请求/响应/图片交换目录
tests/test_poster_*.py
```

在 `pyproject.toml` 的 `[project.scripts]` 增加 `poster = "poster.cli:app"`（只追加，不改已有项）。`ModelClient` 读取 `ROOT/prompts/<task>.txt`，因此 poster 的任务名统一写成 `poster/<task>`，对应 `prompts/poster/<task>.txt`。

## 3. 配置（`config.poster.toml`）

```toml
[llm]                       # 文字与看图任务，沿用旧格式
backend = "session"
session_dir = "/home/wenli/science/Analogy-Based/runs/poster-bridge"
base_url = "session://model-tool"
model = "codex/gpt-6.1-sol"
api_key_env = ""
temperature = 0.8
timeout_s = 180
max_tokens = 4096
json_schema = true
vision = true
max_calls = 1500
max_retries = 2
concurrency = 2
seed = 20261117

[image]
backend = "session"         # session | api | fake
model = "gpt-image-2"
api_key_env = "OPENAI_API_KEY"
quality = "medium"
allowed_sizes = ["1024x1024", "1024x1536", "1536x1024", "1024x1280", "1280x1024"]
max_images = 400            # 全试点硬上限

[search]
pilot_records = 30
min_with_statement = 20
max_download_bytes = 15000000
request_interval_s = 2.0
link_only_domains = ["pinterest.com", "behance.net", "dribbble.com", "instagram.com", "xiaohongshu.com"]

[experiment]
groups = ["A_direct", "B_free", "D_full"]
images_per_brief_per_group = 8
ideas_per_brief = 2
repair_rounds_max = 2
finalists_per_group = 2
```

## 4. 生图后端（`imagegen.py`）

统一接口：

```python
class ImageJob(BaseModel):
    job_id: str; prompt: str; size: str; quality: str
    purpose: Literal["generate", "edit"]; source_image: str | None = None; mask: str | None = None

class ImageResult(BaseModel):
    job_id: str; path: str; sha256: str; actual_size: str; requested_size: str
    backend: str; model: str; prompt_used: str; created_at: str; sampling_control: str

class ImageBackend(Protocol):
    def generate(self, job: ImageJob, out_path: Path) -> ImageResult: ...
```

- **FakeBackend**：用 Pillow 按提示词哈希画色块，供测试使用。
- **ApiBackend**：`POST https://api.openai.com/v1/images/generations`（回修用 `/v1/images/edits` + mask），`httpx` 实现，不新增依赖。`gpt-image-2` 不要传 `input_fidelity`，不要传 `background=transparent`。校验尺寸（16 的倍数、长短边比不超过 3:1、总像素 655,360–8,294,400）。没有密钥时报清楚的错误，**不要自动降级到别的模型**。
- **SessionBackend**：写请求到 `runs/poster-bridge/image-requests/<job_id>.json`，字段：`job_id, task="poster/image_gen", prompt, size, quality, output_path(.png), meta_path(.json), rules`；响应不存在时抛 `PendingInference`。读取响应时校验：PNG 可打开、长边不小于 1024、`meta.prompt_used` 与请求 `prompt` 完全一致，否则抛 `InvalidOutput`。实际尺寸与请求不一致时**不报错**，如实记录在 `actual_size`。
- 所有后端都要计数，超过 `image.max_images` 抛 `BudgetExceeded`。每张图写一条 `images.jsonl` 日志。
- `scripts/poster-pending.py`：把文字类和生图类待办合并写入 `runs/poster-bridge/pending.json`，按任务分组，方便分派。

**session 生图子任务的工作方式**（写进请求的 `rules` 字段，也写进第 9 节）：只读这一个请求；用内置 `image_gen` 工具按 `prompt` **原文**生成一张；把生成的文件从 `$CODEX_HOME/generated_images/...` 复制到 `output_path`；在 `meta_path` 写 `{"prompt_used": 原文, "tool": "image_gen", "generated_from": 原路径, "notes": ""}`。不得查看任何参考图、思路卡或其他请求。

## 5. 里程碑

### M0 基础设施（不调用真实模型）

内容：`schemas.py`、`imagegen.py`、`cli.py` 骨架、`config.poster.toml`、`scripts/poster-pending.py`、`poster freeze` 命令。

测试（`tests/test_poster_infra.py`）：

- FakeBackend 输出确定、尺寸正确；超预算抛 `BudgetExceeded`。
- ApiBackend 用 `httpx.MockTransport`：请求体字段正确、不含 `input_fidelity`；401 报配置错误；非法尺寸被拒。
- SessionBackend：首次调用写请求并抛 `PendingInference`；放入合法响应后返回结果；`prompt_used` 不一致、PNG 损坏都被拒；尺寸不一致被记录而不是被拒。
- `freeze` 记录文件哈希；冻结后改动任一文件，再次运行会报“输入已变化”。

**真实冒烟**（M0 唯一的真实调用）：导出 1 个 session 生图请求（提示词：“一只白色陶瓷杯放在浅灰桌面上，柔和侧光，画面无文字”，`1024x1024`），派一个子任务完成。

通过条件：测试全绿；冒烟图片能被代码读回并写入日志。**如果子任务没有 `image_gen` 工具或无法把文件写到 `output_path`，停止，向用户报告**：需要设置 `OPENAI_API_KEY` 后改用 `image.backend = "api"`。不要私自换模型或换方案。

### M1 自动建库（A1–A6，试点 30 条）

**A1 自动搜索 `search.py`**

1. 代码生成搜索计划：主题 × 检索词模板（doc 13 A1），主题轮换，至少覆盖 8 个主题。
2. 每个搜索计划导出一个 `poster/search` 请求。这是**唯一允许联网的模型任务**。子任务用网页搜索找作品，返回 JSON 列表：`title, author, page_url, image_url(可空), award_or_venue, year, author_statement(原文摘录，可空), statement_url, why_metaphor`。要求只填页面上真实存在的信息，不得编造作者说明。
3. 代码下载 `image_url`：
   - 先查 `robots.txt`，不允许就只存链接；
   - `link_only_domains` 中的网站只存链接；
   - 只接受 `image/*`，大小不超过上限，每次请求间隔不少于 `request_interval_s`；
   - 失败、跳转到登录页、遇到验证码一律放弃下载，记 `download_status`，不重试绕过。
4. 去重：感知哈希（用 Pillow 自己实现 dHash，不新增依赖），汉明距离 ≤ 6 视为重复；同一 `page_url` 的系列作品合并 `series_id`。
5. 写 `poster/corpus/records/<poster_id>.json`（字段见 doc 13），新增 `download_status`、`robots_allowed`、`found_by_query`。

**A2 预筛**：`poster/prefilter` 看图打 0/1/2 分并写理由。0 丢弃，1 进入待定（由用户在 H0 决定），2 进入拆解。

**A3–A4 拆解与共识**：`poster/decompose` 对每张图独立拆解 3 次（`sample=0,1,2`，三个新上下文），可以看原图和作者说明。`poster/consensus` 合并三份：分类字段多数票；文本字段取语义共识；三份分歧大的字段标为 `uncertain`。

代码侧检查（不通过就把卡片标为 `needs_fix`，不丢弃）：

- `relation_statement` 不得包含 `surface_terms` 和主题词（子串匹配）；
- `element_boxes` 坐标在 0–1 之间；
- 有作者说明的卡，`evidence` 不得为空。

**A5 H0 单人审卡**：`poster review cards` 生成静态网页 `poster/corpus/review/cards.html`：左边原图，右边卡片，每张卡三个按钮（通过 / 修改 / 丢弃）和一个备注框，结果导出为 `cards-review.json`，再用 `poster review import` 导入。只读页面，不需要服务器。用户审完 30 张约需 1 小时。

**A6 索引**：`poster/corpus/index/` 保存三类索引：按 `relation_type`、按 `technique_primary`、按 `emotion`。检索不依赖向量服务：先按关系类型和技巧过滤，再由 `poster/rerank` 对候选排序。

M1 测试（`tests/test_poster_corpus.py`）：robots 拒绝时只存链接；链接专用域名不下载；非图片内容被拒；dHash 去重；共识多数票；关系陈述泄漏表面词时被标记；审卡结果导入后不覆盖已有人工标注。

M1 通过条件（沿用 doc 13 M1，按单评审调整）：

- 至少 30 条入库，其中至少 20 条带作者说明；覆盖至少 8 个主题、4 种关系类型。
- H0 中，带作者说明的卡片“核心信息正确”的比例不低于 80%。
- 用户标“修改”或“丢弃”的比例写进报告。达不到 80% 时先停下，报告问题出在哪个字段，不进入 M2。

### M2 构思（B1–B6）

**需求集**：`poster/briefs/briefs.json`，6 个需求，3 个主题在库里出现过，3 个没有出现过。需求由执行者起草，**交用户确认后冻结**。每个需求包含：`brief_id, topic, core_message, audience, tone, constraints, title_text(可空)`。

流程与 doc 13 B1–B5 一致：

| 任务 | 输入 | 输出 |
|---|---|---|
| `poster/cliches` | 需求 | 该主题的常见套路意象清单 `banned_imagery` |
| `poster/relations` | 需求 | 3–5 种抽象关系（不得出现主题词） |
| `poster/rerank` | 关系 + 候选卡片（**排除同主题卡**） | 每种关系前 3 张卡 |
| `poster/ideate` | 需求 + 关系 + 卡片的关系层和技巧层（**不给原图、不给意象和配色**） | 每个需求约 12 个新思路，每个带迁移声明（借了哪一层、换了哪一层）和 `visual_description` |
| `poster/blind_text` | 只有 `visual_description` | 猜想表达的主题和信息 |
| `poster/score_text` | 盲猜 + 核心信息 | 0/1/2 |
| `poster/screen` | 思路 + 来源卡字段 + 套路清单 | 换层规则、套路、贴切、可画性 |
| `poster/duel` | 两个思路 | 胜者；交换左右再判一次，不一致记平局 |

代码侧硬规则：意象与来源卡 `source_objects` 重合 → 丢弃；迁移声明里构图和风格都没换 → 丢弃；文字盲读 0 分 → 丢弃。瑞士制 3 轮，保留前 `ideas_per_brief` 个。试点中 H1 由代码自动取前几名，同时把排序页面给用户看一眼并记录用户意见（不影响实验）。

M2 测试：同主题卡被排除；意象泄漏被丢弃；换层规则判定；瑞士制配对不重复；左右不一致记平局。

M2 通过条件：每个需求至少 2 个思路通过全部文字筛选。不足时如实记录，该需求的 D 组用剩下的思路补足预算。

### M3 出图与检查（C1–C8）

**C1 美术指导单** `poster/art_direct`：分“必须 / 重要 / 风格 / 可选 / 排除”五级，另加：

- `size`：从 `allowed_sizes` 中选，并写一句理由（例如“纵向下坠的关系适合竖幅”）；
- `title_text`：沿用需求，可空。

**C2 线框**：代码按指导单画灰色块图（存档 + 计算与来源卡 `element_boxes` 的平均 IoU，要求 < 0.5，超过则随机扰动重画，最多 5 次）。`gpt-image-2` 生成接口不接受结构参考，线框转成一句位置描述写进提示词；线框图片**不**传给生图模型。

**C3 提示词**：按 doc 13 C3 模板组装，必须级放最前；超过约 80 个英文词或 150 个汉字时，从“可选”开始删。排除级固定包含“画面中不出现任何文字、字母、标志”。

**C4 生图**：见第 6 节预算。文件 `runs/poster-pilot/<run_id>/<brief_id>/<group>/<idea_id>/round-<n>/img-<k>.png`。

**C5 检查**：每张图两个看图上下文 + 一个文字评分：

| 步骤 | 上下文 | 能看到 | 输出 |
|---|---|---|---|
| 盲读 `poster/blind_image` | 新上下文，**每张图一个** | 只有图 | 看到了什么、哪里不寻常、想表达什么主题和信息 |
| 综合检查 `poster/image_check` | 新上下文，每张图一个，必须在盲读之后 | 图 + 必须元素清单 + 套路清单（不给核心信息） | 瑕疵（含意外文字）、每个必须元素存在/缺失/含糊、是否落套路、审美 1–5 分 |
| 盲读评分 `poster/score_image` | 可 8 条一批 | 盲读文字 + 核心信息 | 0/1/2 |

回修（只有 D 组）：按 doc 13 C5 回修表改提示词后重新生成，最多 `repair_rounds_max` 轮；瑕疵类可以用编辑接口局部重绘（api 后端）或带原图重新生成（session 后端，子任务需先 `view_image` 再编辑）。仍不通过 → 写入 `poster/failures/`。

**C6 选择器**（三组共用，同一段代码）：去掉有瑕疵的图 → 按 `盲读分×2 + 必须元素全部存在 + 审美分/5` 排序 → 每组每需求取前 `finalists_per_group` 张。

**C7 原创与迁移检查**：

- 计算：与灵感来源卡原图的 dHash 距离、颜色直方图相似度、布局 IoU；与库中同主题作品的最小 dHash 距离。
- `poster/originality`：新上下文，看新图和来源原图，回答“意象是否相同”“构图是否相同”“风格是否相同”“共享的思路是什么”，按 doc 13 四象限归类（迁移成功 / 疑似抄袭 / 无关 / 同质化）。
- 计算指标与模型判断都写进 `originality.json`。CLIP、DINOv2 需要 torch，试点不装；在报告里注明这项留到正式实验。

**C8 展示版**：有 `title_text` 的作品，由代码在指导单的标题区用 Pillow 排版（字体用系统已有的中文字体，找不到就记录并跳过），存为 `final/<id>-titled.png`。展示版不参与任何评测。

M3 测试：提示词按级截断且必须级保留；尺寸校验；线框 IoU 超限时重画；盲读上下文的请求里不含核心信息和元素清单（直接检查请求 JSON）；回修轮次不超过上限并计入预算；选择器对三组一致；标题排版不改动无字版文件。

M3 通过条件（试点）：D 组终稿中至少一半盲读得 2 分；C7 中“疑似抄袭”为 0；有任何疑似抄袭都要在报告中列出并附图。

### M4 分组实验与单人评审

**分组**（试点只跑三组，C、E 两组留到正式实验）：

| 组 | 做法 | 每需求生图数 |
|---|---|---|
| A_direct | 需求直接写成提示词交给生图模型（同一模板，无隐喻构思） | 8 张 |
| B_free | 模型不看思路库，自己构思 2 个隐喻，经 C1/C3 后各生成 4 张，不回修 | 8 张 |
| D_full | M2 选出的 2 个思路，各先生成 3 张；剩余 2 张用于回修 | 8 张（含回修） |

6 个需求 × 3 组 × 8 张 = 144 张。三组都经过 C5 检查和同一个选择器。

**单人评审 `review.py`**：

1. `poster review pairs` 生成 `runs/poster-pilot/<run_id>/review/pairs.html`：每个需求取各组终稿（共 6 张），只做**跨组**配对，每需求 12 对，共 72 对；再随机抽 12 对在后半程重复出现（左右对调）用于测重测一致性。共 84 对，约 40 分钟。
2. 页面隐藏组别、随机左右顺序；每对问三题：哪张更好看、哪张隐喻更清楚、哪张更新颖（可选“差不多”）。开始前显示需求的核心信息。
3. 页面只显示无字版。结果导出 `human-pairs.json`，用 `poster review import` 导入。
4. 同样 84 对交给模型评审（`poster/pairwise`，每对新上下文，交换左右各判一次）。

**统计**（`poster report`）：

- 各组在三项上的胜率与 Bradley-Terry 分数，按需求做 bootstrap 95% 置信区间；
- 用户重测一致率（12 对重复题的一致比例）；
- 人与 AI 的一致率；
- 迁移成功率、疑似抄袭数、各环节淘汰数与失败原因。

**结论措辞**：只有一位评审、6 个需求，报告只能写“初步观察”。不得写“显著优于”“证明有效”。达不到预期也照实写。

## 6. 预算估计

| 项目 | 数量 |
|---|---|
| 生图 | 冒烟 1 + 实验 144 ≈ 145 张（上限 400） |
| 建库看图调用 | 30 × (预筛 1 + 拆解 3 + 共识 1) ≈ 150 |
| 搜索任务 | 约 10–16 个 |
| 构思文字调用 | 6 需求 × 约 60 ≈ 360 |
| 图片检查 | 144 × 2 看图上下文 + 约 20 批评分 ≈ 310 |
| 原创检查 + 模型两两比较 | 约 36 + 168 |
| 用户时间 | 审卡约 1 小时；确认需求约 10 分钟；两两评审约 40 分钟 |

## 7. 运行顺序

```bash
cd /home/wenli/science/Analogy-Based
.venv/bin/pip install -e '.[test]'                    # 注册 poster 命令（只需一次）
.venv/bin/python -m pytest -q                         # 旧测试 + 新测试全绿
# M0
.venv/bin/poster smoke-image --config config.poster.toml
.venv/bin/python scripts/poster-pending.py            # 分派后重复运行上一条命令直到读回
# M1
.venv/bin/poster corpus search   --config config.poster.toml
.venv/bin/poster corpus build    --config config.poster.toml   # 预筛/拆解/共识，可重复运行推进
.venv/bin/poster review cards                                  # 等用户审卡
.venv/bin/poster review import poster/corpus/review/cards-review.json
.venv/bin/poster corpus index
# 冻结
.venv/bin/poster freeze --config config.poster.toml --out runs/poster-pilot/run-01
# M2–M4
.venv/bin/poster experiment run --config config.poster.toml --out runs/poster-pilot/run-01   # 可重复运行推进
.venv/bin/poster review pairs   --out runs/poster-pilot/run-01                              # 等用户评审
.venv/bin/poster review import  runs/poster-pilot/run-01/review/human-pairs.json
.venv/bin/poster report         --out runs/poster-pilot/run-01
```

所有命令都是“推进式”：遇到待办请求就导出并退出，下次运行从断点继续；已有响应和图片不重复生成。

## 8. 等待用户的节点

| 节点 | 用户要做的事 | 执行者在此之前 |
|---|---|---|
| M0 冒烟失败 | 决定是否提供 `OPENAI_API_KEY` | 停止，报告原因 |
| H0 审卡 | 打开 `cards.html` 审 30 张 | 完成 A1–A4 |
| 需求确认 | 确认或修改 6 个需求 | 起草 `briefs.json` |
| H3 评审 | 打开 `pairs.html` 完成 84 对 | 完成 M3、模型两两比较 |

## 9. 子任务分派规则（session 后端）

所有子任务使用 `codex/gpt-6.1-sol`，`fork_context=false`，只给请求文件路径。子任务按请求的 `messages` 作答，把符合 `output_schema` 的 JSON 写到 `output_path`，不读取代码、其他请求、`runs/` 里的其他文件、旧报告。

| 任务 | 上下文规则 | 能看到 | 禁止 |
|---|---|---|---|
| `search` | 每个搜索计划一个 | 搜索计划；**允许联网** | 编造作者说明；绕过登录或验证码 |
| `prefilter` `decompose` | 每张图每个样本一个新上下文 | 原图 + 作者说明 | 其他样本的拆解 |
| `consensus` `cliches` `relations` `rerank` `ideate` `screen` `art_direct` | 可以每个需求一个上下文 | 请求本身 | 原图（`ideate` 也不看意象和配色） |
| `blind_text` `blind_image` | **每个请求一个新上下文** | 只有描述 / 只有图 | 主题、核心信息、元素清单 |
| `image_check` | 每张图一个新上下文 | 图 + 元素清单 + 套路清单 | 核心信息 |
| `score_text` `score_image` | 可 8 条一批 | 盲读文字 + 核心信息 | 生成过程 |
| `duel` `pairwise` | 每对一个新上下文 | 两个思路 / 两张图 | 组别、来源 |
| `originality` | 每张图一个新上下文 | 新图 + 来源原图 | 组别、分数 |
| `image_gen` | 同一思路同一轮可以共用一个上下文 | 提示词 | 参考图、思路卡、其他请求 |

看图任务必须用 `view_image` 实际查看每张图；看不到就输出“无法确定”并给置信度 0，不得根据文件名猜。同一上下文不能既生成又评价同一张图。批处理和上下文数量如实写进 `execution-manifest.json`。

## 10. 最终交付

- `runs/poster-pilot/run-01/`：全部请求、响应、图片、日志、`execution-manifest.json`、`issues.md`、`visual-audit.md`（执行者逐张看过 D 组终稿后的记录）。
- `runs/poster-pilot/run-01/implementation/`：冻结时的代码、提示词、配置、需求集、思路库副本及哈希。
- `reports/2026-11-xx-poster-pilot.md`：按 M1–M4 的通过条件逐条汇报，附终稿对比图（无字版 + 展示版）、迁移成功和失败案例各至少 3 个、疑似抄袭清单（即使为空也写明）。
