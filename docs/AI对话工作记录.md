# AI 对话工作记录

> 对应 Codex 对话：“评估类比设计迁移并规划自动工作流”（会话 ID `01a1e345-c5e9-7bb0-aa7c-3f4fc8a2cc64`）。
> 时间跨度：2026-11-16 至 2026-11-20。工作区：`/home/wenli/science/Analogy-Based`。
> 中断原因：对话上下文过长，模型请求超过接口 16 MB 上限（`413 Payload Too Large`）。11-19 14:29 之后的“接续 Claude 继续完成以上任务”和 11-20 的“你好”都因这个错误没有得到回复。第四轮实验停在“已生成图片、尚未评审”这一步。

## 1. 研究想法与定位

- **起点**：参考 `diamonddai/ideation-v2` 的全自动工作流思路。用户提出，从优秀设计中提炼隐喻思路（例如“蒲公英表示时间”），再迁移到新的主题和数据上，即把隐喻包装成“类比设计迁移”。要求不能原样照搬别人的作品。
- **查新结论**：抽象图式、远领域类比、隐喻信息图都有先行研究，例如 Guo et al. CHI 2026 *Unpacking Visual Metaphors in Infographics*、Infomages、ChartSpark、MetaGlyph，参见 `docs/references.md` 和 `docs/15-chart-metaphor-transfer-plan.md`。用户确认方向相近也没关系，**贡献点放在“端到端自动化流程 + 闭环修正 + 全程留痕”**。
- **目标的演变**：
  1. 第一阶段（11-16）：抽象关系结构迁移，产出 48px 图标或六帧 SVG。
  2. 第二阶段（11-17）：不含数据的隐喻海报，见 `docs/13`、`docs/14`。
  3. 第三阶段（11-18 起，当前方向）：**带真实数据、兼具设计感和信息量的隐喻图表或海报**。用户举的例子是：用孕妇插画作主体，数据沿人物轮廓排布。普通柱状图太简单，不符合要求。

## 2. 时间线

### 11-16：方案设计、guide 和第一批实验（v1–v6）

- 在 `~/science/Analogy-Based` 建立项目，最初误放在 coursework 目录，之后已迁移。产出可行性分析、流程、原创性闸门、评估和路线图（`docs/01`–`05`），以及给编码模型的实现规范 `guide/`（含 `09-exemplar-search.md`，用于自动上网搜参考图）。
- 编写原型代码（`src/`、`scripts/`、`tests/`），流程包括建库、direct/reference/transfer 三种生成方法、本地闸门、SVG 渲染和报告。
- **首轮**：本地 Qwen2.5-3B，见 `reports/2026-11-16-pilot.md`。提取和评估质量差，没有完整通过的候选。
- **Sol 预试验**：根据用户要求改用会话内 `codex/gpt-6.1-sol`。因为本机没有 API Key，搭建了“文件桥”：Python 导出请求，子代理写回 JSON，见 `docs/07`、`reports/2026-11-16-sol-pilot.md`。12 个候选的完整检查通过数为 0/12。
- **v3–v6**：Claude 写了执行方案（`docs/08`），之后按 v4/v5/v6 guide（`docs/09`–`12`）迭代。主要修复包括同义词误判、帧零歧义、遮罩可见性和堆叠贴合等问题。v3 的完整通过数为 3/12，全部来自“会员等级”层叠布局。v4–v6 的物件身份识别率始终很低（v6 新旧组都只有 1/12），完整合格数为 0。报告见 `reports/2026-11-16-sol-v3.md` 至 `sol-v6.md`，人工复核材料在 `reviews/2026-11-17-v6/`。
- **结论**：小图标、程序拼装的路线很难表达物件身份和隐喻，因此转向海报和图表。

### 11-17：用户亲自梳理流程，转向隐喻海报

- 用户给出三步：①提取有设计感、有隐喻的参考图思路，建成库；②有新需求时从库里检索或发散；③生成美观的类比设计图。
- 已确认的要求：以海报类图片为主，审美要求高；由 AI 打分，人可以部分介入；产出用于研究论文；生图使用 GPT image 模型；由用户一人做初评；参考图自动搜索；标题不强求统一。
- 产出 `docs/13-poster-metaphor-pipeline.md`（细化流程，包括“思路近、外观远”的原则和换层规则）和 `docs/14-poster-pilot-execution-plan.md`。

