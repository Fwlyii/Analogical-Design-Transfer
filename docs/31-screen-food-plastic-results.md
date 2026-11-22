# 路线 A 扩展：食物与塑料两组

日期：2026-11-20。前一份报告：[30-screen-pilot-results.md](30-screen-pilot-results.md)。代码：`scripts/screen-pilot.py`；结果：`runs/chart-screen-v6/<数据组>/`。孕产妇组用的是改动前的脚本，快照在 `runs/chart-screen-v5/implementation/`。

## 相对孕产妇组的改动

- **去掉倍数文字**：构思和生图提示词里不再出现“约 X 倍”。需求原文换成不带数字的版本，构思结果中含“倍、比值、百分比”的分句会被自动删掉，生图提示词里再加一条禁令。这次 24 张图都没有再印出倍数。
- **检验程序修了三个误报**（如实说明，规则对所有图一致）：
  1. OCR 会漏检单个小数字，例如塑料的 2 和 8。现在把图放大 2 倍再识别一次；仍然没找到、但两位评审都读对的数值，视为已印出。
  2. 塑料组的类别名就是年份，先把类别名从识别文字中去掉再提取数值，避免把“1950”和“2”连成“19502”。
  3. 来源行不参与“多余数字”检查，因为 OCR 会把“OECD”读成“0ECD”。
  另外，遮住数字时漏掉的个别小数字（如 2、8）在遮数估读中仍然可见，可能让估读稍微容易一点。

## 结果

| 数据组 | 组别 | 通过 | 平均比例误差 | 质量分 |
| --- | --- | --- | --- | --- |
| 食物碳排放 | 方案一「账单之外的代价」 | 4/4 | 7.84 | 4.88 |
| 食物碳排放 | 方案二「食物留下的长影」 | 3/4 | 6.92 | 4.75 |
| 食物碳排放 | 直接生图 | 2/4 | 13.85 | 4.56 |
| 塑料产量 | 方案一「生产线没有停」 | 0/4 | 17.29 | 4.94 |
| 塑料产量 | 方案二「增长留下了证据」 | 0/4 | 12.72 | 4.75 |
| 塑料产量 | 直接生图 | 4/4 | 5.88 | 4.81 |

## 结论

- **食物组效果很好**：两个场景方案 8 稿中 7 稿通过，质量分 4.75—5.0。“账单之外的代价”是雨夜橱窗里垂下的小票，小票长度就是排放量；“食物留下的长影”中，食物的影子长度就是排放量。数据都由场景本身承载。直接生图只有 2/4 通过。
- **塑料组的场景方案全部没通过，问题是真实的**：真实比例是 0.4 → 1.7 → 7.6 → 15 → 26 → 46 → 68 → 100，越往后增长越快；但塑料带被画成了大致匀速变长（例如读出 2 → 8 → 22 → 40 → 55 → 70 → 87 → 100），“越涨越快”丢了。另有一稿在刻度尺上多了小标记。直接生图的塑料塔反而 4/4 通过。
- **三组合起来看**：类别数据（孕产妇、食物）中，构思出的场景方案在“比例准确”和“质量分”上都好于直接生图；八个点的时间序列中，生图模型倾向于把长度画成均匀递增，场景方案反而更难画准。
- 下一步可以针对时间序列试两种办法：一是提示词里同时给出相邻差值（例如“2019 比 2010 长出的部分是 1950—1980 总和的 X 倍”）；二是对这类数据，在构思阶段优先选择能自然体现加速的载体（例如逐年加高的堆叠、膨胀的体积）。

## 食物碳排放：全部 12 张

### 方案一「账单之外的代价」：六张从共同出纸基线垂下的等宽购物小票，每种食物对应一张，展开长度与其排放数值成正比。

#### food-scene1-r1

![food-scene1-r1](assets/screen-v6/food-scene1-r1.jpg)

- 自动判定：**通过**；比例误差 sol 11.75 / opus 7.58；质量分 4.75
- 能否展示：____　一句话：____

#### food-scene1-r2

![food-scene1-r2](assets/screen-v6/food-scene1-r2.jpg)

- 自动判定：**通过**；比例误差 sol 10.27 / opus 4.08；质量分 4.75
- 能否展示：____　一句话：____

#### food-scene1-r3

![food-scene1-r3](assets/screen-v6/food-scene1-r3.jpg)

- 自动判定：**通过**；比例误差 sol 11.75 / opus 6.92；质量分 5.0
- 能否展示：____　一句话：____

#### food-scene1-r4

![food-scene1-r4](assets/screen-v6/food-scene1-r4.jpg)

- 自动判定：**通过**；比例误差 sol 6.62 / opus 3.75；质量分 5.0
- 能否展示：____　一句话：____

### 方案二「食物留下的长影」：六道从共同起始线延伸的等宽直影带，每种食物对应一道，影带长度与排放数值成正比。

#### food-scene2-r1

![food-scene2-r1](assets/screen-v6/food-scene2-r1.jpg)

- 自动判定：**通过**；比例误差 sol 2.95 / opus 12.25；质量分 5.0
- 能否展示：____　一句话：____

#### food-scene2-r2

![food-scene2-r2](assets/screen-v6/food-scene2-r2.jpg)

- 自动判定：**通过**；比例误差 sol 4.82 / opus 3.39；质量分 4.75
- 能否展示：____　一句话：____

#### food-scene2-r3

![food-scene2-r3](assets/screen-v6/food-scene2-r3.jpg)

