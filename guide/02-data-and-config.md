# 02 数据、配置与运行目录

## 1. 固定数据文件（已提供）

| 文件 | 内容 | 使用者 |
| --- | --- | --- |
| `data/vocab/relation-types.json` | 10 种关系类型：定义、是否编码数值、典型属性、兼容的视觉通道 | L2、L3、S2、S3、G3 |
| `data/vocab/channels.json` | 9 种视觉通道，以及是否可以渲染、对应哪个模板 | L2、S3、S5 |
| `data/taxonomy/domains.json` | 14 个顶层领域，每个下设 4 个子领域，并列出相邻领域 | L2、S3、G2 |
| `data/exemplars/*.json` | 手工示例，目前提供 3 个种子示例 | L1 |
| `data/exemplars-auto/accepted/*.json` | L0 自动找到并通过筛选的示例（生成产物） | L1 |

关系类型和通道的 `id` 必须与 `schemas/*.json` 中的枚举保持一致。`vocab.py` 加载时要检查这一点，不一致就报错退出。

### 领域距离

`taxonomy.py` 提供 `domain_distance(a, b) -> int`，参数可以是顶层编号（`plant`）或子领域编号（`plant.flower`），计算时只看顶层：

| 返回值 | 含义 | 档位 |
| --- | --- | --- |
| 0 | 同一顶层领域 | 禁止使用 |
| 1 | 相邻顶层领域（`neighbors` 中有对方） | `near` |
| 2 | 不相邻 | `far` |

加载时，把 `neighbors` 自动补成对称关系：A 列了 B，B 也视为与 A 相邻。

## 2. 数据模型（`src/analogy/models.py`）

以下是必须实现的 pydantic 模型。字段名是数据契约，不要改名。

