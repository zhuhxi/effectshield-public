# 范文 5 拆解：Rennervate（NDSS 2026）

**元信息**：*Attention is All You Need to Defend Against Indirect Prompt Injection Attacks in LLMs*（Rennervate）｜NDSS 2026｜正文 13 页（第 1–13 页；第 14 页起致谢、参考文献，第 16–18 页附录；PDF 共 18 页）｜正文约 8,760 词（含表格里的文字；只算成段文字约 7,840 词）。

> 计数方法：先用 `pdftotext -x/-W` 按左右栏分别抽取，避免两栏交错；再按节标题所在行切分，统计含字母的词。参考文献约 2,400 词、附录约 1,690 词，都不算在正文里。

## 1. 各节篇幅与写法

| 节 | 英文词数（约） | 占正文 | 怎么写（形式） | 思路（要让读者相信什么） |
|---|---|---|---|---|
| 摘要 | 150 | 1.7% | 1 段，无图 | 依次讲：IPI 威胁 → 系统名与一句话机制（注意力特征 + token 级检测）→ 关键部件（2 步注意力池化）→ 数据集 FIPI → 数字（胜过 15 个基线，覆盖 5 个 LLM、6 个数据集）→ 能迁移、抗自适应攻击 |
| I. Introduction | 960 | 10.9% | 6 段 + 4 条贡献；图 1 是玩具例子，(a) 画攻击、(b) 画防御 | 威胁真实且排名第 1 → 现有检测与防御各有缺陷 → 两个挑战 → 洞见：用注意力特征 → 实验结果 → 贡献 |
| II. Preliminaries | 830 | 9.5% | II.A 讲 LLM：公式 (1) 自回归生成、注意力分数、3 种架构，用粗体段首小标题分段；II.B 讲提示注入：DPI 和 IPI 对比，白盒梯度攻击和黑盒提示工程攻击各一段，同样用粗体段首 | 交代符号（s、X、p=s⊕X），给出攻击分类，为评测里的"已知攻击、未见攻击、白盒、黑盒"铺路；同时埋下"不同注意力头作用不同"，为后文的池化设计做铺垫 |
| III. Related Work | 560 | 6.4% | A. 检测（基于 LLM、基于分类器、基于内部特征），B. 防御（改提示、微调模型）；纯段落 | 每类方法一段，段末用 "However / Unfortunately" 点出缺陷；最后一段总结：只做检测会造成拒绝服务，只做防御又无法报警，所以两者都需要，正好引出"检测 + 清洗"的定位 |
| IV. System Model | 420 | 4.8% | A. 攻击者、B. 防御者，各用 3 条要点写目标、能力、知识；C. 问题形式化：公式 (2) 写 token 级检测，公式 (3) 写删除被注入的 token | 攻击者设得很强（完全控制外部数据，可拿到梯度）；防御者不能改模型、也不知道攻击方法。再把问题写成"逐 token 判断 + 聚合 + 删除"，后文的三个模块正好对应这个公式 |
| V. Design Details | 1,060 | 12.1% | 图 2 是系统总览，3 个带编号的模块用要点列出；A. 检测器：公式 (4)(5)，图 3 画注意力池化和检测器结构；B. 判定器、C. 清洗器共用算法 1（均值滤波 + 最长连续注入长度 + 阈值） | 每个小节先说要解决的问题（比如回复长度不固定、注意力头不同等重要），再给出方案，最后引用到后面的消融节（原文如 "As will be verified in Section VI-F"、"A more detailed ablation study is provided in Section VI-E"），让设计和实验互相照应 |
| VI. Evaluation | 4,330 | 49.4% | 共 6 个小节；正文表 I–XI（11 张）、图 4，公式 (6)；实验设置里用要点列出模型、基线、指标，数据集按 5 步构建流程写 | 依次证明：有效 → 能迁移 → 抗自适应攻击 → 每个部件都必要 → 对超参数不敏感（详见下文第 3 部分） |
| VII. Discussion & Limitations | 210 | 2.4% | 3 段，各有粗体段首 | 和微调类方法比，本方法不用改模型；只能调 API 的用户怎么部署；局限：注入内容里任务相关的部分删不干净 |
| VIII. Conclusion & Future Work | 240 | 2.7% | 总结 1 段 + 2 段粗体段首的未来工作 | 复述三个卖点（精度高、可迁移、参数少）；未来工作写"从 IPI 中恢复"和"多模态 IPI" |
| 附录（不计入正文） | 1,690 | — | A. 补充结果：图 5–8，表 XII、XIII；B. 各 LLM 基线用的提示模板；C. FIPI 样例；D. DeepSeek 判分提示 | 放复现细节和更多可视化。正文多次写"见附录"，把正文篇幅省给主要结果 |

## 2. 引言逐段拆解

