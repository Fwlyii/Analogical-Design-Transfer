# 09 自动找示例（L0，可选扩展）

命令：`analogy find-exemplars [--max-new 50] [--relation-types <id,...>] [--review]`

目标：让模型自己从**允许程序访问的图片来源**中找参考图，转写成文字示例，再交给现有的 L1–L3 处理。L0 的输出就是普通的 `Exemplar` 文件，**下游阶段不需要任何修改**。

> 本阶段属于里程碑 M6，只依赖 L1 的输入格式，可以在 M1 完成后的任何时间实现。建议先用手工文字示例跑通 M2，再接入 L0，避免下游调试时混入读图噪声。

```mermaid
flowchart LR
    P["L0.1 检索计划"] --> S["L0.2 合规检索"] --> F["L0.3 许可证与去重"]
    F --> V["L0.4 视觉筛选（两次独立判断）"]
    V -->|通过| D["L0.5 转写文字描述"] --> W["L0.6 写入示例"]
    V -->|不通过| RJ["rejected/"]
    W -->|全自动| ACC["accepted/"]
    W -->|--review| PEN["pending/ → 人工抽查"]
    ACC --> L1["L1 示例采集"]
```

## 1. 必须遵守的规则

| 规则 | 说明 |
| --- | --- |
| 只用允许程序访问的渠道 | 只能调用公开 API（见第 3 节）。**不得**爬取 Behance、Pinterest、Dribbble、小红书等禁止爬取的站点，也不得绕过登录、验证码或频率限制。遇到验证码或 403，记录后停止使用该来源 |
| 图片不落盘 | 图片只在内存中读取和分析，分析完立即丢弃。不保存原图或缩略图，不复用素材。可以保存的只有：链接、作者、许可证、文字描述、感知哈希、可选的图像特征向量 |
| 只下载 API 给出的链接 | 只从 API 返回的缩略图地址下载，宽度 ≤ 512px，单张 ≤ 5 MB |
| 标明身份、控制频率 | 请求头带上能说明用途和联系方式的 User-Agent（Wikimedia 的规定）；每个来源每秒最多 1 次请求 |
| 记录出处 | 每个自动示例都要记录来源平台、页面链接、作者、许可证和检索时间 |
| 不处理人物照片 | 能认出具体人物的照片直接拒绝 |

> 图像特征向量（第 7 节）是从图片计算出来的一串数字，无法还原成原图。但保存它是否完全没有版权风险，属于灰色地带，因此默认关闭，由配置项 `store_visual_embedding` 控制。

## 2. L0.1 检索计划

目的：**优先补齐结构库的短板**，而不是漫无目的地搜索。

1. 读取 `library/index.json`，统计每种关系类型（只统计 `encodes_value = true` 的类型）当前有多少个结构。
2. 按结构数从少到多排序。命令行传了 `--relation-types` 时，只处理指定的类型。
3. 对每种关系类型，调用 `l0_queries`（角色 `judge`）生成检索词：中文、英文各 `queries_per_type` 条（默认各 3 条）。检索词要描述“用某种事物表达某个概念的图”，例如“countdown metaphor illustration”“进度 隐喻 插画”。
4. 以 `(relation_type, query)` 为单位写入 `library/l0/plan.json`。已经执行过的检索词会跳过（幂等）。

## 3. L0.2 合规检索

实现位置：`src/analogy/imagesearch.py`，接口如下：

```python
class ImageSearch(Protocol):
    name: str
    def search(self, query: str, top_k: int) -> list[ImageHit]: ...

class ImageHit(BaseModel):
    provider: str
    page_url: str          # 作品页面
    thumb_url: str         # API 给出的缩略图地址
    title: str
    author: str | None
    license: str | None    # 例如 "CC BY-SA 4.0"、"Public domain"
    license_url: str | None
    mime: str | None
```

| 提供方 | 配置名 | 接口 | 说明 |
| --- | --- | --- | --- |
| Wikimedia Commons | `wikimedia_commons` | `https://commons.wikimedia.org/w/api.php`，参数 `action=query&generator=search&gsrnamespace=6&gsrsearch=<q>&prop=imageinfo&iiprop=url\|extmetadata\|mime&iiurlwidth=512` | **默认来源**。作者、许可证分别取 `extmetadata` 中的 `Artist`、`LicenseShortName`、`LicenseUrl`；`Artist` 可能含 HTML，需要去掉标签。缩略图取 `thumburl`，SVG 文件也会给出 PNG 缩略图。2026-11-16 已验证可用 |
| Openverse | `openverse` | `https://api.openverse.org/v1/images/?q=<q>&page_size=<n>` | 可选，只收录开放许可的图片。2026-11-16 从当前机器访问时连续超时，启用前需要确认网络可达；匿名访问的频率限制较低 |
| 搜索 API 的图片结果 | `web_image` | 由用户选定的商用搜索 API | 可选。只能用服务条款允许程序调用的 API，并把它返回的出处信息原样记录 |

每次检索计入 `budget.max_search_queries`，结果缓存规则与 02 第 6 节相同。

## 4. L0.3 许可证与去重

按顺序执行：