```python
from typing import Literal
from pydantic import BaseModel, Field

RelationType = Literal["irreversible_depletion", "monotonic_increasing", "monotonic_decreasing",
    "layered_accumulation", "cycle", "threshold", "part_whole", "conserved_transfer",
    "external_cause", "other"]
Channel = Literal["count", "length", "area", "position", "color", "shape", "motion", "texture", "other"]

class SourceRef(BaseModel):
    url: str                  # 无具体出处的通用惯例写作 "convention:<名称>"
    author: str | None = None
    title: str | None = None
    license: str | None = None        # L0 自动示例必填
    license_url: str | None = None
    image_url: str | None = None      # 只记录地址，不保存图片
    provider: str | None = None       # 例如 wikimedia_commons

class Exemplar(BaseModel):                       # L1 输入与输出
    exemplar_id: str                             # 手工示例 ex-<主题>；自动示例 ex-auto-<来源缩写>-<8 位哈希>
    source_ref: SourceRef
    description: str                             # 文字描述：画面上有什么、要表达什么
    tags: list[str] = []
    origin: Literal["manual", "auto"] = "manual"
    retrieved_at: str | None = None              # 以下字段只有自动示例才有
    query: str | None = None
    relation_type_hint: str | None = None
    vision_confidence: float | None = None
    phash: str | None = None

class MMSRelation(BaseModel):
    source_property: str
    target_attribute: str
    relation_type: RelationType
    channel: Channel

class MMS(BaseModel):                            # L2 输出，对应 schemas/metaphor-mapping.schema.json
    exemplar_id: str
    source_ref: SourceRef
    target: str
    source_surface: list[str] = Field(min_length=1)
    source_domain: str                           # 子领域编号，例如 plant.flower
    relations: list[MMSRelation] = Field(min_length=1)
    affect: list[str] = []
    why_it_works: str = ""
    cultural_assumptions: list[str] = []
    extraction_consistency: float = Field(ge=0, le=1)

class StructureRelation(BaseModel):
    role: str                                    # 抽象角色，不含具体物件
    relation_type: RelationType
    channel: Channel

class LeakCheck(BaseModel):
    lexical_hits: list[str]
    reverse_guesses: list[str]
    passed: bool

class RelationStructure(BaseModel):              # L3 输出，对应 schemas/relation-structure.schema.json
    structure_id: str                            # 格式 structure-<关系概括>，例如 structure-discrete-depletion
    abstract_description: str
    relations: list[StructureRelation] = Field(min_length=1)
    fits_attributes: list[str] = []
    source_exemplars: list[str] = Field(min_length=1)
    excluded_domains: list[str]                  # 顶层领域编号
    leak_check: LeakCheck

class ValueRange(BaseModel):
    min: float
    max: float
    unit: str
    levels: int = Field(ge=2, le=10)

class BriefContext(BaseModel):
    medium: str
    audience: str

class Brief(BaseModel):                          # S1 输出，对应 schemas/design-brief.schema.json
    brief_id: str                                # 英文小写加连字符，例如 remaining-time
    metric: str
    value_range: ValueRange
    attributes: list[str] = Field(min_length=1)
    affect: list[str] = []
    context: BriefContext
    forbidden: list[str] = []                    # 该指标的俗套意象，生成时禁用

class RequiredRelation(BaseModel):
    relation_type: RelationType
    weight: Literal[1.0, 0.5]                    # 1.0 为主要，0.5 为次要
    because: str

class StructureScore(BaseModel):
    structure_id: str
    coverage: float
    score: float

class Matches(BaseModel):                        # S2 输出
    required_relations: list[RequiredRelation]
    ranked: list[StructureScore]                 # 按 score 从高到低排列
    active: list[str]                            # 当前使用的结构，数量为 top_k
    reserve: list[str]                           # 备用结构，最多 reserve_k 个

class MappingItem(BaseModel):
    element: str                                 # 画面中的元素
    role: str                                    # 对应结构中的哪个角色
    relation_type: RelationType
    channel: Channel
    meaning: str
    omitted: bool = False                        # 仅 encodes_value=false 的关系可以省略

class PrimaryEncoding(BaseModel):
    element: str
    channel: Literal["count", "length", "area", "position"]
    direction: Literal["more_means_larger", "more_means_smaller"]
    unit_glyph_hint: str                         # 单个元素长什么样，供 S5 画图

class CandidateStatus(str):                      # 实现时用 Enum
    ...  # generated | duplicate | invalid | gate_failed | gate_passed | render_failed | rendered | review_failed | reviewed | selected

class Failure(BaseModel):
    stage: str                                   # 例如 "S4/G2"、"S5/monotonic"
    reason: str
    round: int

class Candidate(BaseModel):                      # S3 输出
    candidate_id: str                            # 格式 cand-r<轮次>-<结构序号两位>-<序号三位>，例如 cand-r1-01-007
    structure_id: str
    round: int
    band: Literal["near", "far"]
    imagery: str                                 # 主意象短语，例如“冰糖葫芦”
    domain: str                                  # 子领域编号
    visual_description: str                      # 只描述画面，不解释含义
    mapping: list[MappingItem]
    primary_encoding: PrimaryEncoding
    rationale: str
    status: str = "generated"
    failures: list[Failure] = []

class GateResult(BaseModel):
    gate: Literal["G1", "G2", "G3", "G4"]
    passed: bool
    skipped: bool = False
    score: float | None = None
    detail: dict

class GateReport(BaseModel):                     # S4 输出（每个候选一份）
    candidate_id: str
    results: list[GateResult]
    passed: bool
    failed_gate: str | None
    prior_art_verdict: Literal["no_prior_found", "prior_found", "not_checked"]

class CheckResult(BaseModel):
    name: str                                    # monotonic | distinguishable | count_exact | small_size | colorblind
    passed: bool
    detail: dict

class RenderResult(BaseModel):                   # S5 输出
    candidate_id: str
    template: str
    level_files: list[str]                       # 相对于运行目录的路径
    preview_file: str
    checks: list[CheckResult]
    passed: bool

class PersonaReview(BaseModel):
    persona: Literal["designer", "user", "plagiarism", "culture"]
    originality: int = Field(ge=1, le=7)
    clarity: int = Field(ge=1, le=7)
    appeal: int = Field(ge=1, le=7)
    cultural_fit: int = Field(ge=1, le=7)
    copy_risk: int = Field(ge=1, le=7)           # 7 表示抄袭风险极低
    fatal_issue: bool
    comment: str

class Ranking(BaseModel):                        # S6 输出
    entries: list[dict]                          # {candidate_id, mean_score, elo, rank}
    selected: list[str]
```