### 11-18：转向带真实数据的隐喻图表

- 用户补充了 DesignSpace 论文中的叠加、融合、替换、并置等方式。要求建库时提取“哪一层可以替换”（例如背景照片可以换），库里没有的就自行构思，最后用生图模型出图。
- 确认产出**带真实数据的图表**，采用“代码画数据 + 生图模型画意象”的混合路线。方案见 `docs/15-chart-metaphor-transfer-plan.md`。
- 实现 `chart-m1`（三种路线：overlay/replacement/fusion），共 84 项测试。当时会话里的内置生图工具不可用，所以没有生成图片，见 `runs/chart-m1-runtime-fix/image-tool-diagnostic.md`。

### 11-19 上午：整理文档、发布、接入 API

- 输出一页正式流程说明并细化为 `docs/16-experiment-overview.md`，已推送到 `https://github.com/Fwlyii/metaphor-design-lab.git` 的 `findidea/16-experiment-overview.md`（commit `0fac727`）。注意：文档里指向 doc 15 的相对链接在远端无效。
- 用户提供 Inferera 接口（`https://api.inferera.com/v1`）。实测要求模型名**不带 `codex/` 前缀**：VLM/LLM 用 `gpt-6.1-sol`，生图用 `gpt-image-2`。密钥保存在 `.secrets/inferera-api-key`（权限 600，已加入 gitignore），**不得写入文档**。配置见 `config.image-inferera.toml`，过程见 `docs/17-inferera-smoke-test.md`。

### 11-19：四轮小规模图表实验

| 轮次 | 文档 / 目录 | 做法 | 主要结果 |
| --- | --- | --- | --- |
| 第一轮 | `docs/18`，`runs/chart-transfer-mini/` | 塑料产量 3 张、食品排放 2 张 | 流程能跑通，但“隐喻偏弱”：素材只是外观，没有呈现关系 |
| 第二轮 | `docs/19`、`docs/20`、`docs/21`（嵌图人工评审），`runs/chart-relations-v2/` | 同一份食品数据，比较普通 / 换素材 / 保留关系三种条件，共 8 张 | 48 个数值全部读对；纸条隐喻评分依次为 1/2/3，说明“关系”有作用。但最高只有 3/5，美观度没有提升，画面停留在“柱状图 + 图标”的并列层次 |
| 参考库重建 | `docs/22-reference-library-review.md` | 在 Information is Beautiful Awards 2013–2024 的 1017 件作品中粗筛 136 件，逐张整理成思路卡 | 模型建议保留 91 张、待定 19 张，其中 55 张沿轮廓排布数据。用户复查后认可，最终 110 张进入参考库 |
| 第三轮 | `docs/23`、`docs/24`（30 张图的盲评页）、`docs/25`，`runs/chart-figurative-v3/` | 110 张参考卡归纳为 12 种套路；三组数据（孕产妇死亡率、食品碳排放、塑料产量）× library/free/direct，并比较“骨架引导”和“直接成图” | 模型评审中，“参考库 + 骨架”的整体胜率为 0.85，最高；直接生图最美观（0.82），但信息最弱。问题：28/30 张有模型自行添加的刻度或推算文字错误；方案还没有做到“沿轮廓排布”；评审来自同一模型 |
| 第四轮（进行中） | `docs/26-contour-pilot-protocol.md`，`runs/chart-contour-v4/`，`scripts/contour-pilot.py` | 新增 contour 骨架：先生成主体剪影，程序提取轮廓，沿外缘按比例画射线，再交给生图模型重绘。禁止生图模型自加文字和数字；4 个条件 × 3 组数据 × 2 次重复；第二评审使用 `claude-opus-4-7`；增加“遮数估读” | **已生成 6 张剪影、骨架和 24 张海报；尚未评审，也没有结果报告** |

### 关键讨论结论（11-19）

