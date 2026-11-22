# 扩大规模实验方案：新增 10 组数据

日期：2026-11-21。运行前写定。流程同 [36-safety-aware-pipeline.md](36-safety-aware-pipeline.md)，判定规则和成功标准同 [34-formal-pilot-protocol.md](34-formal-pilot-protocol.md)。结果在 `runs/chart-formal-v11/`，冻结代码在 `implementation/`。

## 新增数据（均来自 Our World in Data，原始文件在 `data/chart-sources/`）

| 编号 | 数据 | 类型 |
| --- | --- | --- |
| b-co2pc | 六国人均二氧化碳排放（2025） | 类别 |
| b-lifeexp | 六国出生时预期寿命（2023） | 类别 |
| b-internet | 六国互联网普及程度（2024/2025） | 类别 |
| b-renew | 六国电力中的可再生能源份额（2024/2025） | 类别 |
| b-landuse | 六种食物每千克所需土地 | 类别 |
| b-co2world | 全球二氧化碳年排放 1950—2020 | 时间，上升（按规则判为加速） |
| b-lifeworld | 全球预期寿命 1950—2020 | 时间，上升放缓 |
| b-poverty | 全球极端贫困占比 1990—2025 | 时间，下降加快 |
| b-literacy | 全球成人识字率 1985—2020 | 时间，上升放缓 |
| b-meat | 全球肉类产量 1961—2023 | 时间，上升（按规则判为加速） |

为了不与“禁止百分比”的规则冲突，百分比类指标改用“每 100 人中……”这类单位。

## 相对第二次正式实验的改动（运行前确定）

- **第二评审事先指定为 `deepseek/deepseek-v4-pro`**，理由见 [39-deepseek-flash-vs-pro.md](39-deepseek-flash-vs-pro.md) 和研究者盲评。输出上限 32000 token，等待上限 600 秒，运行中不修改。
- **修正 `trend_rule`**：原来只区分上升和下降，现在区分四种趋势形状，各自给出匹配的载体示例。原五组数据都不涉及新增的两种情况，不受影响。
- 需求文件新增 `plain_message`、`context`、`allowed_numbers` 字段，替代原来写死在代码里的表。
- 三种做法和稿数不变：每组 library 6、free 6、direct 4，共 160 张。

## 分析

- 新 10 组单独报告，并与原 5 组（第二评审换成 Pro 的版本，见 docs/39）合并成 15 组报告。合并部分注明原 5 组的 Pro 评审是事后补做的。
- 研究者精简盲评：每组挑最喜欢的 3 张和最不能接受的 1 张。
