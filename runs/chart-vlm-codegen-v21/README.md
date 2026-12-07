# VLM 动态生成绘图代码：两例验证

日期：2026-11-30。A 为存档生图；B 仅接收真实数据和原始设计要求；C 在同样输入上额外接收 A 图。B/C 的绘图程序均由 VLM 逐例生成，允许一次看图修订，不手改生成程序。

- [最终图片对照](review.html)：懒加载缩略图，点击查看完整图，每次看一例。
- [结果解读](interpretation.md)：实际验证到的能力、准确性缺项、设计简化及评审误读。
- [自动汇总与评审记录](report.md)：缺失与不可用结果单独标记。
- [运行前协议](../../docs/61-vlm-codegen-pilot.md)、[输入和初始实现冻结清单](manifest.json)。
- [执行助手的非盲观察](inspection.json)、[评审质量核查](evaluation-audit.json)。
- [响应格式恢复及评审额度调整](recovery/README.md)：保留原始失败，未重复已发出的请求。

## 模型生成的最终代码

| 数据 | B：仅数据和要求 | C：额外提供生图设计 |
|---|---|---|
| 食物土地占用 | [程序](samples/b-landuse-directlib1-r1/B/refined/input/program.py) · [模型说明](samples/b-landuse-directlib1-r1/B/refined/response.json) | [程序](samples/b-landuse-directlib1-r1/C/refined/input/program.py) · [模型说明](samples/b-landuse-directlib1-r1/C/refined/response.json) |
| 全球风电 | [程序](samples/b-wind-directlib1-r1/B/refined/input/program.py) · [模型说明](samples/b-wind-directlib1-r1/B/refined/response.json) | [程序](samples/b-wind-directlib1-r1/C/refined/input/program.py) · [模型说明](samples/b-wind-directlib1-r1/C/refined/response.json) |

各组 `first/` 保存初稿，`refined/` 保存修订；`selection.json` 记录实际采用版本。程序中出现的任务专用绘制逻辑和常量来自该次模型回答，不是执行器预置模板。

## 证据范围

两例来自既有设计库，没有新增生图，不能视为全新分布上的泛化测试。两组 C 都自主选择完整程序化重绘，因此没有检验自动素材提取或复用的效果。

风电原图实际为1199×1312，B/C统一为1024×1536；B/C画布一致，但A/C外观对比受到画幅变化影响。所有图片按原比例缩小上传，未拉伸成同一画幅。

`geometry.json` 是程序自报的绘图参数，不能独立证明最终图像或读者感知准确。遮数估读来自单个模型，已有拒绝估读、超时和错误识字记录；部分MAE不能当作完整得分。没有收集人工盲评。

## 本地运行

执行器为 `scripts/vlm-codegen-v21.py`，运行使用相邻项目的 `.venv/bin/python`。已有请求读取缓存；失败请求不会静默重发。绘图程序在隔离的 Linux 用户、挂载、网络和进程命名空间内执行，运行时和输入只读，只有输出与临时目录可写；API凭据不进入执行环境。

`verification/replays/` 保存四份最终程序的独立重放输出；`verification/` 保存环境、输入一致性、历史结果完整性检查。完整文件哈希见 `artifacts-sha256.json`。