- **“隐喻偏弱”**：画面只借用了物件的外观（例如羽绒纹理），没有画出隐喻所需的关系（例如“覆盖、保温、热量散不出去”）。读者能看懂数值，却看不出为什么要用这个物件。
- **流程问题**：输出形式固定得太早；从构思到生图提示词时，关系信息丢失了；最初的参考库只有一篇论文里的 3 张小图，筛选按“图表类型兼容”而不是“设计好坏”，提取也只停留在表面位置关系。
- **主题与数据的结合层次**：并列 → 叠加 → 融合（沿轮廓或在主体内部）→ 替换（主体本身就是数据）。用户想要第 3、4 层。
- **用户确认**：数据大致准确即可；人工可以前期投入，但大样本阶段必须由模型自动完成；参考图由模型上网搜集，用户做二次复查。

## 3. 当前状态与下一步

1. **完成第四轮评审**：对 `runs/chart-contour-v4/images/*/raw.png` 的 24 张图做单图评审、遮数估读、程序测量射线偏移和两两比较。由 `gpt-6.1-sol` 和 `claude-opus-4-7` 各评一遍。可以从 `scripts/contour-pilot.py` 中 `--stop-after generate` 之后的阶段继续，先确认脚本支持断点续跑，避免重复花钱生图。
2. 按 `docs/26` 事先设定的成功标准写出 `docs/27-contour-pilot-results.md`，并生成嵌图人工盲评页（沿用 `docs/24` 的格式）。
3. 用户对第三轮（`docs/24`）的盲评尚未收集，可以和第四轮一起评审。
4. 新开对话时**不要把大量图片读入上下文**，这正是本次请求超过 16 MB 的原因。看图时先拼成缩略总览，或者交给子代理处理。

## 4. 协作约定（新对话请沿用）

- 只在 `/home/wenli/science/Analogy-Based` 工作，Python 使用 `.venv/bin/python`，用中文沟通，讲解要通俗。
- 用户不喜欢反复确认，希望直接执行并给出看得见的结果。需要人工评审时，把图片直接嵌入 Markdown。
- 不改动已冻结的实验目录和历史结果；每轮实验先冻结实现，再推理；如实报告失败结果。
- 生成和评审在不同上下文中进行；评审尽量用不同供应商的模型。
- 不提交或推送代码，除非用户明确要求；密钥不得出现在任何文档、日志或命令参数中。

## 5. 新对话进展（11-20）