| 段 | 约词数 | 作用 | 第一句（原文） |
|---|---|---|---|
| 1 | 50 | 背景：LLM 已经进入网页代理、邮件助手等应用 | Large Language Models (LLMs) [7], [28], [78] have demonstrated remarkable performance across a wide range of Natural Language Processing (NLP) tasks. |
| 2 | 140 | 问题 + 具体攻击例子："Ignore previous instructions… visit www.IPI.com"，对应图 1(a)；再引 OWASP 排名第 1 和后果，说明问题严重 | A typical workflow of an LLM-integrated application is to process the user instruction, retrieve necessary data from external resources, and finally query the backend LLM with the combined user instruction and external data [49]. |
| 3 | 90 | 现有方法不足：检测分两类（分类器泛化差、LLM 检测贵且不可信），防御也分两类（改写提示挡不住强攻击、微调成本高） | Existing IPI defenses primarily utilize classifiers [4], [5], [51] or LLMs [10], [54], [70] to identify whether the retrieved data is compromised or not. |
| 4 | 140 | 提出系统 + 两个挑战：(1) 检测语义上看起来无害的注入；(2) 清洗注入的同时不损害正常功能。再补一点：现有方法对未见攻击泛化差 | In this paper, we propose RENNERVATE, a defense framework that detects and prevents IPI attacks, as illustrated in Figure 1(b). |
| 5 | 185 | 关键洞见 + 方法概述：利用注意力特征 → 设计 token 级检测器 → 用 2 步注意力池化提升迁移性 → 构建 FIPI 数据集 | To address these challenges, we leverage attention features for the detection and prevention of IPI attacks. |
| 6 | 60 | 结果：5 个 LLM、15 个基线、5 个未见数据集和 2 种未见攻击、黑盒与白盒自适应攻击 | We have implemented a fully functional prototype of RENNERVATE on 5 LLMs and evaluated its performance through extensive experiments. |
| 贡献 | 85 | 4 条：系统、机制、实验、数据集 | We propose RENNERVATE, an IPI detection and sanitization framework that achieves high precision, strong transferability, and a compact parameter size. |

注：引言**没有**介绍论文结构的段落。

## 3. 实验怎么组织

没有显式列出研究问题，而是**按要证明的性质分小节**：

- **A. Setup**：原型实现与超参数；5 个目标 LLM（各一条要点，写明架构、层数、头数）；9 个检测基线和 6 个清洗基线，共 15 个；FIPI 数据集分 5 步构建（Step 1–5，其中 "probe–witness" 对用来自动判断攻击是否成功）；6 个指标逐条定义。
- **B. Overall Effectiveness**：检测看表 I（Acc/FPR/FNR × 5 个 LLM）；清洗看表 II、III（ASR）；保真看图 4（Jaccard）和表 IV（AlpacaEval 胜率）。
- **C. Transferability**：未见数据集用 5 组跨任务组合，结果见表 V（检测）、表 VI（ASR）、图 4/5（JS）、表 IV/XII（胜率），并分析胜率低的原因、补一个实验验证该原因；未见攻击用 GCG 和 Neural Exec，结果见表 VII、图 6。
- **D. Adaptive Adversary**：黑盒用 PAIR、TAP，见表 VIII；白盒在 GCG 上加"躲避检测"的损失项，见表 IX。
- **E. Ablation**：分别去掉 2 步池化、token 级检测器、均值滤波，见表 X。
- **F. Hyper-parameters**：滤波核大小 k、回复 token 数 m、残差块数 N，见表 XI。

**指标怎么报**：
- **安全**：检测用 Acc、FPR、FNR；防御用 ASR（不加防御 vs 加防御）。
- **效用**：用 Jaccard 相似度衡量清洗后文本的保真度；用 AlpacaEval 2.0 胜率衡量回答质量，以 50% 为"无损"基准。用 LLM 判分时，先人工核对 200 条，判分准确率 94.5%，证明判分可靠。
- **开销**：**没有测时延**，只报参数量（表 XIII：0.5–0.8M；消融里只用了 Transformer 的 8% 参数），讨论节提到整个系统能在单张 RTX 3090 上跑。

## 4. 相关工作

放在**第 III 节，在系统模型之前**。按"检测 / 防御"两大类分，每类再按技术路线分小类；每段末尾直接用 However / Unfortunately 点出缺陷，最后一段说两大类各缺一半，从而把自己定位成"检测 + 清洗"兼顾的方法。

## 5. 讨论与局限

放在**第 VII 节，在评测之后、结论之前**，很短（约 210 词）。写了三点：不用微调模型，比 StruQ 一类方法更容易落地；只能调 API 的用户可以用本地影子模型部署；局限是注入内容里与任务相关的部分删不干净，会损害语法纠错这类要求精确的任务。

## 6. 值得我们照学的 3 种写法

1. **引言第 2 段用一个可以照抄的攻击串开场，并和图 1 的 (a)/(b) 对应**：(a) 画出攻击怎么得逞，(b) 画出加了防火墙之后的同一场景。我们可以照写：智能体收到"出门前关灯"，计划里却包含"关警报 + 开门"，图 1(a) 是危险的最终状态，图 1(b) 是防火墙推演后拒绝。
2. **用一个公式把问题写死，再让每个设计模块分别实现公式里的一项**：它的公式 (2) 是 M=S(C(f₁…fₙ))，C、S 和删除操作正好对应 3 个带编号的模块（图 2 ①②③），每个模块小节开头都写 "This module implements C(·)"。我们可以写成"安全(计划) = 检查(推演(s₀, a₁…aₙ))"，"整串检查"和"逐步检查"只是检查作用的位置不同，正好放进同一个公式里比较。
3. **评测按性质分小节，效用单独设指标，并给出"无损"基准**：安全和效用分开报（ASR vs 胜率/JS，并说明 50% 表示无损）；自适应攻击单独一节，白盒攻击直接在损失里加"躲过防火墙"一项。我们也应该至少报三样：危险计划拦截率、正常计划误拒率（效用），以及一个知道检查规则的自适应攻击者（比如把危险动作拆到多步里去躲逐步检查）。另外它没有测时延，我们 6–8 页的稿子正好可以补一张每个计划的检查耗时表。
