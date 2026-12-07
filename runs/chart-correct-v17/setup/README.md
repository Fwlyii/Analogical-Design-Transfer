# v17 本地环境记录（2026-11-28）

只用 CPU：所有脚本都先设置 `CUDA_VISIBLE_DEVICES=""`。本机 4 块 GPU 被其他用户占用，本任务也不需要 GPU。

## 软件（装在项目 `.venv/`）

- `torch 2.14.1+cpu`、`torchvision 0.29.2+cpu`，来源：`https://download.pytorch.org/whl/cpu`
- `transformers 5.20.2`，使用其中自带的 SAM2 实现（`Sam2Model`、`Sam2Processor`）。PyPI 上的 `sam2` 包不是 Meta 官方发布的，不使用。
- `onnxruntime 1.23.2`，用于运行 LaMa。
- 完整依赖版本见 `requirements.lock`。

## 模型权重（在 `runtime/models/`，已被 gitignore）

| 模型 | 位置 | 来源 | sha256 |
|---|---|---|---|
| SAM2.1 hiera-small | `sam2/sam2.1-hiera-small/model.safetensors` | `facebook/sam2.1-hiera-small`，revision `ee5bba1d82` | `0a4067b1…cbbc60` |
| LaMa（big-lama 的 ONNX 移植，输入固定为 512×512） | `lama/LaMa-ONNX/lama_fp32.onnx` | `Carve/LaMa-ONNX` | `1faef530…68d6` |

本机连不上 GitHub 和 huggingface.co，权重经由 `https://hf-mirror.com` 下载。

重新下载的方法：

```bash
export HF_ENDPOINT=https://hf-mirror.com HF_HOME=$PWD/runtime/models/hf-cache
.venv/bin/hf download facebook/sam2.1-hiera-small config.json model.safetensors preprocessor_config.json processor_config.json --revision ee5bba1d82 --local-dir runtime/models/sam2/sam2.1-hiera-small
.venv/bin/hf download Carve/LaMa-ONNX lama_fp32.onnx --local-dir runtime/models/lama/LaMa-ONNX
```

## 测速（`speedtest.py`，5 张 v14 开发集图，CPU 64 线程）

- 两个模型加载共 6 秒。
- SAM2 分割每张 0.9–1.1 秒。
- LaMa 修补每块（512×512）4.8–11.8 秒。
- 达到方案中“每张本地处理 ≤ 60 秒”的要求。

两个模型的输出都已目视检查过，结果正常。测速时用的是手工给的固定框，只为测时间；`speedtest/` 中的图片不作为任何实验证据。
