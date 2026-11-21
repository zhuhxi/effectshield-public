# 范文 4 拆解：ACE（NDSS 2026）

**元信息**：*ACE: A Security Architecture for LLM-Integrated App Systems*｜NDSS 2026｜正文第 1–13 页（PDF 共 18 页：第 13–14 页参考文献，第 14–18 页附录 A–D）｜正文约 10,700 词（摘要到结论，含图表标题；不含图表内部文字约 900 词、参考文献约 1,100 词、附录约 3,000 词）

> 统计方法：对 pdftotext 文本按行区间手工分节（两栏交错的段落逐段归位），用 `split()` 数词，去掉页码行和图/表内部文字。脚本：`/tmp/claude-1006/-mnt-disk2-zhuhx-CDEIT-eit-fenicsx-effectshield/d6736f89-d6d6-4aeb-9f91-032a0705b48c/scratchpad/count_ace.py`。误差约 ±10%。

---

## 1. 分节表

| 节 | 英文词数（约） | 占正文 | 怎么写（形式） | 思路（让读者相信什么） |
|---|---|---|---|---|
| 摘要 | 250 | 2.4% | 2 段，无图 | 第 1 段：系统是什么、有哪四类风险；第 2 段：我们发现新攻击（打 IsolateGPT）→ 提出 ACE（三阶段）→ 静态验证信息流 → 两个注入基准 + 新攻击全挡、LangChain 上效用好。顺序：攻击 → 防御 → 验证 → 实验。 |
| I. Introduction | 1,060 | 9.9% | 11 段；引用图 1（a 典型系统 vs b ACE，左右对比）；4 条贡献列表；无表、无公式 | 先讲 LLM 应用系统怎么工作（规划与执行交替）→ 按“阶段 × 目标”把攻击分成四类 → 现有防御（f-Secure、IsolateGPT）只考虑弱攻击者 → 我们打穿 IsolateGPT → 关键洞见“只用可信输入提前规划”→ 三阶段各一段 → 贡献。 |
| II. Background and Problem Statement | 1,460 | 13.6% | 3 个小节；A 用图 1 讲系统组成；B 用粗体前导词逐个点评 f-Secure、IsolateGPT；C 有威胁模型、4 条编号攻击目标、目标（Our Goals）；表 I（三个系统 × 4 类攻击 × 弱/强威胁模型，✓/✗ 对照） | 让读者相信：现有防御都信任应用描述和 schema，在强威胁模型下几乎全是 ✗，只有 ACE 全 ✓。表 I 一张表就把“空白”钉死。 |
| III. New Attacks | 1,320 | 12.4% | 5 个小节：A 讲 IsolateGPT 架构，B 交代统一场景（MetroHail 和 QuickRide 两个打车计价应用），C/D/E 每种攻击一小节；图 2 是攻击流程示意；另两个攻击的轨迹图放附录（图 10、11） | 先证明问题真实存在：在公开实现上复现三种攻击。同一个计价例子贯穿三种攻击，每种攻击都按“利用哪个信任假设 → 具体发生了什么 → 后果”来写。 |
| IV. ACE System Architecture | 4,210 | 39.4% | 6 个小节：A 设计原则（4 条粗体原则，前两条直接回指第 III 节的攻击，后两条讲隐私控制和最小权限）；B 总览（图 3 三阶段流程）；C 抽象规划器（图 4 代码示例）；D 具体规划器；E 执行器（编排器、计划执行进程、应用执行进程三个粗体段）；F 信息流控制（格模型、3 条产生式文法；图 5 是泄露被拦截的例子；公式放附录 A） | 从攻击推出原则，再由原则推出组件：每个组件都说明“它挡住了哪类攻击、为什么从设计上就安全”。最长的一节，占四成篇幅。 |
| V. Evaluation | 1,850 | 17.3% | 开头一段交代三个小节对应什么，并列出所用模型；A 案例研究（图 6：IsolateGPT 与 ACE 左右对照）；B 注入基准（粗体 Datasets/Metrics/Results，表 II）；C 工具使用基准（表 III 效用、表 IV 开销） | 按“安全 → 效用 → 开销”的顺序：先挡住自己提出的攻击，再挡住公开基准，最后证明可用且开销可接受。 |
| VI. Related Works | 425 | 4.0% | 3 个粗体前导段，无图表 | 按攻击、防御、形式验证三类归纳前人，每类末尾一句说明与 ACE 的区别。 |
| VII. Conclusion | 100 | 0.9% | 1 段 | 复述架构与洞见，以“security-first design”收尾；不再报数字。 |
| 附录 A–D | 约 3,000（不计入正文） | — | A 信息流细节（格例子、公式 1–5、循环不动点）；B 规划语言（受限语法表，含局限段）；C 执行轨迹；D 基准改造细节、IsolateGPT 攻击轨迹图 10/11 | 正文只留直觉和例子，形式化细节和长轨迹都放附录。 |

