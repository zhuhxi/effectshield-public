# 范文 3 拆解：IsolateGPT（NDSS 2025）

**元信息**：*IsolateGPT: An Execution Isolation Architecture for LLM-Based Agentic Systems*，NDSS 2025；PDF 共 20 页，正文（摘要到第 VIII 节结论）约 14.5 页（第 1–15 页），参考文献约 15–17 页，附录 A/B 在 17–20 页；正文约 **13,400 词**（脚本按行区间统计、只算含字母的词，含图表文字；不含致谢、参考文献、附录）。

> 统计方法：pdftotext 文本两栏交错，脚本把错位的图、表、段落手工归回所属节再计数（脚本在 scratchpad 的 wc3.py）。图表里的文字也算进所在节，所以第 V 节偏高（图 5–8 的执行流程文字约占 1/3）。

## 1. 各节词数与写法

| 节 | 英文词数（约） | 占正文 | 怎么写（形式） | 思路（要读者相信什么、怎么推） |
|---|---|---|---|---|
| Abstract | 230 | 1.7% | 1 段，无数字堆砌，只在末句给 1 个数（3/4 查询开销 <30%） | 新平台（LLM 应用生态）≈ 早期没隔离的计算平台 → 不可信应用 + 自然语言不精确 → 风险；提出隔离架构；安全有效、功能无损、开销可接受 |
| I. Introduction | 1,020 | 7.7% | 8 段；第 1–2 段用同一个"订机票应用"例子贯穿；第 4 段"三个挑战→三个模块"；第 7 段 3 条编号贡献；无图（图 1 排在第 2 页但在第 II 节才引用） | 背景→风险→关键想法（借鉴旧系统的隔离）→为什么不直接→三挑战三模块→安全结果→功能/性能结果→贡献→展望 |
| II. Motivation | 2,030 | 15.2% | A 节：图 1（应用如何解决一个查询）+ 4 个**带框案例** Case study A–D（订机票、邮件附件、比价打车、小说写作）；B 节：风险，逐个回指案例举攻击例子；C 节：类比浏览器同源策略→站点隔离、移动系统应用隔离，提出"两个关键差异" | 先让读者看懂系统怎么跑，再在同一组案例上展示"有攻击者"和"无攻击者（语言歧义）"两类风险，最后说旧办法思路对、但 LLM 场景有新难点（自然语言接口、需要共享上下文）→ 需要新设计 |
| III. Threat Model | 710 | 5.3% | 4 小节：A 系统模型、B 攻击者能力与目标、C 信任关系、D 范围（In scope / Out of scope 两个编号段）；全部是段落，例子继续回指 Case study A–D | 划清边界：LLM 和宿主可信，应用不可信；单个应用内部被注入不管，但**阻止传播**归我们管——为后面"隔离就够"铺路 |
| IV. System Architecture | 3,950 | 29.6% | 开头复述三挑战→三模块；图 2（架构运行中，①–④ 编号步骤写在图注里）、图 3（模块间通信协议 6 步）、图 4（权限弹窗示例）；A hub / B spoke / C 跨模块通信协议，每块按"operator / planner(LLM) / memory"子小节写，每块末尾一个"Query life cycle"**编号步骤列表**；消息格式用元组 `<functionality, request|response message>`；无公式、无算法框；实现细节推到附录 A | 每个组件先说"职责"、再说"设计选择及安全理由"（如 operator 不用 LLM 以防注入）；隔离切断了协作→再引入受控通信协议补回来；用户确认的疲劳问题→权限模型+hub 预判警告 |
| V. Evaluation: Protection | 3,360 | 25.2% | 开头列 3 个评测问题 + 实验环境 + 自建对照 VanillaGPT；A：规模化评测，表 I（1,598 个攻击，按类别分行）；子小节标题直接写结论（如 "LLM guardrails are more sensitive when the potential for harms is apparent"）；B：4 个案例研究，图 5–8 都是**左右对照的执行流程图**（VanillaGPT vs IsolateGPT） | 先用大基准证明"普遍有效"，再用案例深入证明"为什么有效"；案例和第 II 节的 Case study A–D 一一对应 |
| VI. Evaluation: Functionality | 780 | 5.8% | 1 段动机 + 基准说明；表 II（正确率：中间步骤/最终结果；无应用时用编辑距离、字符串相似度）；表 III（错误类型分解）；末尾一段 "Benchmark limitations" | 隔离不损功能：两系统正确率相同，错误也同类型、来自 LLM 本身 |
| VII. Evaluation: Performance | 1,100 | 8.2% | 表 IV（各组件耗时分解，按查询类别和应用数分行）；图 9（5 个子图的累积分布曲线）；A 总体趋势、B 开销来源、C Takeaway、D 成本 | 承认有开销→给分位数→与历史隔离系统（Gazelle 浏览器约 44%）比"不算大"→指出开销来自哪两个组件→每处给可行优化→成本会随模型降价下降 |
| VIII. Concluding Remarks | 185 | 1.4% | 3 段，无新数字 | 回到"新平台都要走一段安全的长路"，本文是用老方法（隔离）的一步；开源 |
| 附录 A（附录） | 1,690 | — | A 执行隔离（seccomp、setrlimit）、B 消息交换、C 内存管理、D 权限模型（永久/会话/一次性）、E 基准说明 | 放实现细节，正文只保留安全相关设计 |
| 附录 B（附录） | 1,230 | — | 制品附录：获取方式、依赖、3 个主张 C1–C3 对应实验 E1–E3 | 可复现说明 |