- 第四轮 24 张图做了随机编号的预览与盲评页：`docs/27-contour-human-review.md`（编号对照在 `runs/chart-contour-v4/review/key.json`）。用户最满意 M2—M7，认为整体设计感还可以，不喜欢纯柱状的图。
- 第四轮评审已用 `setsid` 在后台重新启动，日志为 `runs/chart-contour-v4/review-run-2.log`。第一次启动的进程随终端会话结束而终止，6 条中断的请求记录移到了 `calls-aborted-0108/` 留档。
- 发现第四轮轮廓重绘后射线长度不再按数值比例。随即做了“先画插画、后由程序叠数据”的孕产妇小测试，结果见 `docs/28-overlay-probe-results.md`：数据准确性解决了，但插画过于简单、美观度下降。新增函数 `extract_subject`、`overlay_contour_data`、`_crossings`（在 `src/chartmeta/contour.py`），以及对应测试。
- 第四轮评审完成，结果见 `docs/29-contour-pilot-results.md`：轮廓条件未达到成功标准；模型评审最偏好用户不喜欢的条形骨架组，与人的偏好明显不同。
- 先画后叠的 v2（更丰富的插画）结果补在 `docs/28` 后半部分：数据仍准确，但叠加的线条和文字显得突兀，没有超过 M6、M7。提出两条路线：A 生成—检验—筛选；B 程序定形状、模型填材质。
- opus 评审通过 Inferera API（`/chat/completions`，模型 `claude-opus-4-7`）调用，不是当前对话的模型。
- 路线 A（生成—检验—筛选）孕产妇组完成，见 `docs/30-screen-pilot-results.md`。新增 `src/chartmeta/screen.py`（OCR 核对数值、遮数、判定），以及 `scripts/screen-pilot.py`，安装了 `rapidocr-onnxruntime`。方案一“同一道门，不同门槛”4/4 通过（修正判定），比例误差 4—6 个百分点，质量最高。原始判定因提示词自带倍数文字导致 12 张全部不合格，已如实记录。
- 路线 A 扩展到食物和塑料两组，见 `docs/31-screen-food-plastic-results.md`（结果在 `runs/chart-screen-v6/`）。倍数文字已从提示词中去掉，24 张图都没有再出现。检验程序修了 OCR 的三个误报。食物组场景方案 7/8 通过；塑料组场景方案 0/8，原因是长度被画成匀速递增，丢了“越涨越快”，直接生图 4/4 通过。
- 塑料组改进见 `docs/32-plastic-acceleration-results.md`。新增 `anchor_text`（程序自动写比例参照）、`acceleration`（检查加速是否画出），脚本加了 `--variant anchor|accel` 参数，结果在 `runs/chart-screen-v7/`。参照关系能把误差从约 17 降到约 9，但加速仍多半画不出；改用“台阶”载体后加速画出来了（误差 4—6），代价是质量分降到约 4.2。结论：时间序列要选形状本身能表达趋势的载体。
- 新数据验证见 `docs/33-typed-carrier-results.md`（新数据为太阳能发电、儿童死亡率，需求文件 `data/chart-briefs/b-solar.*`、`b-child.*`，结果在 `runs/chart-screen-v8/`）。构思规则改为按数据类型自动生成（`trend_rule`、`CATEGORY_RULE`）。儿童死亡率组场景方案 7/8 通过，直接生图 1/4。太阳能组按原规则 0/12，原因是“加速比”指标在前几个点极小时不稳定；事后提出的“后半段变化占比”指标仅作参考，下一轮需要事先固定指标并用人工评审校准。
- 用户评审第 33 轮：太阳能组能看出加速，场景方案更有设计感；儿童死亡率组整体好看，只有 child-scene2-r3 不太美观。决定下一轮改用“后半段变化占比”作为趋势指标。
- 正式实验（`docs/34-formal-pilot-protocol.md`，脚本 `scripts/formal-pilot.py`，结果 `runs/chart-formal-v9/`，冻结代码在 `implementation/`）：构思完成，生图 78/80 成功（b-child-free1-r3 返回 400，b-child-direct-r4 返回 401）。评审开始时 **Inferera 密钥被停用**（“this key is not enabled”），312 次评审调用全部返回 401。被拒绝的记录、无效的 results 和日志、两张失败图的记录都移到了 `runs/chart-formal-v9/aborted-401/`。密钥恢复后重跑 `.venv/bin/python scripts/formal-pilot.py --execute` 即可：构思和已生成的图读缓存，两张失败图各重试一次，评审重新调用。
- 盲评文档已生成：`docs/35-formal-human-review.md`（78 张，编号对照在 `runs/chart-formal-v9/review/key.json`，生成脚本 `scripts/formal-review-doc.py`）。补齐两张图后需重新生成。
- 已知漏洞：数字核对只查阿拉伯数字，中文数字写的说法（例如 C10 的“超过五百万名儿童”）查不出来，报告里需注明。
- 用户说明上次是图片安全审核导致密钥被停用（AIHubMix 邮件，tid 对应 b-child-free1-r3，原因是构思把“家长与儿童”画进了儿童死亡率海报）。改用 work.thuvis.org 接口（`config.thuvis.toml`，密钥在 `.secrets/thuvis-api-key`）。新流程见 `docs/36-safety-aware-pipeline.md`：构思加入安全规则（`SAFE_DESIGN`）；DeepSeek 预审只改写高风险的提示词；生图加熔断（被安全系统拦截或 401/403 时全部停止）；第二评审改为 `deepseek/deepseek-flash`（输出上限 16000）。
- 第二次正式实验结果见 `docs/38-formal-v10-results.md`，盲评页 `docs/37-formal-v10-human-review.md`。80 张全部生成，0 拦截、0 改写。合格率：library 63%、free 50%、direct 50%；sol 胜率 library 0.78，DeepSeek 0.50。DeepSeek 在 22 张图上判“形状矛盾”，是最大的淘汰来源，且与其自己的遮数估读不一致，需要用人工盲评校准。盲评文档的图片目录已改为按运行区分（v9 的在 `assets/formal-review/`，v10 的在 `assets/formal-review-v10/`）。
- 第二评审改用 DeepSeek Pro 的校准分析见 `docs/39-deepseek-flash-vs-pro.md`（`scripts/combine-reviewers.py`，结果 `runs/chart-formal-v10/reviewer-comparison.json`）。Pro 只判 6 张“形状矛盾”且理由都成立（Flash 判 22 张，其中 13 张与它自己的估读矛盾）；换成 Pro 后合格率：library 90%、free 63%、direct 65%。Pro 每次约 138 秒，需要设置 32000 token 输出上限和 600 秒超时。formal-pilot.py 新增 `--reviewers --review-tokens --review-timeout --results` 参数。注意：改 max_tokens 会让已有缓存失效。
- 用户盲评 v10：整体满意，孕产妇组觉得不错的有 M03—M09（只看了部分图，不代表其他图不好）。这 7 张 Pro 全部判合格，Flash 误淘汰 3 张，支持改用 Pro。用户同意继续推进扩大规模。
- 扩大规模实验已在 tmux 会话 `scaleup` 中运行（方案 `docs/40-scale-up-protocol.md`，启动脚本 `runs/chart-formal-v11/run.sh`，日志 `runs/chart-formal-v11/run.log`）。新增 10 组数据（需求文件 `data/chart-briefs/b-co2pc` 等），第二评审事先指定为 DeepSeek Pro。修正了 `trend_rule` 四种趋势形状的示例。160 条提示词预审全部低风险。查看进度：`tmux attach -t scaleup`（按 Ctrl+B 再按 D 退出，不会中断运行）。
- 扩大规模实验完成（2026-11-22），结果见 `docs/42-scale-up-results.md`，精简盲评页 `docs/41-scale-up-human-review.md`（只放每组总览，编号如 CP01、PV16）。160 张全部生成，0 拦截；评审重试一次后全部成功。新增 10 组合格率：library 77%、free 67%、direct 68%；15 组合计：81% / 66% / 67%。两两比较中 sol 偏好直接生图（0.75），Pro 认为 library 与 direct 持平（0.65）。结论：参考库让合格率更高、更稳，但“哪张最好”模型意见不一，需要人工盲评。`formal-review-doc.py` 新增 10 组的编号，支持 `--brief` 精简模式。
- 修正检查 bug：`check_numbers` 把“84.0”和“84”视为相同（之前判为多余数字）。受影响的 6 张全是直接生图；修正后新增 10 组 direct 从 27/40 升到 33/40（83%），15 组合计 library 81%、free 66%、direct 77%。结论改为：参考库稳定好于自由构思，但没有稳定好于直接生图；直接生图也用了载体、比例、可读性规则，目前起主要作用的是流程规则本身。
- 贡献拆分实验完成（方案 `docs/43-ablation-protocol.md`，结果 `docs/44-ablation-results.md`，脚本 `scripts/raw-direct.py`、`scripts/ablation-analysis.py`，数据 `runs/chart-raw-v12/`）。15 组合格率：原始直接生图 10%、规则化直接生图 77%、自由构思 66%、参考库构思 81%。原始直接生图主要败在自加坐标刻度和推算数字（不算这一项时为 75%）。两两比较：直接生图胜过两种构思，参考库胜过自由构思。结论：最大贡献是流程规则加自动筛选；构思这一步本身不帮忙；参考库在构思路线内部有帮助。下一步建议：规则化直接生图加参考库套路。
- 汇报稿：`docs/45-工作汇报.md`（从零开始的思路、演变、结果、贡献、局限和下一步计划，附可用于幻灯片的示例图路径）。
- 实验流程详解（已重写，配图）：`docs/46-实验流程详解.md`，图片在 `docs/assets/explainer/`，由 `scripts/build-explainer-figures.py` 生成。
- 2026-11-22：整理并推送到 GitHub 仓库 `Fwlyii/Analogical-Design-Transfer` 的 main 分支（本地克隆在 `~/science/Analogical-Design-Transfer`）。新 README 保留了探索过程，`docs/README.md` 是按阶段分类的文档索引，`pre/index.html` 是带 17 道互动小测的学习网页。仓库中的实验大图已转成预览 JPG，没有提交原始返回文件、本地环境、密钥和 `runtime/`；参考作品只保留审阅尺寸。远程原有的 10 月原型移到了 `archive/2026-10-prototype/`。推送前用两个密钥的实际值做了全文扫描，没有命中。
- 2026-11-22：用户反馈上一轮问题（参考库思路不够多、组数少有偶然性、参考库构思的图单调），确定优先级：数据准确是底线但允许肉眼看不出的轻微误差，在此基础上追求设计感；参考库由 AI 自行上网筛选；人工只做大致预览。
- 第一步改进实验：参考库 2.0（`scripts/library-v2.py`，`library/reference-v2/`：5460 件 → 204 件 → 25 种套路，预览 `docs/48-reference-v2-preview.md`）；放宽版规则；趋势判断改为比较首尾三分之一的变化幅度，新增“匀速”一类。方案 `docs/47`，结果 `docs/50`，人工预览 `docs/49`，数据 `runs/chart-design-v13/`。结果：上一轮参考库构思的设计感胜率确实最低；设计感提升主要来自放宽规则，参考库 2.0 主要带来多样性（条形类 47% → 25%）；参考库 2.0 构思三条标准都达到（合格率 70%）；直接生图 + 参考库 2.0 主要败在自加坐标刻度（43%）。`vision_api` 新增 `parse_answer`，可解析模型把内容包在格式说明里的回答，并支持 `example` 参数给出答案示例。
- 修补轮 v14（`docs/51`，`runs/chart-design-v14/`）：提示词明确禁止坐标轴和刻度，要求最小值可见、时间顺序连续。三种做法合格率 85% / 87% / 80%，自加刻度从 13 张降到 0。随后启动扩大规模实验 v15（`docs/52`，tmux 会话 `v15`，`runs/chart-design-v15/`）：新增 15 组数据（`data/chart-briefs/b-water` 等），本轮新跑 25 组共 400 张，与 v14 合并成 30 组，分析脚本 `scripts/scale-v15-analysis.py`。
- 2026-11-23：扩大规模实验 v15 完成（结果 `docs/53-scale-v15-results.md`，人工预览 `docs/54-scale-v15-preview.md`，预览图由 `scripts/scale-v15-preview.py` 生成）。400 张全部生成，0 次拦截；重试一次后，仍有 11 条遮数评审因 502 失败，3 条设计感对比因 JSON 无效失败，均已留档。30 组合格率：直接生图 69.2%、直接生图 + 参考库 2.0 76.7%、参考库 2.0 构思 64.4%（时间序列只有 52%）。设计感对比：参考库构思显著最弱；直接生图加参考库后设计感与直接生图没有显著差别；条形类占比 33% → 17.5% / 14.7%。三条标准中只有“多样性”达到。核对 27 张只因“多出数字”被判不合格的图，其中 20 张是 OCR 误报（把“｜”读成 1、把数字连在一起读），修正后为 72.5% / 80.6% / 69.4%（补充数字，不改正式结果）。结论：主方法定为“直接生图 + 参考库 2.0”，参考库构思降为对照组。
- 2026-11-23：修补轮 v16 完成（方案 `docs/55`，结果 `docs/56`，脚本 `scripts/design-v16.py`、`scripts/patch-v16-analysis.py`）。新增修正版数字核对 `check_numbers_agreed`（`src/chartmeta/screen.py`，含测试）和本地重判脚本 `scripts/rescore-numbers.py`。用修正版重判后：直接生图 72.5%、直接生图 + 参考库 2.0 80.6%。修补版 77.2%：形状矛盾和趋势问题减少，但比例误差上升，Pro 判它设计感显著落败（8–21）。结论：规则不是越多越好，主方法保持 v15 的做法。
- 2026-11-23：完成导师汇报 PPT `docs/ppt/类比设计迁移-阶段汇报.pptx`（22 页，由 `scripts/build-ppt.py` 生成，图表来自 `scripts/build-ppt-figures.py`），同目录有 PDF 预览和讲稿 `docs/ppt/讲稿.md`（已写入每页备注）。核对时修正了三处数字：对照实验二为 480 张图（原写 780）；安全事故后生成的图约 1,040 张（原写 1,300+）；参考库带来的形式种数增加约一半（原写一倍）。
- 2026-11-27：写定设计稿代码修正实验方案 v17（`docs/57-code-correction-protocol.md`）。思路：生图成图当设计稿，代码用分割、伸缩、背景修补把数据元素改成真实比例，修不了就放弃、保留原图。开发集用 v14 的 5 组，测试集用 v15 主方法 150 张，原图与修正图同批重新评审、逐张配对。本地处理只用 CPU（4 块 GPU 都被其他用户占用，且本任务规模不需要 GPU）。
- 2026-11-28：v17 本地环境就绪（`runs/chart-correct-v17/setup/README.md`）。CPU 版 torch 2.14.1，SAM2.1 hiera-small 使用 transformers 5.20.2 自带实现，LaMa 使用 ONNX 版；权重经 hf-mirror 下载到 `runtime/models/`，sha256 已记录。测速：SAM2 每张约 1 秒，LaMa 每块 5–12 秒。原有 152 项测试全部通过。
- 2026-11-28：v17 第 1 阶段开发（开发集 v14，不影响测试集）。新增 `src/chartmeta/correct.py`（测量、定目标、三段伸缩/整体缩放、LaMa 修补、自检，含 `tests/test_correct.py` 10 项）和 `scripts/correct-v17.py`。40 张可能属于容易类的图经 sol 解析，12 张因透视或载体归为困难类跳过；其余 28 张：修正 21、无需修改 6、自检失败放弃 1。修正图的代码测量比例误差平均 4.28 → 0.81，改动面积平均 5.5%，每张约 28 秒。开发中修了两处：改动区记录漏掉羽化边缘（导致“改动区外像素一致”误判失败），以及解析把载体词表误填进 missing。对照页 `runs/chart-correct-v17/dev/review.md`。
- 2026-11-28：研究者查看开发集 28 组修正前后对照（`runs/chart-correct-v17/dev/review.html`），认为修改痕迹不明显，容易类的代码修正可行。
- 2026-11-30：在 `/home/wenli/science/Analogical-Design-Transfer` 接续“梳理项目想法与实验演变”（会话 `01a227ca-3c7d-7c43-a077-14a687d63ae1`）。当前目标固定上游思路库，验证末端代码的价值。v18 已完成24张 A/C 预评，但仅3张实际修改，覆盖不足；B 的图片编辑入口尚不可用。
- 2026-11-30：接续 v19 三张素材分层组装开发样例（金钱/水位/灯杆），保留已生成的首次 A/C 输出。`/responses` 编辑探测 HTTP 200 但未返回图像，B 缺项，不以重新生图代替编辑。补充开发观察、串行独立模型预评及报告，对照入口 `runs/chart-asset-assembly-v19/review.html`，结果入口同目录 `report.md`；实际评审完成数以报告为准。
- 图片处理约定：本会话只读取一张缩略总览；远端评审每次1张，外观对比至多2张，长边不超过1200像素，串行并缓存；网页用约40–50KB的懒加载缩略图，原尺寸按需打开。后续接续先读 `summary.json` 和 `report.md`，不要批量读取原图或会话中的图片载荷。
- v19 本地验证：23项相关测试通过，三张源图与数据哈希未变，保存的场景与素材可逐像素重渲染 C。金币较接近原稿；水位存在旧边界；灯杆存在明显断裂。工程精度不等于成图准确，暂不宣称路线胜出。当前仓库没有 `.venv`，运行复用 `/home/wenli/science/Analogy-Based/.venv/bin/python`。
- v19 本轮收尾：9项模型预评完成8项（遮数5/6、外观3/3），水位原图两次HTTP 502后停止重试，记录分别保留在 `calls/review/` 和 `calls/review-retry-1/`。金币 A/C 估读 MAE 为2.63/3.92、美观4/4；水位 C 的MAE为0.76、A缺失，美观3/3；灯杆MAE为3.22/4.02、美观4/3。两个可配对样例的误差都升高，不能宣称代码改善最终成图准确性。外观偏好原图2例、打平1例，仅为开发预评。新增错误记录和缩图测试后共25项通过。下一步应先修分层边界与部件连接，另存开发版本；B编辑能力及水位A估读仍缺失，不自动扩大实验。
- 2026-11-30：用户同意先修边界与连接，完成 v20 两张开发图修订，详见 `docs/60-asset-repair-development.md`。水位保留完整波峰并清除旧液面；灯杆将颈部、弯臂和灯头合为刚性素材，直杆按两端位置及宽度生成；短杆的挂牌移到基线下方。r1接缝问题、r2分割失败、r3序列化失败均保留，当前完整版本r4位于 `runs/chart-asset-repair-v20/r4/`，水位复用r3且有来源记录。
- v20 收尾：33项相关测试通过，v19的191份留档哈希未变，食物像素保留，六根灯头与杆体有像素接触，修订图可逐像素重渲染。4次串行预评中3次收到回答，修复动态导入的类型解析后离线恢复；灯杆遮数请求约301秒超时，未自动重试。水位MAE 0.76→1.18（旧分复用，非同批重测），两对外观均4/4持平，且模型未识别旧版明显断裂。现有预评不能证明准确性或美观胜出；先看 `r4/report.md` 和懒加载对照页，不批量载入原图。
- 2026-11-30：用户明确目标是 VLM 获得生图设计后自主生成逐例绘图代码，而非人工编写物件专用修正规则；授权小规模验证。v21 运行前固定土地占用和风电两例存档设计，A为原图，B为同数据同要求直接生成代码，C额外接收A图并允许素材复用。两组各一次初稿与一次看图修订；不手改模型程序，不增加样例。协议 `docs/61-vlm-codegen-pilot.md`；入口 `runs/chart-vlm-codegen-v21/review.html`。新执行器用Linux命名空间隔离网络和文件，清除凭据，代码逐例保存；14项执行器与接口测试通过。该流程使用既有生图存档，没有新生图调用，不属于全新数据泛化测试。
- v21 完成：8份模型程序均执行成功，4张最终图可一致重现；其中风电B初稿需从已保存的HTTP200回答中无损提取Schema的value字段，未改程序、未重发请求。累计8次生成、10次预评，预评8次有结构化回答，遮数3/6可用。土地B的MAE为2.34，土地A超时/C502；风电A/C为6.06/0.64，B只回答1/8项，不能用部分MAE=0冒充准确。B/C美观分别4/4、4/5，两对A/C均5/4；模型把风电C的二十年误读为三十年，其偏好理由不可靠。两组C都自主选择纯代码重绘，保留了部分配色与轮廓，但删除场景物件；未测试素材提取组合。风电原图1199×1312、代码图1024×1536，A/C外观比较有画幅因素。16项相关测试通过，v19/v20共486份历史留档哈希未变。结论与限制详见 `runs/chart-vlm-codegen-v21/interpretation.md`，不宣称已证明兼顾美观与准确。
- 2026-11-30：用户要求充分利用原图内容、减少大范围重构。完成v22同两例跟进：改为局部编辑、原画幅、元素清单/保护清单/修改计划、实际像素复用及诊断；4次串行生成均成功，无新生图、无新增付费评审、无手改模型代码。两例均选择编辑原图，土地/风电同位置像素未变率79.56%/65.98%，不等同设计质量分数。土地保留动物食物与场景，但仍有修补接缝及长度/面积歧义；风电保留场景但风机重影、文字残片明显。两图可逐字节重放，19项相关测试通过，v21的236份留档未变。反事实仅证实形状受输入控制，旧数字不更新，土地还出现越界；不宣称通用数据渲染或最终准确性。协议 `docs/62-design-preserving-codegen.md`；对照 `runs/chart-vlm-codegen-v22/review.html`；结论 `runs/chart-vlm-codegen-v22/report.md`。下一步候选为VLM自主调用通用分割/修复工具，尚未实施，不能靠继续堆提示保证无痕分层。
- 2026-11-30：用户要求参考已有“生图+代码执行”路线，重点研究画质保留。核对DesignAsCode、Editable Visual Design、CoCo、Chat2SVG原文/作者资料及Editable-Design官方资产流程，形成 `docs/63-image-code-quality-route.md`。拟将方法定位为“保留设计的数据约束编译”：先决定数据部件与保护对象，提取/生成独立资产并验收，由VLM动态生成几何合成代码，以数据与视觉共同验收控制修改。区别于整页重绘、单纯提示复用或无约束最终生图精修；不声称名称或组合已经构成新颖贡献。本轮仅调研和文档，没有新生图/代码模型调用，历史结果未改。