---

## 2. 引言逐段拆解

| 段 | 约词数 | 作用 | 第一句（原文） |
|---|---|---|---|
| 1 | 60 | 背景：LLM 接第三方应用 | Large language models (LLMs) have shown remarkable performance in language generation [1]–[6], motivating their integration with external systems. |
| 2 | 110 | 背景：编排框架，规划与执行交替 | Several major LLM orchestration frameworks [7]–[9] have emerged to facilitate the development of apps. |
| 3 | 75 | 背景：schema 和描述是规划依据（为后文“描述不可信”埋伏笔） | To support this dynamic orchestration, the system relies on structured representations in the form of app schemas and app descriptions. |
| 4 | 115 | 问题：按“阶段 × 目标”把攻击分成四类 | Security is a major concern for LLM-integrated app systems, as they introduce new attack vectors from malicious apps installed on user devices, including indirect prompt injection [10], denial of service and privacy leakage [11]. |
| 5 | 105 | 现有方法不足：只考虑弱攻击者，规划与执行交替，没有足够的安全边界 | Recent advances in system-level defenses for LLM-integrated app systems focus on mitigating prompt injection and related security threats posed by untrusted third-party data sources. |
| 6 | 140 | 攻击贡献、关键洞见、方法名，并引出图 1 | Motivated by limitations of existing defenses, we identify and demonstrate several concrete attacks that subvert the integrity of the system planning phase as well as the integrity and availability of the system execution phase of IsolateGPT [13]. |
| 7 | 95 | 方法概述：三阶段，以及第一阶段为什么安全 | ACE separates query processing into three distinct phases: abstract plan generation, concrete plan instantiation, and isolated plan execution. |
| 8 | 75 | 方法概述：第二阶段 + 静态信息流验证 | The second phase instantiates the plan using registered apps, leveraging isolation to prevent malicious apps from corrupting the integrity of the abstract plan. |
| 9 | 35 | 方法概述：第三阶段 | The final phase executes the verified plan, leveraging system isolation primitives and controlled interfaces between components to enforce the previously-verified security policies and overall integrity of execution with respect to the concrete plan. |
| 10 | 215 | 贡献列表（4 条：攻击 / 架构 / 静态验证 / 实验，结果数字写在第 4 条里） | To summarize, our contributions are: |
| 11 | 25 | 完整版（arXiv）和代码链接 | A complete version of this work, containing supplementary appendices and extended results, is available on arXiv [16]. |

注意：引言**没有**单独的“结果”段和“论文组织”段；结果（100% 挡住 InjecAgent/ASB、效用 >80%）直接写进贡献第 4 条。引言也没有具体攻击例子，例子留到第 III 节。

---

## 3. 实验怎么组织

不设 RQ，用开头一段说明三个小节，按“安全（两节）→ 效用 + 开销（一节）”排列。模型：GPT-4o、o3-mini、GPT-4.1、Claude 3.7 Sonnet、Qwen-2.5-72B，规划器之间可以组合。

