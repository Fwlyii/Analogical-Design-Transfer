# VLM 与生图接口实测

日期：2026-11-19。地址：`https://api.inferera.com/v1`。

| 模型 ID | 接口 | 任务 | 实际结果 |
| --- | --- | --- | --- |
| `codex/gpt-6.1-sol` | `/chat/completions` | 文字应答 | HTTP 400，模型 ID 被拒绝 |
| `gpt-6.1-sol` | `/chat/completions` | 文字应答 | HTTP 200，正确返回 `API_OK` |
| `gpt-6.1-sol` | `/chat/completions` | 图片理解 | HTTP 200，三个物体的颜色、形状、位置均正确 |
| `codex/gpt-image-2` | `/images/generations` | 生图 | HTTP 400，模型 ID 被拒绝 |
| `gpt-image-2` | `/images/generations` | 生图 | HTTP 200，返回有效的 1024×1024 图片 |

## 实际产物

- `vision-input.png`：提供给 VLM 的无文字测试图。
- `vision-ground-truth.json`：未发送给 VLM 的本地答案。
- `gpt-6.1-sol-vision.json`：模型回答及请求耗时、用量。
- `gpt-image-2/raw.png`：生成的农田地膜场景图片，已实际打开检查。
- `gpt-image-2/original.bin`：未经修改的图片响应字节。
- `../chart-inferera-verified/b-plastic-overlay-s1/display.png`：复用成功背景，与真实塑料产量数据合成的展示图。
- `summary.json`：本轮全部请求结果与看图核对结论。

## 结论与范围

两种能力都可通过当前接口使用；本轮带 `codex/` 前缀的两个名称均被拒绝，去掉前缀的两个名称均实际成功。模型列表未包含 `gpt-image-2`，但真实请求成功，因此列表不能作为可用性的最终判据。

VLM 响应中的模型名为 `gpt-6.1-sol-2026-09-29`；生图响应没有返回实际模型名，记录的是请求名。此次并未独立验证服务商底层路由的模型身份。

成功图片约 27.8 秒生成；VLM 看图约 3.9 秒。只生成一张图片，合成时复用该图片，没有额外生图请求。再次运行诊断脚本已验证不会发出网络请求。密钥未保存到实验记录中。

本轮证明基础 API 调用、图像输入、图像输出和数据合成可执行。基础识图不等于设计思想提取已验证；背景与折线的合成也不等于完成原创隐喻迁移。展示图沿用既有标题，其中趋势措辞仍待正式实验文案审核。本轮不提供审美分数或论文效果结论。