## 3. 结构库目录（`library/`）

```text
library/
├── exemplars.json                 L1：所有示例合并后的列表
├── mms/<exemplar_id>.json         L2：通过一致性检查的映射结构
├── mms-samples/<exemplar_id>/<k>.json   L2：每次采样的原始结果（k = 0..4）
├── needs-review/<exemplar_id>.json      L2：一致性不足，待人工确认
├── forbidden-terms/<exemplar_id>.json   L3：禁用词表（表面词及其同义词、上位词）
├── structures/<structure_id>.json       L3：通过泄漏检查的关系结构
├── rejected-structures/<exemplar_id>.json   L3：重写 3 次仍未通过的记录
├── prior-art-memory.jsonl         G4 发现过的先例，跨运行共享
├── l0/plan.json                   L0：检索计划与执行记录
├── visual-embeddings/<exemplar_id>.npy   L0：可选的图像特征向量
├── index.json                     结构编号、来源与 abstract_description 嵌入的索引
└── build-log.md                   建库摘要：数量、通过率、待人工处理的条目
```

### L0 示例目录（`data/exemplars-auto/`）

```text
data/exemplars-auto/
├── pending/<exemplar_id>.json     使用 --review 时等待人工确认
├── accepted/<exemplar_id>.json    已接受，L1 会读取
├── rejected/<hash>.json           被拒绝的结果：只含链接、检索词和原因
├── review.md                      使用 --review 时生成的待确认清单
└── spot-check.md                  每次运行随机抽出的 5 个新示例
```

## 4. 运行目录（`runs/<run_id>/`）

`run_id` = `<YYYY-MM-DD>-<brief_id>`；同名目录已存在时，依次加后缀 `-2`、`-3`……

```text
runs/2026-11-16-remaining-time/
├── state.json                     编排状态（格式见下）
├── config.snapshot.toml           本次运行使用的完整配置
├── calls.jsonl                    每次 LLM 和检索调用的日志
├── memory.jsonl                   失败记忆（格式见 04 第 5 节）
├── s1-brief/
│   ├── request.txt                用户的原始需求
│   └── brief.json
├── s2-match/matches.json
├── s3-generate/candidates/<candidate_id>.json
├── s4-gate/
│   ├── <candidate_id>.json        GateReport
│   ├── prior-art/<candidate_id>.json   G4 查新记录（格式见 docs/03 第 3 节）
│   └── gate-report.json           汇总：每个候选的通过情况和失败闸门
├── s5-render/<candidate_id>/
│   ├── glyph.svg                  单元图形（清理后）
│   ├── level-<k>.svg              第 k 档（k = 0..levels）
│   ├── preview.png                各档并排的预览图
│   └── render.json                RenderResult
├── s6-review/
│   ├── reviews/<candidate_id>.json   四个角色的评审结果
│   ├── pairwise.jsonl
│   └── ranking.json
└── s7-cards/
    ├── index.md                   本次运行总结与卡片列表
    ├── <rank>-<candidate_id>.md   设计卡片
    └── near-miss.md               没有候选达标时输出的报告
```

### state.json