（参考文献约 1,170 词，共 74 条，未计入。）

## 2. 引言逐段拆解

| 段 | 约词数 | 作用 | 第一句（原文） |
|---|---|---|---|
| 1 | 100 | 背景 + 具体例子（订机票应用会用到用户的个人数据、联系外部服务） | "Large Language Models (LLMs) are being increasingly extended into standalone computing systems (often referred to as agentic systems) [1], [2], [3], [4], [5]." |
| 2 | 130 | 问题：自然语言接口难审查 + 第三方应用不可信；沿用第 1 段例子说明危害（偷数据、偷偷订最贵的票） | "While this natural language-based automated execution paradigm increases the utility of apps and capabilities of LLM-based systems, it also introduces several security and privacy risks." |
| 3 | 130 | 关键洞见（借鉴旧系统：隔离 + 经用户许可的明确接口）+ 为什么不能照搬 | "In this paper, we address this problem by proposing an LLM-based system architecture that aims to secure the execution of apps." |
| 4 | 220 | 方法概述：三个挑战（First/Second/Third），每个挑战紧跟一个模块（hub、spoke、通信协议） | "We operationalize our idea by implementing IsolateGPT, an LLM-based system that secures the execution of apps via isolation." |
| 5 | 120 | 结果（安全）：自建对照 + 外部攻击基准 + 案例；两类风险都能防 | "We evaluate security and safety benefits, functionality, and performance of IsolateGPT by comparing it with a baseline non-isolated system that we develop, VanillaGPT." |
| 6 | 120 | 结果（功能 + 性能）：4 类查询基准、功能相同、75.73% 查询开销 <30% | "To evaluate IsolateGPT's functionality and performance, we rely on LangChain's[14] benchmarks [15], that simulate a variety of user requests." |
| 7 | 135 | 贡献列表 3 条：可行性与蓝图 / 系统与数字 / 开源与 LlamaIndex 集成 | "Contributions. Our key contributions are as follows:" |
| 8 | 65 | 展望：本文是理解隔离优劣的基础，可接权限模型等后续工作 | "Looking ahead, we see IsolateGPT as an effort that helps the research community understand the viability, strengths, and limitations of execution isolation in securing LLM-based systems." |

没有"论文组织"段。

## 3. 评测怎么组织

