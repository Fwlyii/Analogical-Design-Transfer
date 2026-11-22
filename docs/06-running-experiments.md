# 06 运行原型与实验

当前代码是用于检验主流程的研究原型。运行入口是 `analogy`，源码在 `src/analogy/`。

## 安装

```bash
cd ~/science/Analogy-Based
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[test]'
.venv/bin/pytest -q
```

支持 Python 3.10 及以上。这样现有环境不必升级到指南建议的 3.11。

## 模型服务

修改 `config.example.toml` 中的 `[llm]`，指定一个兼容 Chat Completions 的服务。密钥通过 `api_key_env` 指定的环境变量传入，不写进配置或日志。

本地服务使用固定别名时，更换底层权重也应更改 `cache_namespace`，避免把旧模型的缓存误当成新结果。

没有 API 密钥时，可以运行本地开源模型。下载与构建会占用数 GB 磁盘，需要 curl、cmake 和 C++ 编译器：

```bash
bash scripts/bootstrap-local-model.sh
bash scripts/local-server.sh
```

服务只绑定 `127.0.0.1:18088`。另开终端执行：

```bash
.venv/bin/analogy doctor
.venv/bin/analogy build-library
.venv/bin/analogy run --brief-file examples/brief-remaining-time.json --out runs/demo --auto
.venv/bin/analogy experiment --config config.pilot.toml --tasks 2 --repeats 1 --candidates 2 --out runs/pilot-auto
```

实验目录中的 `report.md` 是汇总表，`metrics.json` 是原始指标，`gallery.html` 展示全部候选，包括失败项。可以直接在浏览器打开 gallery，不需要运行 Web 服务。每个子目录保留提示词、模型输出、闸门记录、各档 SVG 和失败记忆。

重复实验使用新的输出目录。中断后的恢复可以重跑相同的 `experiment` 命令，或使用 `analogy resume <单次运行目录>`。输入与配置改变后不能复用原实验目录。

## 当前实现范围

| 环节 | 当前代码 |
| --- | --- |
| L1–L3 | 读取真实示例，模型多次提取、共识计算、去表面、来源记录、结构去重 |
| S1–S3 | 简报生成/读取、结构匹配、三种生成方法、失败记忆、多轮生成 |
| G1–G3 | 词汇查重、领域距离、独立上下文的文字盲解码与回译判断 |
| S5 | 模型生成单元 SVG、清理、四种模板、96/48px 的单调/差异/数量检查 |
| S6–S7 | 按盲解码结果确定性排序、设计卡片、未达标报告、完整候选画廊 |
| 实验 | direct、reference、transfer 三组；固定随机种子，打乱条件顺序；所有候选同样评测 |
| 单元/集成测试 | HTTP 模拟、缓存/预算、规则、渲染、端到端文件产物和恢复 |

尚未实现：L0 联网找图、G4 公开查新、语义嵌入模型、四角色/Elo 评审、人评、图像盲解码、色盲模拟、阈值标注校准。这些不能算作本次实验已经验证的能力。

## 对原指南的调整

1. **反猜命中只警告**：关系结构本来就可能唤起原意象，猜中不等于复制。仍禁止抽象描述直接残留具体物件名；反猜结果另外记录，不作为否决依据。
2. **G4 未配置就明确未查**：始终输出 `not_checked`，不把未执行的查新说成通过。卡片所说的通过只指本地检查。
3. **渲染不等于隐喻落地**：目前模板只绑定主标量通道。例如“两个容器守恒转移”可能被简化成一根长度条，像素测试不能证明完整关系得到保留。每份渲染记录均写明 `semantic_render_verified=false`。
4. **不按早退筛掉实验样本**：生产模式可以节省检查，比较实验则对所有可解析候选做同样的盲读和渲染，保留格式、规则和图形失败项，分别报告原始与筛后数量。
5. **不把字符相似度当原创性**：当前是无须联网的字符 n-gram 代理，不能识别所有同义改写，也不能证明新颖性。
6. **先替换再抽象**：预试验中，小模型反复把具体物件抄进抽象描述。因此 L3 先用程序将表面名词替换成“对象1”等占位符，只把处理后的关系交给抽象模型，再用原始物件名做泄漏检查。没有手工填写抽象答案，也未放宽通过阈值。

## 如何解释结果

首轮只是小样本工程预试验。生成、解码和评分使用同一个本地模型的不同上下文，并非独立模型或真人。即使某组得分更高，也不能据此宣称类比迁移已被证明优于直接生成。

“关系还原率”按各方案自行声明的映射评分，各组的映射复杂度不同，因此跨组比较时，承载数值的主元素能否被读出更有参考价值。数值渲染通过只说明代码画出了单调变化的标量；需要用户或视觉模型另行确认意象是否贴切、是否看得懂。

## 首轮结果与诊断复现

详见 [首轮报告](../reports/2026-11-16-pilot.md)。补充诊断保持候选不变，只明确盲解码的输出契约，不覆盖原分数：

```bash
.venv/bin/python scripts/diagnose-decoder.py runs/pilot-auto
```

若需要用修正后的长度模板重新渲染历史候选，可执行下面命令。已有单元 SVG 会被复用，不重新生成设计；历史版本会保留为 `render-v1.json` 和 `preview-v1.png`：

```bash
.venv/bin/python scripts/rebuild-renderings.py runs/pilot-auto
```