```json
{
  "run_id": "2026-11-16-remaining-time",
  "created_at": "2026-11-16T08:00:00+08:00",
  "status": "running",
  "stages_done": ["s1-brief", "s2-match"],
  "current_stage": "s3-generate",
  "round": 2,
  "active_structures": ["structure-discrete-depletion"],
  "reserve_structures": ["structure-layered-accumulation"],
  "fail_streak": {"structure-discrete-depletion": 1},
  "budget_used": {"llm_calls": 123, "search_queries": 8},
  "auto": true
}
```

`status` 的取值：`running`、`done`（至少产出 1 张卡片）、`no_result`（输出了 near-miss 报告）、`budget_exceeded`、`error`。每次状态变化都先写临时文件，再改名覆盖原文件（原子写入）。

## 5. 配置（`config.example.toml`）

```toml
[llm]
base_url = "https://api.deepseek.com"
api_key_env = "DEEPSEEK_API_KEY"
model = "deepseek-chat"            # 以官方文档当前的模型名为准
temperature = 0.7
timeout_s = 60
max_retries = 3                    # 网络错误时指数退避重试的次数
fake = false                       # true 时使用 FakeLLM

[llm.roles]                        # 按角色覆盖模型或温度
judge = { temperature = 0.0 }
decoder = { temperature = 0.7 }    # 建议换成与生成模型不同的模型，减少共同偏差
generator = { temperature = 0.9 }
extractor = { temperature = 0.8 }
# 每个角色都可以单独覆盖 base_url、api_key_env、model；vision 角色的配置见 09 第 9 节

[embedding]
provider = "sentence_transformers" # 或 char_ngram
model = "BAAI/bge-m3"

[search]
web_provider = "none"              # tavily | serpapi | none
web_api_key_env = ""
scholar_provider = "semantic_scholar"  # 或 none
top_k = 5

[budget]
max_llm_calls = 400
max_search_queries = 40
max_rounds = 4

[library]
extraction_samples = 5
consensus_min_votes = 3
extraction_consistency_min = 0.7
abstract_max_attempts = 3
merge_cos = 0.85

[match]
top_k = 3
reserve_k = 3
min_coverage = 0.5

[generation]
candidates_per_structure = 20
batch_size = 10
dedupe_cos = 0.85
memory_in_prompt = 30
swap_after_empty_rounds = 2

[gates]
tau1_surface_distance = 0.35       # 校准前的占位值
tau2_recovery = 0.67               # 校准前的占位值
g1_target_cos = 0.75
g1_imagery_cos = 0.85
g3_decodes = 3
g3_primary_min_hits = 2

[render]
sizes = [96, 48]
palette = ["#D7263D", "#2E282A", "#F4F1EA"]   # 主色、描边色、背景色
min_adjacent_diff = 0.01
min_contrast = 3.0
tau_visual = 0.85                  # visual_distance 测试：与示例图片的最大余弦相似度上限；没有图像特征向量时跳过

[review]
prerank_top = 8
elo_k = 32
elo_init = 1000
target_cards = 3

# [l0] 段见 09 第 9 节

[ablation]                         # 仅评估时使用
disable_leak_check = false
disable_failure_memory = false
disable_g3 = false
disable_templates = false
```

## 6. 缓存与日志

- **LLM 缓存**：保存在 `.cache/llm/<sha256>.json`。缓存键为 `sha256(model + 渲染后的消息 + temperature + sample_index)`。命令行参数 `--no-cache` 可以绕过缓存。
- **嵌入缓存**：保存在 `.cache/embed/<model>/<sha256(text)>.npy`。
- **检索缓存**：保存在 `.cache/search/<provider>/<sha256(query)>.json`，有效期 30 天。
- **calls.jsonl**：每次调用写一行，格式如下：

```json
{"ts": "...", "kind": "llm", "template": "s3_generate", "role": "generator", "model": "...", "cache_hit": false, "latency_ms": 2310, "prompt_tokens": 1200, "completion_tokens": 900, "ok": true}
```

建库时的日志写到 `library/calls.jsonl`。