1. **许可证**：`license` 必须匹配 `allowed_licenses` 中的某一项（不区分大小写，前缀匹配），默认为 `["CC0", "Public domain", "PD", "CC BY", "CC BY-SA"]`。缺少许可证信息的结果默认跳过。虽然本项目只分析图片、不复用素材，但优先使用开放许可的图片，可以减少争议。
2. **链接去重**：`page_url` 已经出现在示例库或 `rejected/` 中的结果跳过。
3. **下载**：用 httpx 下载 `thumb_url`，检查 MIME 类型（png、jpeg、webp）和大小；用 Pillow 打开后，统一转为 RGB。
4. **感知哈希去重**：用 imagehash 计算 pHash。与已有自动示例的 pHash 汉明距离 ≤ `phash_max_distance`（默认 6）时，视为重复并跳过。

## 5. L0.4 视觉筛选

调用 `l0_screen`（角色 `vision`）**两次**，`sample_index` 分别为 0 和 1。两次结果都满足以下条件才保留：

```text
is_metaphor_design == true
contains_identifiable_person == false
confidence ≥ screen_min_confidence（默认 0.6）
且两次给出的 target 的嵌入余弦相似度 ≥ 0.75
```

不通过的结果写入 `data/exemplars-auto/rejected/<hash>.json`，内容只包含链接、检索词和拒绝原因（不保存图片）。

## 6. L0.5 转写文字描述

调用 `l0_describe`（角色 `vision`），按手工示例的写法输出 2–4 句话：画面里有什么、怎么变化、想表达什么。不要照抄图中的文字或水印。

如果描述中没有写出“怎么变化”（判断方法：不含“越……越……”“随着”“逐渐”“减少”“增加”“变成”等表示变化的词），就重新调用一次；仍然没有就拒绝该结果，原因记为 `no_change_described`。

## 7. L0.6 写入示例

- `exemplar_id` = `ex-auto-<来源缩写>-<page_url 的 sha1 前 8 位>`，例如 `ex-auto-wmc-3fa9c21b`。
- 其他字段按 02 第 2 节中的 `Exemplar` 模型填写：`origin = "auto"`；`source_ref` 填写链接、作者、标题、许可证和图片地址；另外记录 `retrieved_at`、`query`、`relation_type_hint`、`vision_confidence`（两次筛选的平均值）和 `phash`。
- **图像特征向量**（可选）：`store_visual_embedding = true` 时，用 sentence-transformers 的 `clip-ViT-B-32` 计算图片的向量，保存到 `library/visual-embeddings/<exemplar_id>.npy`，供 S5 的 `visual_distance` 测试使用（见 06）。
- **去向**：
  - 全自动模式（不加 `--review`）：直接写入 `data/exemplars-auto/accepted/`。
  - 加了 `--review`：写入 `data/exemplars-auto/pending/`，并生成 `data/exemplars-auto/review.md`，列出每个示例的链接、描述和置信度。人工把合格的文件移到 `accepted/`，不合格的移到 `rejected/`。
- **数量上限**：每次运行最多新增 `--max-new` 个示例（默认 50）；每种关系类型最多新增 `max_new_per_type` 个（默认 10），避免示例集中在某一类上。

L1 会同时读取 `data/exemplars/`（手工示例）和 `data/exemplars-auto/accepted/`（自动示例）。之后再运行 `analogy build-library`，就会把新示例转成结构。

## 8. 质量控制

- **手工示例作为锚点**：建议至少保留 10 个手工整理的示例。`build-log.md` 中分别统计手工示例和自动示例的 L2 通过率；如果自动示例的通过率比手工示例低 30 个百分点以上，就在日志中提示调高 `screen_min_confidence`。
- **俗套也有用**：网上的图很多是俗套设计。它们照样进入示例库，作用是让 G1 记住“哪些意象已经被用过”，而 L3 去表面会保证俗套的外观不会被带进新设计。
- **抽查**：即使在全自动模式下，`find-exemplars` 结束时也会随机抽出 5 个新示例，写入 `data/exemplars-auto/spot-check.md`，供事后查看，不阻塞流程。

## 9. 配置

在 `config.example.toml` 中增加：

```toml
[llm.roles]
vision = { base_url = "https://dashscope.aliyuncs.com/compatible-mode/v1", api_key_env = "DASHSCOPE_API_KEY", model = "qwen-vl-max", temperature = 0.7 }   # 地址和模型名以官方文档为准

[l0]
providers = ["wikimedia_commons"]       # 可加 "openverse"、"web_image"
user_agent = "Analogy-Based research bot (contact: <你的邮箱>)"
queries_per_type = 3
top_k = 10
allowed_licenses = ["CC0", "Public domain", "PD", "CC BY", "CC BY-SA"]
phash_max_distance = 6
screen_min_confidence = 0.6
max_new_per_type = 10
store_visual_embedding = false
request_interval_s = 1.0
```

## 10. 验收标准

- 用 FakeImageSearch（读取 `tests/fixtures/images/` 中的小图）和 FakeLLM 运行 `find-exemplars`：
  - 合格的图片写入 `accepted/`；
  - 许可证不在允许列表中的图片被跳过；
  - pHash 相同的图片只保留一张；
  - 两次筛选结论不一致的图片进入 `rejected/`。
- 运行结束后，在 `data/`、`library/` 和 `.cache/` 下搜索 png、jpg、webp 文件，结果为空。
- 生成的 `Exemplar` 文件能被 L1 正常读取，`origin = "auto"`。
- 用真实 API 检索一次，确认请求头中有 User-Agent，且两次请求的间隔 ≥ `request_interval_s`。
