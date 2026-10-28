# Analogical Design Transfer

参考驱动的类比设计迁移研究。目标是从优秀设计中提出可迁移的创意机制，再根据新数据生成新的意象、构图与表达，并通过试设计反馈进行选择和修正。

仓库包含实验代码、研究方案、来源记录、合成数据、模型输出、失败记录和 HTML 效果图。GitHub 上的状态是提交时的快照；服务器后台后续产生的结果需要再次提交才会同步。开发实验与程序修正重放分开存放，模型自评不等于独立人工结论。

## 查看与运行

先下载或克隆仓库。已生成的 `report.html` 为图片内嵌离线报告，可以直接在浏览器打开；`gallery.html` 需要保留同目录下的图片与数据。GitHub 文件页面本身不会执行 HTML。

当前绘制与检查代码需要 Python 3、`requirements.txt` 中的 Python 包，以及系统 `rsvg-convert` / librsvg（Debian/Ubuntu 对应 `librsvg2-bin`）。

```bash
python3 -m pip install -r requirements.txt
cd experiments/analogy-transfer
python3 source/analogy/verify.py
```

以上只运行本地工程检查，不调用模型。启动新的模型实验还需要自行安装并登录 Codex CLI；使用新的运行标识保存结果：

```bash
ANALOGY_RUN=my_new_run python3 source/analogy/run.py --max-hours 24 --call-cap 900 --repetitions 2
```

保存的历史批次不要覆盖。`source/run-analogy-background.sh` 保留了本次服务器批次的截止时间，用于其他日期的新实验时请采用上面的显式参数命令。

## 常用入口

| 想查看的内容 | 文件 |
|---|---|
| 完整研究思路 | [PLAN.md](experiments/analogy-transfer/PLAN.md) |
| 当前后台实验、时间估计及验收说明 | [EXECUTION.md](experiments/analogy-transfer/EXECUTION.md) |
| 绘制问题与修正说明 | [CORRECTIONS.md](experiments/analogy-transfer/CORRECTIONS.md) |
| 实时进度、心跳及预计结束时间 | [status.json](experiments/analogy-transfer/build/transfer_search_v2/status.json) |
| 修正版实时效果图 | [gallery.html](experiments/analogy-transfer/build/transfer_search_v2/gallery.html) |
| 修正版结果汇总 | [RESULTS.md](experiments/analogy-transfer/build/transfer_search_v2/RESULTS.md) |
| 已完成的六条件首批效果图 | [report.html](experiments/analogy-transfer/build/transfer_search/report.html) |
| 同一批设计的绘制修正前后诊断 | [重放图集](experiments/analogy-transfer/build/compatibility_replay/gallery.html) |
| 已冻结的首批闭环实验离线报告 | [report.html](experiments/analogy-transfer/build/mechanism_transfer/report.html) |
| 上一次实验的完整效果图 | [旧实验报告](experiments/analogy-transfer/source/showcase-site/dist/analogy-experiment-report.html) |
| 相关工作与逐项证据 | [LITERATURE.md](experiments/analogy-transfer/LITERATURE.md) |
| 全部材料与历次实验索引 | [实验工作区说明](experiments/analogy-transfer/README.md) |

实时图集随运行更新；离线报告在每轮结束或保存检查点时更新。早期报告可能只有参考机制卡，必须结合页内完成数量判断进度。

## 目录结构

```text
Analogical Design Transfer/
├── README.md
└── experiments/
    └── analogy-transfer/
        ├── *.md               # 方案、文献、协议与历史结论
        ├── source/
        │   ├── analogy/       # 当前双入口与反馈搜索实现
        │   ├── intent/        # 上一次意图迁移实现及数据
        │   └── showcase-site/ # 上一次报告页面源码和离线成品
        ├── assets/            # 公开参考图、来源相关素材、字体
        ├── build/
        │   ├── transfer_search_v2/ # 修正模板上下文后正在执行
        │   ├── transfer_search/    # 已停止的六条件首批及修正诊断
        │   ├── compatibility_replay/ # 固定旧设计的程序诊断
        │   ├── mechanism_transfer/ # 已停止并冻结的首批闭环实验
        │   ├── intent_transfer/    # 上一次意图迁移实验
        │   ├── codex_batch/        # 早期 Codex 方案实验
        │   └── ...                 # 初期离线试验与报告构建产物
        └── cache/             # 文献/网页/处理缓存
```

将已有实验工作区整体迁入 experiments/analogy-transfer，是为了保留程序的相对路径、冻结输入摘要和历史证据。其内部文件不是多份重复项目。

## 查看后台任务

tmux 会话名仍为 `analogy-closed-loop`。切换到实验目录后查看：

```bash
cd experiments/analogy-transfer
tail -f build/transfer_search_v2/worker.log
cat build/transfer_search_v2/status.json
```

停止和恢复方式见 EXECUTION.md；已有队列运行时不要重复启动。第二次修正版于 2026-10-28 13:24:16（北京时间）独立启动，沿用原硬截止时间；六条件首批已保存检查点。

外部参考项目为 [ideation-v2](https://github.com/diamonddai/ideation-v2)，其仓库与复现试跑不包含在本仓库。本项目结果不与参考项目的实验结论混用。参考图的作者、来源链接及字体许可证保留在素材与实验记录中。
