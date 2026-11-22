# 01 架构

## 1. 技术栈

| 用途 | 选择 | 说明 |
| --- | --- | --- |
| 语言 | Python 3.11+ | |
| 包管理 | `uv`（也可以用 pip） | 依赖写在 `pyproject.toml` |
| 数据模型 | pydantic v2 | 所有中间产物都有对应的模型 |
| Schema 校验 | jsonschema | 用 `schemas/*.json` 校验 L2、L3、S1 的产物 |
| 命令行 | typer | 入口命令为 `analogy` |
| LLM 调用 | openai SDK（OpenAI 兼容接口） | 默认接 DeepSeek；模型名以官方文档为准，写在配置里 |
| 嵌入 | sentence-transformers（默认 `BAAI/bge-m3`）；备选 `char_ngram` | `char_ngram` 不依赖网络，供测试和离线使用 |
| 网页检索 | 可插拔：`tavily`、`serpapi`、`none` | 选 `none` 时，G4 记为 `not_checked` |
| 论文检索 | Semantic Scholar Graph API | `https://api.semanticscholar.org/graph/v1/paper/search` |
| 提示词模板 | Jinja2 | 模板放在 `prompts/*.j2` |
| SVG 解析 | defusedxml | 用于清理 LLM 生成的 SVG |
| SVG 转位图 | cairosvg | 用于像素测试 |
| 图像计算 | numpy、scipy（`ndimage.label`） | |
| 色盲模拟 | colorspacious | |
| 图片处理（L0） | Pillow、imagehash | 读取缩略图、计算感知哈希 |
| 图像特征（L0、S5，可选） | sentence-transformers 的 `clip-ViT-B-32` | 计算图片向量，用于比较外观相似度 |
| 图片检索（L0） | 可插拔：`wikimedia_commons`（默认）、`openverse`、`web_image` | 只使用允许程序访问的 API，见 09 |
| 测试 | pytest | |

## 2. 代码目录

在项目根目录 `Analogy-Based/` 下新建以下内容（`docs/`、`guide/`、`schemas/`、`examples/`、`data/` 已存在）：

```text
Analogy-Based/
├── pyproject.toml
├── config.example.toml            配置样例（内容见 02 第 5 节）
├── prompts/                       提示词模板，文件名与 07 中的模板名一致
│   ├── l2_extract.j2
│   └── ...
├── src/analogy/
│   ├── __init__.py
│   ├── cli.py                     typer 命令入口
│   ├── config.py                  读取 TOML 配置 → Config 模型
│   ├── models.py                  所有 pydantic 数据模型
│   ├── paths.py                   运行目录、结构库目录的路径约定
│   ├── state.py                   state.json 的读写
│   ├── budget.py                  调用预算计数，超出时抛 BudgetExceeded
│   ├── llm.py                     LLMClient 接口、OpenAI 兼容实现、FakeLLM、缓存、重试、JSON 校验
│   ├── embed.py                   Embedder 接口、bge 实现、char_ngram 实现、余弦相似度工具
│   ├── search.py                  WebSearch / ScholarSearch 接口及实现（含 none）
│   ├── imagesearch.py             ImageSearch 接口及实现（L0 使用，见 09）
│   ├── vocab.py                   读取 data/vocab/*.json
│   ├── taxonomy.py                读取 data/taxonomy/domains.json，计算领域距离
│   ├── prompts.py                 加载并渲染 Jinja2 模板
│   ├── library/
│   │   ├── find_exemplars.py      L0（可选扩展）
│   │   ├── collect.py             L1
│   │   ├── extract.py             L2
│   │   ├── abstract.py            L3（含合并去重）
│   │   └── leak.py                泄漏检查（L3 与 S3 共用）
│   ├── online/
│   │   ├── orchestrator.py        在线流程主循环
│   │   ├── brief.py               S1
│   │   ├── match.py               S2
│   │   ├── generate.py            S3（含去重、失败记忆）
│   │   ├── gates.py               S4（G1–G4）
│   │   ├── render/
│   │   │   ├── glyph.py           单元图形的生成与清理
│   │   │   ├── templates.py       count / length / area / position 四个模板
│   │   │   └── checks.py          像素测试
│   │   ├── review.py              S6
│   │   └── cards.py               S7 与未达标报告
│   └── evaluation/
│       ├── baselines.py           B1–B3
│       ├── calibrate.py           阈值校准
│       └── report.py              汇总评估指标
├── tests/
│   ├── fixtures/llm/<模板名>/*.json   FakeLLM 的固定回复
│   ├── unit/
│   └── integration/
├── library/                       结构库（生成产物，不手改）
└── runs/                          在线运行产物（生成产物）
```

`library/`、`runs/`、`.cache/` 都要加入 `.gitignore`。

## 3. 模块依赖

```mermaid
flowchart TD
    CLI["cli.py"] --> ORC["online/orchestrator.py"]
    CLI --> LIB["library/*"]
    CLI --> EVAL["evaluation/*"]
    ORC --> STAGES["online/brief, match, generate, gates, render, review, cards"]
    LIB --> CORE
    STAGES --> CORE["llm, embed, search, vocab, taxonomy, prompts"]
    CORE --> BASE["config, models, paths, state, budget"]
```

规则：

- `library/*` 和 `online/*` 中的阶段之间**不互相调用**，只读写文件。唯一的例外是 `library/leak.py`，S3 也会复用它。
- 外部服务（LLM、嵌入、检索）只能通过 `core` 中的接口访问，便于替换成 Fake 实现。

## 4. 核心接口

```python
class LLMClient(Protocol):
    def complete_json(self, template: str, variables: dict, model_cls: type[BaseModel],
                      role: str = "default", temperature: float | None = None,
                      sample_index: int = 0,
                      images: list[bytes] | None = None) -> BaseModel: ...

class Embedder(Protocol):
    def embed(self, texts: list[str]) -> np.ndarray: ...   # 已做 L2 归一化

class WebSearch(Protocol):
    def search(self, query: str, top_k: int) -> list[SearchHit]: ...

class ScholarSearch(Protocol):
    def search(self, query: str, top_k: int) -> list[SearchHit]: ...
```

`complete_json` 的执行步骤：

1. 用 `template` 和 `variables` 渲染提示词。
2. 按 `role` 从配置中取出模型名和温度。
3. 查缓存；命中则直接返回。
4. 调用接口，要求返回 JSON（使用 JSON 模式）。
5. 解析结果并用 `model_cls` 校验；失败时按 guide/README 规则 2 重试。
6. 写入缓存，并在 `calls.jsonl` 中记录一行日志。
7. 预算计数加 1；超出预算时抛出 `BudgetExceeded`。

`images` 只在角色 `vision` 中使用：图片以 base64 data URL 的形式放进 user 消息，同时计算图片字节的 sha256，并入缓存键。缓存中只保存模型的文字输出，不保存图片。每个角色都可以在配置中单独指定 `base_url`、`api_key_env` 和 `model`，所以视觉模型可以接到另一家服务。

`sample_index` 只用于需要多次独立采样的场景（如 L2 的 5 次采样、G3 的 3 次解码）。它会参与缓存键的计算，保证每次采样的结果分别缓存，不会互相覆盖。