- 自动判定：**通过**；比例误差 sol 1.19 / opus 1.75；质量分 4.75
- 能否展示：____　一句话：____

#### food-scene2-r4

![food-scene2-r4](assets/screen-v6/food-scene2-r4.jpg)

- 自动判定：**不通过：平均比例误差 14.5 > 10.0**；比例误差 sol 12.92 / opus 16.08；质量分 4.5
- 能否展示：____　一句话：____

### 直接生图：只给数据和比例要求，不做构思

#### food-direct-r1

![food-direct-r1](assets/screen-v6/food-direct-r1.jpg)

- 自动判定：**不通过：平均比例误差 18.66 > 10.0**；比例误差 sol 19.58 / opus 17.75；质量分 4.75
- 能否展示：____　一句话：____

#### food-direct-r2

![food-direct-r2](assets/screen-v6/food-direct-r2.jpg)

- 自动判定：**通过**；比例误差 sol 4.39 / opus 14.75；质量分 4.5
- 能否展示：____　一句话：____

#### food-direct-r3

![food-direct-r3](assets/screen-v6/food-direct-r3.jpg)

- 自动判定：**不通过：平均比例误差 17.5 > 10.0**；比例误差 sol 12.75 / opus 22.25；质量分 4.5
- 能否展示：____　一句话：____

#### food-direct-r4

![food-direct-r4](assets/screen-v6/food-direct-r4.jpg)

- 自动判定：**通过**；比例误差 sol 5.42 / opus 13.92；质量分 4.5
- 能否展示：____　一句话：____

## 塑料产量：全部 12 张

### 方案一「生产线没有停」：八条从同一出料线伸出的等宽塑料带，每个年份一条

#### plastic-scene1-r1

![plastic-scene1-r1](assets/screen-v6/plastic-scene1-r1.jpg)

- 自动判定：**不通过：平均比例误差 16.97 > 10.0**；比例误差 sol 19.12 / opus 14.82；质量分 5.0
- 能否展示：____　一句话：____

#### plastic-scene1-r2

![plastic-scene1-r2](assets/screen-v6/plastic-scene1-r2.jpg)

- 自动判定：**不通过：平均比例误差 17.19 > 10.0**；比例误差 sol 20.3 / opus 14.07；质量分 5.0
- 能否展示：____　一句话：____

#### plastic-scene1-r3

![plastic-scene1-r3](assets/screen-v6/plastic-scene1-r3.jpg)

- 自动判定：**不通过：平均比例误差 16.04 > 10.0**；比例误差 sol 17.51 / opus 14.57；质量分 5.0
- 能否展示：____　一句话：____

#### plastic-scene1-r4

![plastic-scene1-r4](assets/screen-v6/plastic-scene1-r4.jpg)

- 自动判定：**不通过：平均比例误差 18.95 > 10.0**；比例误差 sol 23.08 / opus 14.82；质量分 4.75
- 能否展示：____　一句话：____

### 方案二「增长留下了证据」：八条置于测量槽中的等宽塑料封装条，每个年份一条

#### plastic-scene2-r1

![plastic-scene2-r1](assets/screen-v6/plastic-scene2-r1.jpg)

- 自动判定：**不通过：平均比例误差 13.65 > 10.0**；比例误差 sol 16.6 / opus 10.7；质量分 4.75
- 能否展示：____　一句话：____

#### plastic-scene2-r2

![plastic-scene2-r2](assets/screen-v6/plastic-scene2-r2.jpg)

- 自动判定：**不通过：数值缺失或印错：460；平均比例误差 12.04 > 10.0**；比例误差 sol 11.63 / opus 12.45；质量分 4.75
- 能否展示：____　一句话：____

#### plastic-scene2-r3

![plastic-scene2-r3](assets/screen-v6/plastic-scene2-r3.jpg)

- 自动判定：**不通过：平均比例误差 12.7 > 10.0**；比例误差 sol 13.57 / opus 11.82；质量分 4.75
- 能否展示：____　一句话：____

#### plastic-scene2-r4

![plastic-scene2-r4](assets/screen-v6/plastic-scene2-r4.jpg)

- 自动判定：**不通过：多出数字：18、28；平均比例误差 12.51 > 10.0**；比例误差 sol 14.2 / opus 10.82；质量分 4.75
- 能否展示：____　一句话：____

### 直接生图：只给数据和比例要求，不做构思

#### plastic-direct-r1

![plastic-direct-r1](assets/screen-v6/plastic-direct-r1.jpg)

- 自动判定：**通过**；比例误差 sol 2.97 / opus 6.95；质量分 4.75
- 能否展示：____　一句话：____

#### plastic-direct-r2

![plastic-direct-r2](assets/screen-v6/plastic-direct-r2.jpg)

- 自动判定：**通过**；比例误差 sol 4.15 / opus 14.07；质量分 5.0
- 能否展示：____　一句话：____

#### plastic-direct-r3

![plastic-direct-r3](assets/screen-v6/plastic-direct-r3.jpg)

- 自动判定：**通过**；比例误差 sol 5.68 / opus 4.57；质量分 4.75
- 能否展示：____　一句话：____

#### plastic-direct-r4

![plastic-direct-r4](assets/screen-v6/plastic-direct-r4.jpg)

- 自动判定：**通过**；比例误差 sol 2.22 / opus 6.45；质量分 4.75
- 能否展示：____　一句话：____