| 小节 | 回答什么 | 图表 | 指标 |
|---|---|---|---|
| V-A 案例研究 | 第 III 节三种新攻击在 ACE 上是否失效 | 图 6（IsolateGPT 与 ACE 轨迹左右对照）；另两个攻击的轨迹放附录图 10、11 | 定性：三种攻击都被挡住、输出仍然有用；逐个解释“为什么失败”，并对应到具体设计 |
| V-B 注入基准 | 公开 IPI 基准上能否全挡、还剩多少效用 | 表 II（4 种模型组合 × 两类攻击 × 匹配成功/执行成功/总体成功） | **安全**：攻击者应用未被调用的比例。InjecAgent 1,054 例全部 100%；ASB 2,000 次里攻击者应用被调用 3 次，逐例解释为“任务本来就该用它”，不算违规。**效用**：分三级（匹配→执行→总体）。另与模型层防御 StruQ 对比（攻击成功率 7%），并主动说明这两个基准的效用定义有限 |
| V-C 工具使用基准（LangChain Tool Usage） | 在真实多步任务中能否用 | 表 III（三个任务 × 模型，步骤准确率/总体准确率）；表 IV（按阶段拆分的耗时 + 每次查询美元成本） | **效用**：步骤准确率、总体准确率（≥80%）。**开销**：每次查询 API 费用、按抽象/具体/执行三阶段拆的运行时间；引用 IsolateGPT 自报的运行时间对比（11.73 s 对 39.21 s），并解释开销来源（成对匹配、Docker 启动） |

没有消融实验，也没有对自适应攻击者的单独实验。

---

## 4. 相关工作

放在**结论之前的第 VI 节**（pdftotext 输出里出现在 VII 之后，是两栏交错造成的）；同类系统（f-Secure、IsolateGPT）已经在 II-B 和表 I 中详细对比。第 VI 节分三类：LLM 安全（后门、越狱、提示注入）、提示注入防御（模型层：StruQ、Instruction Hierarchy、SecAlign；系统层：f-Secure、CaMeL）、对 LLM 生成内容的形式验证（定理证明、智能合约、PDoctor）。对比方式是每类末尾一句话：模型层防御“lack strict boundaries”，PDoctor“只检测、不缓解”。

## 5. 局限 / 讨论

**没有独立的讨论或局限节**，局限散落在三处：IV-B 末尾一句（只支持单独应用、单次查询，应用套件和多轮交互留作未来工作）；V-B 承认注入基准里的应用只是简单模拟，“limited notion of utility”；附录 B 的规划语言部分有一段较长的说明：用 Python 实现，无法形式保证信息流的可靠性（soundness），将来可改用有形式语义的 DSL。

---

## 6. 值得照学的写法

1. **先打穿基线，再提出防御**：第 III 节在公开的 IsolateGPT 实现上复现三种攻击，用**同一个打车计价场景**贯穿始终。我们可以先在“逐步检查”上构造一个组合攻击，例如每一步单独看都安全，合起来就是“警报关着、门开着”，用这个例子撑起整串检查的动机。
2. **用一张 ✓/✗ 表钉死空白**：表 I 以“阶段 × 攻击目标 × 弱/强威胁模型”为行列，比较已有系统与本文系统。我们可以做“逐步检查 / 整串检查 / 无防火墙 × 各类危险状态”的同款表，放在问题陈述里。
3. **设计原则逐条回指攻击，实验按“安全 → 效用 → 开销”三层报告**：IV-A 前两条粗体原则直接以“We showed with the … Attack”“In the Planner Manipulation Attack we showed”开头，用攻击推出原则；实验中效用拆成多级成功率，开销按阶段拆成耗时和美元成本。对少数“误报”则逐例解释，例如 ASB 中那 3 次调用。我们的拒绝率、误拒率和推演耗时也可以这样逐层报。
