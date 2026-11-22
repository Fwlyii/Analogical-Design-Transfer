# Inferera 生图接口小规模验证

工作区：`/home/wenli/science/Analogy-Based`。配置：`config.image-inferera.toml`。

## 验证范围

使用用户指定的 `https://api.inferera.com/v1`，经实测将 API 请求的模型名配置为 `gpt-image-2`，先申请一张 1024×1024 图片；成功后可扩展到三张，覆盖背景叠加、物件替换、材质融合。三张均使用塑料产量数据，保持既有实验的提示词不变。替换路线请求白底物件，由程序分离物件，不强制请求透明背景。

图片接口通过 `/images/generations` 实测成功；VLM 通过 `/chat/completions`，使用 `gpt-6.1-sol` 完成文字和看图测试。配置中的 `[image]` 和 `[vlm]` 分别对应两种用途，不共用模型 ID。原实验冻结目录不修改。

初测使用的 `codex/` 前缀在该服务端被拒绝。项目内 HTTP 适配器记录了实际请求与结果。模型目录不完整：未列出某个模型不能作为该模型不可调用的结论。

## 密钥配置

优先从 `INFERERA_API_KEY` 环境变量读取，也可从 `.secrets/inferera-api-key` 文件读取纯密钥。工具可解析用户提供的密钥引用；解析值只保存在本地受限文件。不要将密钥粘贴到文档、配置、聊天记录或命令参数中。

在本机终端交互输入并保存在已忽略的本地文件中：

```bash
cd /home/wenli/science/Analogy-Based
mkdir -p .secrets
chmod 700 .secrets
read -rsp 'Inferera API key: ' INFERERA_API_KEY
printf '\n'
(umask 077; printf '%s' "$INFERERA_API_KEY" > .secrets/inferera-api-key)
unset INFERERA_API_KEY
```

## 执行顺序

先只检查计划、本地凭据是否存在，以及公开模型目录；不申请图片：

```bash
.venv/bin/python scripts/chart-inferera-smoke.py --preflight
```

生成一张背景图，并用真实数据自动合成图表：

```bash
.venv/bin/python scripts/chart-inferera-smoke.py --execute
```

单图成功后，再补齐物件和纹理两张；已成功的请求按图片哈希校验复用：

```bash
.venv/bin/python scripts/chart-inferera-smoke.py --execute --max-images 3
```

遇到鉴权错误、超时或不支持的返回格式时停止，不重试付费请求，不自动换模型或端点。存在失败或未完成的请求记录时，再运行会拒绝重新生图。先查看该记录并核对服务端计费；需要重试时，用 `--out runs/chart-inferera-smoke-v2` 显式指定新的输出目录。

## 输出与人工检查

当前合成结果独立保存在 `runs/chart-inferera-verified/`，模型对照测试在 `runs/inferera-model-check/`，此前失败记录留在 `runs/chart-inferera-smoke/` 与 `runs/chart-inferera-smoke-v2/`。输出包括计划、执行摘要，以及每张图片的请求记录、原始字节、PNG、合成图、展示图和数据几何。记录请求模型、服务端返回模型（若提供）、请求 ID、耗时、尺寸和哈希。用量只保留支持的数值字段，错误只保留脱敏后的代码、类型和消息，不保存完整服务器响应、鉴权头或带签名下载链接。下载图片使用独立无鉴权客户端，不将 API 密钥带到图片地址。

`original.bin` 保留原始图片字节；`raw.png` 为容器标准化后的图片。`chart.png` 为程序绘制数值和图形后的结果，`display.png` 包含展示标题。此批复用已有展示标题，文案准确性仍须人工审核。

人工检查背景留白、物件分离、材质可辨识性、标签遮挡、图形与数字一致性，以及图像是否传达预期关系。保留叠加层修正、强制候选等诊断记录，不把程序几何正确当作整体可读性通过。

这批只验证接口与图表合成链路。使用已有手工模式和文字构思，不运行自动搜图、VLM 抽取、参考图输入或语料库检索，也不能证明审美提高、设计原创性或论文假设成立。无真实图片时不填写视觉评分。

## 2026-11-19 第一轮：带前缀名称

完成本地密钥配置及两次真实单图请求，均返回 HTTP 400，未取得图片。第二次保留了脱敏诊断：服务端返回 `no_available_channel`，明确说明 `codex/gpt-image-2` 是不正确的模型 ID。第一次记录在 `runs/chart-inferera-smoke/`，第二次在 `runs/chart-inferera-smoke-v2/`。

带鉴权头查询 `/models` 返回 200，目录包含 672 个模型，未列出 `codex/gpt-image-2` 或 `gpt-image-2`；可见的 image 模型为 Gemini 系列。由于目录本身也允许匿名读取，返回 200 不能单独证明密钥具备生图权限。此结果仅反映该地址在测试时的响应，不证明其他地址、私有路由或服务商后续配置也不支持该模型。

本轮实际生成 0 张，合成 0 张，未进行视觉评价。服务端未返回可用于估算费用的用量。

## 2026-11-19 第二轮：模型名称对照测试

| 请求模型 ID | 测试任务 | 结果 |
| --- | --- | --- |
| `codex/gpt-6.1-sol` | 文字应答 | HTTP 400，拒绝该模型 ID |
| `gpt-6.1-sol` | 文字应答 | HTTP 200，按要求返回 `API_OK` |
| `gpt-6.1-sol` | 实际图片理解 | HTTP 200，正确描述三种颜色、形状及位置 |
| `codex/gpt-image-2` | 生图 | HTTP 400，拒绝该模型 ID |
| `gpt-image-2` | 生图 | HTTP 200，取得有效的 1024×1024 PNG |

看图测试使用程序绘制的三物体图片，提示词未给出答案；本地核对红色圆形位于左上、蓝色三角形位于右上、绿色矩形位于下方中央，三个物体均识别正确。这只是基础视觉输入的功能验证，不代表参考设计分析能力已经完成评测。VLM 响应的模型字段为 `gpt-6.1-sol-2026-09-29`。生图响应没有返回实际模型字段，因此仅能确认请求的 `gpt-image-2` 成功返回图片，不能独立核验底层模型身份。

生图约 27.8 秒；生成图呈现农田地膜场景、上半部大幅留白，没有可见文字或图表，可交由程序叠加真实数据。生成图已实际查看。成功图片复用到合成实验，避免为同一背景再次付费生成。

名称对照测试可复现为以下命令；已有记录会复用，不自动重试：

```bash
.venv/bin/python scripts/check-inferera-models.py --execute
```

后续五张图的小规模效果实验及局限见 `18-mini-experiment-results.md`；可查看 `runs/chart-transfer-mini/review/overview.png` 与人工评审页 `runs/chart-transfer-mini/review/index.html`。