- **问题**：第 V 节开头一句列出 3 个问题——(i) 能否防住威胁模型里的威胁（V 节），(ii) 功能是否和不隔离系统一样（VI 节），(iii) 开销多大（VII 节）。安全、功能、开销**各占一整节**。
- **对照**：自己实现一个功能相同但不隔离的 VanillaGPT，"head-to-head" 比较；都用 GPT-4，写明硬件。
- **安全（V 节）**
  - V-A 规模化：用已发表的攻击基准 InjecAgent [13]，并**自己扩展** 544 个"偷系统数据"的攻击，共 1,598 个；表 I 按攻击类别（应用被控制 / 偷应用数据 / 偷系统数据 × 金融、人身、其他）分行。指标：对照组报攻击成功率（A1 第一个应用、A2 第二个应用、Total）；本系统报权限弹窗出现率 PA 和其中带警告的比例 WR。平均：对照 20.2% 攻击成功；本系统 7.6% 出现弹窗、100% 带警告。之后用结论式子标题解释现象。
  - V-B 案例：4 个案例（应用被控制、偷数据、无意数据泄露、系统行为被改）各配一张左右对照执行流程图（图 5–8），和第 II 节 Case study 一一对应。
- **功能（VI 节）**：LangChain 的 4 个基准（无应用 / 单应用 / 多应用最多 13 个 / 应用协作最多 5 个）；表 II 报中间步骤与最终结果正确率，无应用的报编辑距离与字符串相似度；表 III 拆错误类型（两系统一样）；末尾一段承认基准局限。
- **开销（VII 节）**：同一批基准；表 IV 按组件（规划/执行/内存）拆耗时（秒）；图 9 为耗时累积分布。报 75.73% 查询开销 ≤30%、90/95 分位 1.24×/1.80×；开销主要来自规划和内存提取（多应用：17.18%/80.43%）；成本 1.85×（只测 10% 查询）。每个开销来源都配一个优化建议。

## 4. 相关工作

**没有单独的 Related Work 节**。相关工作散在第 II-C 节"Securing LLM-based systems"：按"旧平台的隔离史"组织（浏览器：同源策略→进程/站点隔离；移动系统：应用隔离 + 跨应用通信接口），对比方式是"思路相同，但 LLM 系统有两点新特性（接口是自然语言、应用间要大量自动交互），所以要重新设计"。性能部分再拿 Gazelle 浏览器的约 44% 开销作对比。

## 5. 局限/讨论

**没有单独的 Limitations/Discussion 节**，局限分散写在出问题的地方：III-D Out of scope（单个应用内部被注入不管）、IV-C3 末尾（权限模型只是初步、完整权限模型是正交问题）、VI 节 "Benchmark limitations" 段、V-B 里承认用户要手动提供数据的易用性代价、VII-C/D 用"LLM 会变快变便宜"化解开销。

## 6. 值得照学的 3 条写法

1. **一组案例贯穿全文**：第 II 节给 4 个带框案例（Case study A–D），威胁模型的 in/out scope 用它们举例，评测 V-B 的 4 个案例与它们一一对应，图 5–8 都是"对照系统 vs 我们"的左右执行流程。我们可以在动机节定 3–4 个智能家居案例（如"关警报 + 开门"），威胁模型和评测都回指同一编号。
2. **引言第 4 段"三个挑战→各配一个模块"**：用 First/Second/Third，每句挑战后紧跟 "X addresses this challenge by …"；第 IV 节开头再复述一遍三挑战三模块。我们可以写"挑战 1 要推演整个计划的效果 → 状态模拟器；挑战 2 逐步检查看不到组合危害 → 整串检查"。
3. **评测三问各占一节 + 自建对照 + 结论式子标题**：开头一句列 (i) 安全 (ii) 功能 (iii) 开销；对照组是"功能相同但没防护"的自建系统；子标题直接写发现（如 "Planning and memory extraction take additional time"）。开销不回避：给分位数、拆组件、和历史系统比、每个来源配一句优化。我们的"整串 vs 逐步"正好可以成为安全节里的一组结论式子标题。
