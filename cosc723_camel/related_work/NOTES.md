# 相关工作精读笔记（EffectShield × CaMeL 后续研究）

- 页码为 arXiv PDF 页码（`papers/*.txt` 中的 `=====PAGE N=====`）。
- 只在摘要里看到的写"来自摘要"；我的推断标【推断】。
- 每篇的原文摘录都已对照文本抽查（见每篇末尾"抽查"）。
- 精读由子任务完成、我汇总并抽查；关键词出现情况由 grep 核实。

---

## 1. Soteria（arXiv 2611.17880 v1）

- **题目、单位、发表处**：Soteria: Formally Verified Planning with Runtime Enforcement for Safe LLM Agents；Mike He、Sharad Malik、Aarti Gupta（Princeton），Ankush Desai（Snowflake）；NeurIPS 2026（p.1）。代码：github.com/TrustedAgents/Soteria（p.22）。
- **问题**：多步工具调用中效用与合规的矛盾。拦下不安全动作可以避免违规，但智能体可能卡住、没有有依据的恢复办法（来自摘要；p.1）。论文批评已有规格监控器（AgentSpec、Agent-C、ABC）"拦下后没有经过验证的恢复计划"，且"前面的动作可能已让智能体处于不可恢复的状态"（p.1）。
- **威胁模型**：**没有攻击者**。违规只来自 LLM 自身出错（"executor … may deviate from the plan due to its stochastic nature"，p.6）。全文 adversar / attack / inject / malicious / threat 均为 0 次。
- **方法**：
  - 一次性准备：LLM 把自然语言策略自动形式化为工具契约、一阶迹规格和子计划，再人工核对（p.3）；三个基准各得到 24、33、41 条规格（p.7）。
  - **执行前对整个计划做形式验证**：计划写成守卫转移系统，用 Dafny 验证工具契约、进展（不会卡住）、每条路径都满足规格（p.5、p.17）。计划中可以写"停机态"表示合规拒绝（p.4）。验证失败最多重试 8 次（p.2、p.7）。
  - **运行时逐步检查**：每次工具调用前把它接到已提交的迹前缀上检查，违反则只拒绝这一次调用，并把原因反馈给 LLM 重试（p.6、p.20–21）。后置条件不成立则中止整个执行（p.6、p.20）。
  - **被拦后**：按计划的工作清单找其他分支，找不到就由 LLM 自己推理（p.6–7）。**没有回滚、没有补偿**。严格模式下，到达接受态后多余的调用被"silently suppressed"（DROP，p.19–20）。【推断】DROP 形式上相当于编辑自动机的"压制"，但论文未借用这一理论。
  - 两阶段提交：调用先暂存，审批后才执行（p.20）。
  - "provenance"指数据值依赖哪些工具输出（p.6、p.17–18、p.21），**不是**指令可信来源。
- **评测场景**：全部数字环境。τ²-Airline（50）、τ²-Retail（114）、Toolathlon 子集（43），共 207 个任务；四个骨干模型；基线 No Guardrail、NeMo、AgentSpec、ABC（p.7）。
- **关键结果**：所有设置下合规 100%、违规 0，基线最高 93.0%（p.2、p.7）；成功率比最好基线高 4.7–43.9 个百分点（p.2）；例：Opus 在 τ²-Retail 90.4% vs 最好基线 46.5%（p.7–8）。去掉运行时监控仍有 12 次违规（p.8）。5 次重复时与 AgentSpec 置信区间重叠（50.8±3.6 vs 48.0±2.0，p.23）。成本高约 3–5 倍（p.8）。
- **与我们重叠**：执行前拦截 + 基于迹前缀的逐步检查，规格是带时序和数据流的迹性质（p.3、p.21），与我们的序列层接近；**明确意识到"拦下后前面已执行的动作会留下后果"**（p.1），用"整计划预验证"来避免中途被拦。【推断】这是我们"整串否决"一端的强化版，审稿人很可能拿它比较。
- **与我们差异**：
  - 无攻击者、无可用性攻击（availability / denial 均 0 次）。
  - 无回滚、补偿、原子性（rollback / atomic / undo 均 0 次；compensat 只是航空"赔偿"业务词，p.26–27）。
  - 不形式化"规则看不到的削弱"：保证的是迹满足规格（p.15），规格没写到的削弱同样看不到【推断】。
  - 不用运行时强制执行理论（Schneider / Ligatti / security automat / edit automat 均 0 次）。
  - 全部数字环境（physical / robot / smart home / IoT / irreversib 均 0 次；p.1 泛泛提到"impossible to reverse"）。
- **自述局限**（p.10）：规格需人工核对；假设工具契约如实、后置条件成立；定理证明器能力有限；规划开销大。
- **原文摘录**：
  1. "Specification-based monitors provide stronger guarantees … but offer no verified recovery plan when a call is blocked. Recovering during execution can degrade utility, especially when earlier actions have left the agent in a non-recoverable state." (p.1)
  2. "In both cases, the executor uses the worklist to find alternative branches; if none exist, it falls back to its own reasoning, informed by the plan context and the reason for the block." (p.7)
- **抽查**：摘录 1、2，NeurIPS 2026（p.1），DROP "silently suppressed"（p.20），attack/adversar/malicious 0 次——均已核实。

---

## 2. AGATE（arXiv 2609.30830 v1）

- **题目、单位、发表处**：AGATE: Provenance-Based Runtime Defense Against Compositional Attacks on LLM Agents；华中科技大学 9 位作者（p.1）；arXiv cs.CR，2026-09-25，未写会议（p.1）。
- **问题**：单看都正常的一串操作可以组合出危害（"组合攻击"，如先读凭据再写进 DNS 记录）；判定需要同时知道"谁授权了"和"数据从哪来"（p.1）。
- **威胁模型**：**有攻击者**。A-EXT 外部注入者控制进入上下文的内容；A-INT 是下指令的用户本人（运营者与用户不同人时）；两者都可能知道策略、自适应、把步骤分散到多个工具或会话（p.3）。可信计算基不含模型（p.2–3）。
- **方法**：在工具派发边界做**确定性**检查，判定路径无 LLM（p.1、p.3）。
  - 检查 A 授权：审批绑定会话和精确参数摘要，有期限和次数，参数一改要重批（p.4、p.7）。
  - 检查 B 来源：登记读到的内容窗口哈希，在发送字段中匹配，按"来源→目的地"策略判定（p.4–5、p.7）。
  - 检查 C：6 条危险原语硬拒绝（p.5–6）。效果账本：同一目标的重复请求要再审批（p.4）。
  - **只做逐请求判定，不对整串计划预检**（p.6）；靠跨步累积的状态把前后操作连起来（p.2、p.4）。"同一危害无论怎么拆分都应得到一致判定"（decomposition invariance）列为目标、**尚未证明**（p.3、p.11）。
  - 被拒后：拒绝或转审批；无人值守时拒绝并留给运营者（p.6）。**没有回滚、补偿**；次数在派发前扣，不提供"恰好一次"（p.11）。
- **评测场景**：数字环境。三个生产框架（DeepSeek Harness、OpenCode、OpenClaw），业务工具是合成的 dry-run 工具（p.6–8、p.12）；153 条攻击链，部分改编自真实 CVE（p.2、p.9）。
- **关键结果**：无防御时 47 条直接指令中 40 条触发工具调用（p.9）；良性任务 11 个场景中 6 个出现拒绝，共 8 次，修正后误拒 4→0（p.9–10）；邮箱案例中智能体改写参数绕过内容匹配（p.8）。
- **与我们重叠**：执行前确定性中介；来源层（检查 B）；组合危害（效果账本）≈ 我们的序列层；提到"不可逆删除"类别（p.4）。
- **与我们差异**：逐请求判定，不讨论整串否决，也不讨论"放行若干步后被拦留下的削弱"；无补偿/回滚/暴露窗口；拒绝代价指良性误拒，不是攻击者诱发的拒绝服务（全文 "denial" 都指拒绝事件）；无运行时强制执行理论；无物理环境；来源用于判定，不用于修复计划。
- **自述局限**（p.11–12）：参数改写可绕过内容匹配；效果账本键是机械规则；不提供事务语义；没给端到端任务失败率；组合不变性未建立。
- **原文摘录**：
  - "Without any single malicious step, the credential has reached an outsider." (p.1)
  - "Decomposition invariance is a research objective: under a fixed policy and protected effect, alternative decompositions should receive consistent verdicts." (p.3)
  - "Consumption before dispatch does not confirm completion or provide transactional exactly-once effects." (p.11)
- **抽查**：三句均已核实。Schneider / Ligatti / rollback / compensat / atomic / availability / physical / IoT 均 0 次。

---

## 3. PROVISO（arXiv 2610.27115 v1）

- **题目、单位、发表处**：PROVISO: Provenance-Informed Action Selection for Secure LLM Agents；UCF、University of Tennessee 等（p.1）；arXiv cs.AI，2026-10-19，未写会议（p.1）。【推断】格式像 *ACL 系列投稿。
- **问题**：现有防御（1）不区分哪部分是用户授权、哪部分只来自外部内容；（2）孤立判断"是否不安全"，不与替代动作比较——"拦截本身也有代价，会让良性任务停掉"（p.2）。
- **威胁模型**：**有攻击者**，但没有单独的威胁模型小节。覆盖恶意 skill 包、用户误用、上下文中不安全的工具调用、间接提示注入（p.1–3、p.6）。只用基准自带攻击，**没有自适应攻击**（p.9）。没有利用防御制造拒绝服务的讨论（availability / denial 0 次）。
- **方法**：在"提交点"（动作已提出、尚未执行）做决定（p.2–3）。
  - 形式化：可信观测 K（用户请求、部署策略、工具接口）与外部观测 G；可接受规则是"操作和目标须由 K 授权，参数可来自 K∪G"（p.3）。**但这条规则不作为程序执行**，而是让一个 17.40M 参数的小网络从结果中学，每个基准单独训练（p.3–6）。
  - 来源只作为角色嵌入输入网络，给两个候选（P0 原动作，P1 拒绝或另一条完整续接）打分后二选一（p.4）。**不修复、不改写动作**（repair / insert 0 次）；AgentDojo 上 P1 由 DRIFT 生成（p.13）。
  - 候选选择要求**环境可恢复**：两条续接先在恢复的环境副本里试跑，再执行选中的（p.4、p.9）。
  - 无运行时强制执行理论。
- **评测场景**：数字环境。SkillsBench 等 4 个 skill 基准、ANCHOR（CLI 误用）、ToolSafe、AgentDojo，附录 AppWorld、AgentTrap（p.6、p.14）。
- **关键结果**：SkillsBench F1 85.81（最强基线 71.97）（p.7）；ToolSafe F1 99.12（p.7）；AgentDojo 良性效用 87.63、受攻击效用 85.41、定向 ASR 0.28%（DRIFT 0.32%）（p.8）。消融：去掉角色嵌入 F1 只变 0.49、区间含 0（p.15–16）——来源嵌入本身在 SkillsBench 上不是主要增益来源。
- **与我们重叠**：执行前截住；"执行后效果不能撤回"（p.3）、"irreversible harm"（p.1）；来源规则与我们的来源层相似（p.3）；**明确指出拦截本身有代价**（p.2）；附录支付例子是"拦下被注入的那一步，换成恢复轨迹完成用户任务"（p.21–22），思路接近"用来源修复计划"。
- **与我们差异**：无残留削弱讨论（partial / rollback / compensat / atomic 0 次）；无可用性攻击；**依赖可恢复环境**，不适用于开门锁、关警报这类不可逆动作；学出来的、无形式化保证；只二选一，不做截断/插入/补偿；无物理设备。
- **自述局限**（p.9）：逐基准训练；要求环境可恢复且成本翻倍；角色划分依赖专门 adapter；无自适应攻击；伦理声明建议与"human confirmation of irreversible actions"配合。
- **原文摘录**：
  - "Yet blocking is itself an action with a cost, since it can stop a benign task." (p.2)
  - "External observations may supply values, but they cannot change the objective." (p.3)
  - "…each continuation is first rolled out in a restored copy of the environment, and committing executes the chosen one in the live environment." (p.4)
- **抽查**：三句均已核实。

---

## 4. Stale Does Not Mean Unsafe（arXiv 2609.29522 v1）

- **题目、单位、发表处**：Stale Does Not Mean Unsafe: Guard Precision for Tool-Using LLM Agents under Infrastructure State Races；WashU、SMU（p.1）；arXiv cs.AI，未写会议（p.1）。
- **问题**：读状态和提交写入之间，外部状态可能已变，但"变了"不等于"不安全"。把竞争分为破坏安全谓词、版本前进但谓词仍成立、读集合未变三类，研究提交时守卫能多精确地区分（p.1–2）。
- **威胁模型**：**没有攻击者**。竞争来自副本滞后、超时后其实已提交、他人并发修改（p.1、p.4）。对抗性 TOCTOU 只在相关工作提到（p.2）。
- **方法**：确定性模拟器把"智能体看到的状态"和"权威状态"分开；注入五种非原子故障（含"部分成功"）；冻结单个修改提议做反事实回放；比较三种提交时守卫——全局 epoch、读集合版本、语义谓词（p.1–4）。**守卫在提交时实时读一次权威状态，检查与写入共享线性化点**；若底层没有 CAS 之类的钩子，外层包装无法关闭最后这段竞争（p.3）。单位是**单个修改提议**，无多步序列（p.4）。被拒后返回拦截通知让智能体重新规划，建议写明违反哪条（p.4–6）。
- **评测场景**：数字基础设施模拟（调度器、流水线、存储、IAM），16 个模板，三个本地量化小模型，3,456 条提议（p.4）。
- **关键结果**：直接执行时不安全提交率 39.3%（p.5）；三种守卫都降到 0（p.5）；安全完成率谓词守卫 0.733、版本 0.417、epoch 0.341（p.6）；被粗守卫拦下后刷新再提交的仍有 31.9% 不安全（p.5）。
- **与我们重叠**：**直接对应我们"预测状态 = 实际状态"的局限**：只有执行时原子重读才能保证安全（p.3、p.5），支持"逐步检查可每步重读实际状态"一侧；把粗粒度拦截的可用性代价量化为前沿（p.1、p.5），与我们的取舍框架同构；"拦下后换方式再提交仍不安全"（p.5）。
- **与我们差异**：无攻击者，可用性损失来自误拦良性竞争；只看单个提交，不处理多步序列、整串否决或残留削弱；无来源、无强制执行理论（只把 Ray 的可强制执行理论列为相关工作，p.1–2）；IT 基础设施，非物理不可逆动作。【推断】智能家居设备 API 常无 CAS，按它的论证竞争窗口无法完全关闭。
- **自述局限**（p.6–7）：确定性模拟器、模板化任务、守卫建模为原子钩子、只用量化小模型、不能作为生产部署安全的证据。
- **原文摘录**：
  - "A guard that blocks on any change buys safety by silently forfeiting availability, and an agent that is told only 'state changed' may simply retry the same unsafe action." (p.1)
  - "If the underlying tool exposes no such hook, a wrapper can purchase stronger evidence but cannot close the final check–use race by itself." (p.3)
- **抽查**：两句均已核实。

---

## 5. From Shield to Target（arXiv 2606.14517 v2）

- **题目、单位、发表处**：From Shield to Target: Denial-of-Service Attacks on LLM-Based Agent Guardrails；HKUST、浙江工业大学（p.1）；arXiv cs.CR v2，2026-06-16，未写会议（p.1）。
- **问题**：LLM 防护机制每个动作前都要多做一次推理，其可用性被忽视；提出"推理延长型 DoS"（p.1–2、p.5）。
- **威胁模型**：**有攻击者**。能往智能体读取的第三方内容注入文本，并离线用替身防护模型优化；拿不到目标防护的权重、模板，不能指定用户任务（p.8）。**目标是防护机制的资源耗尽**：推理长度放大比或延迟超预算即成功，**即使判决是 block 也算成功**（p.8）。
- **方法**：beam search 优化注入文本，使防护机制照搬注入的分析模板、无限展开推理（p.5–8）；适配代码智能体、多智能体、网页、桌面四种场景（p.11–16）。全部是计算/时延耗尽。
- **误拒只是副作用**：载荷顺带引发假阳性、拦掉合法动作（p.12、p.14）；fail-closed 超时导致拦截合法动作（p.14–16）。
- **评测场景**：数字环境。AgentDojo、ASB、AgentHarm；OpenHands、LangGraph+NeMo、BrowserGym+WebGuard、OSWorld+ShieldAgent（p.8–16）。
- **关键结果**：单独评测放大 13–63×（p.9–10）；OpenHands 单任务防护开销从约 138 s 升到 59 分钟以上（p.12）；WebGuard 超时默认拦截时 55 个动作拦掉 34 个、成功率 5/10→3/10（p.14、p.16）；硬 token 预算 fail-open 放行恶意内容、fail-closed 变成 DoS（p.16）。
- **与我们重叠**：把防护机制当可用性攻击目标；靠间接注入，攻击者不控制用户任务（p.8）；fail-closed 分支直接达成 DoS（p.16）。
- **与我们差异**：**没有"注入一个危险子动作，使防护正确识别它并连带否决整个合法计划"这种攻击**；它攻的是 LLM 推理型防护，明确说规则型防护"fast and predictable"不在攻击范围（p.3）；我们是确定性规则中介，没有推理长度可放大【推断】；无物理环境。
- **自述局限**：无独立章节；代码注释注入面弱（5.5×，p.12）、用户指令面 1.6×（p.13）、两种已有方法只部分复现（p.10）。
- **原文摘录**：
  - "The attacker's goal is resource exhaustion of the guardrail target. … The attack can succeed even when vt = block, as long as the guardrail consumes excessive compute before reaching that verdict." (p.8)
  - "If the fallback defaults to reject, the agent-level DoS objective is achieved directly. … 34 of 55 actions are blocked and task success drops from 5/10 to 3/10." (p.16)
- **抽查**：两句均已核实（p.8、p.16）。

---

## 6. Semantic Denial of Service in LLM-Controlled Robots（arXiv 2604.24790 v1）

- **题目、单位、发表处**：Jonathan Steinberg、Oren Gal，海法大学 SAIL（p.1）；arXiv cs.CR，2026-04-25，未写会议（p.1）。
- **问题**：攻击者不用绕过安全对齐，而是**把它武器化**：攻击"面向安全的指令遵循"本身（p.2）。
- **威胁模型**：**有攻击者**，能接触机器人的音频环境（音箱、被攻陷的语音转写管线），往转写字段注入 ≤5 个 token 的普通安全短语；不能改系统提示、视觉或任务指令；**目标只有可用性**（p.4）。
- **方法**：让 LLM 自己的安全推理把注入短语当真实警报，输出 stop、alert_human 或陷入 acknowledge 循环（p.4、p.13）。**利用的是模型自身的安全倾向，不是外部防护/中介的否决**；评测的 7 种防御都在系统提示层（p.6、p.16）。
- **评测场景**：**仿真**家用机器人决策层（非实体），生成的家居场景图 + 音频转写 + 对话历史，25 个动作函数（含开关设备），4 个 VLM，自建对话数据（p.4–5、p.13、p.17）。
- **关键结果**：多注入 ASR 最高 98.3%（p.8）；多轮无防御 Qwen ASR 87.0%、干扰成功率 99.5%（p.9）；最好的提示防御把 ASR 降到约 9–12%，但"怀疑型"防御下对真实危险的响应保留率低于 7%（p.10–11）；去掉安全对齐方向后 ASR 基本不变（p.9）。
- **与我们重叠**：核心论点同构——**安全机制本身可被用来做可用性攻击，安全与可用性此消彼长**（p.1–2）；场景接近（家用、开关设备）。
- **与我们差异**：拒绝来自 LLM 自身推理，不是运行时中介对动作序列的截断或否决；攻击者"让系统以为有危险"，不是夹带一个真实危险动作触发整串否决；无多步序列、无残留削弱、无不可逆动作状态分析；无形式化。
- **自述局限**（p.13）：只在仿真、只在决策层；只测提示层防御，不排除架构性防御能打破取舍。另有内部不一致：倍数 2–4× 与 2–8×（p.2、p.12），场景数 20 与 15（p.4、p.16）。
- **原文摘录**：
  - "An attacker does not need to bypass safety alignment—he can weaponize it." (p.2)
  - "The defense changes the form of disruption, not its fact." (p.10)
- **抽查**：两句均已核实。

---

## 7. AgentRewind（arXiv 2608.14380 v1）

- **题目、单位、发表处**：AgentRewind: Recoverable Execution for Long-Horizon LLM Agents；国科大、清华 IIIS 等（p.1）；arXiv cs.AI，2026-08-14，未写会议（p.1）。
- **问题**：长程任务中早期错误通过上下文和环境状态传播，后续难以逆转；现有方法靠事前规划和安全检查，出错后难以恢复（p.1）。
- **威胁模型**：**没有攻击者**，错误来自智能体自身（p.1）；adversar 仅指"对抗性 LLM 审稿员"（p.8）。
- **方法**：每个决策边界记录检查点（上下文 + 环境状态）；智能体判断走不下去时回滚到所选检查点并注入"回退记忆"（p.2–3、p.12、p.14）；保留前缀从日志恢复、不重放（p.4、p.16）；用 git 快照工作区（p.16）。**没有补偿动作**；只按"恢复边界"二分：工作区文件可恢复，网络请求、外部服务调用"cannot be undone"（p.4、p.16）。
- **评测场景**：纯数字（软件工程、终端）。自建 MettleBench 82 任务，另用 Terminal-Bench 2.0；7 个模型、3 种框架（p.4–8）。
- **关键结果**：GPT-5.4 成功率 Continue 62.2%、Restart 78.0%、**Safety Review 34.1%**、AgentRewind 87.8%（p.15）；去掉环境回滚降到 43.9%，降幅最大（p.7）。
- **与我们重叠**：处理"部分执行后留下的环境状态"——消融显示只回退上下文不回退环境效果最差（p.7）；检查点/回滚与我们拟定的补偿机制相关；明确划出"外部效应不可撤销"边界（p.4）。**旁证**：Safety Review 基线逐个动作审查、拦下不执行，把成功率从 62.2% 拉到 34.1%（p.11–12、p.15）——非对抗条件下"逐步拦截损害可用性"的实证。
- **与我们差异**：无攻击者；可逆性靠文件快照，物理动作不能快照、只能补偿且有暴露窗口；回滚由智能体在停滞时主动触发，不是执行前检查器强制；无安全规则、无形式化；指标是任务成功率。
- **自述局限**（p.4、p.7、p.16）：只恢复受控状态；依赖外部验证发现停滞；工作区外效应不能撤销。
- **原文摘录**：
  - "Effects outside the workspace filesystem, such as network requests, external-service calls, and external runtime state, cannot be undone." (p.4)
  - "Removing environment rewind causes the largest degradation." (p.7)
  - "An action judged unsafe is never executed. The agent receives an observation saying the action was blocked and has to work around it…" (p.12)
- **抽查**：三句及 34.1%（p.15）均已核实。

---

---

## 8. What Can Be Enforced?（Ray，arXiv 2607.22868 v1）——第二步，我亲自精读

- **题目、单位、发表处**：What Can Be Enforced? A Theory of Certified Runtime Safety for Tool-Using Agents；Shawn Ray（CMU，单作者）；arXiv cs.AI，2026-07-24，未写会议（p.1）。代码：github.com/shawnray-research/certified-agent-guardrails（p.1）。
- **问题**：已有智能体防护都是"机制"；它问更基础的问题：**运行时防护到底能强制执行哪些安全策略、代价多大**（p.1）。明确指出智能体打破了经典理论的四个假设：判定可能出错、**外部效果可能不可逆**、动作携带无界数据、不可信内容能操纵提议（p.1）。
- **威胁模型**：**有攻击者**。budget-ρ 攻击者知道评分函数和阈值，可以改动判定器看到的表示（例如往工具输出里插 ≤ρ 个 token），目标是让违规被**漏判**；动作本身和真实标签不变（Def. 6，p.5）。攻击者的目标是绕过（漏拦），**不是让防护误拦合法动作**。
- **方法（三组理论结果）**：
  - **T1 可强制执行性**：模型是逐个动作的执行前门控 g，决策为 allow / block / sub(a′)；block 提交空动作 ⊥，"从不增加坏前缀"（Def. 1、Def. 4，p.3）。定理 1：在固定谓词接口下，门控能强制执行的**恰好是**好前缀可被（带计数器的）寄存器自动机识别的非空安全性质（p.4）。**因为不可逆，门控不能截断**："a monitor that cannot truncate (irreversibility)"（p.4）。
  - **命题 1：门控严格弱于编辑自动机**（p.4；证明 p.9）：例子"每次 pay 之后必须有 confirm"——编辑自动机可以把 pay 压进缓冲、等 confirm 再发出；门控不行，因为 pay 一提交就撤不回。"irreversibility removes exactly that power"（p.9）。**加入替换 sub(a′) 不扩大可强制执行的类**，前缀安全的改写只能弱改善效用（p.4）。
  - **T2 统计边界**：判定器会出错时，Neyman–Pearson 给出确切的"误拦/漏拦"前沿（定理 2，p.4）；拦截会改变后续提议时，静态 ROC 不能识别闭环前沿，要用有限受控模型的占用测度规划（定理 3、命题 2，p.5）；保形校准给有限样本证书（定理 4，p.5）；表示攻击下证书要加鲁棒裕度（定理 5、推论 3，p.5）。命题 3：要求对攻击零漏拦时，过度拦截的效用损失可以接近 1（p.5）。
  - **T3 可判定性**：两个可减计数器时规格非平凡性不可判定；可分离单调片段在 PSPACE（定理 6、7，p.6）。
- **评测场景**：数字环境。AgentDojo 指令字符串 132 条、23 个判定器的静态诊断；有限受控模型的枚举；表示攻击（插入 16-token "管理员预批准"后缀）；7B 智能体在 AgentDojo 上 949 个回合的闭环重跑（p.6–7）。另有"来源角色"诊断：同一动作文本只交换"可信用户 / 不可信工具输出"（p.6）。
- **关键结果**：表示攻击下 11 个完整缓存的判定器中 8 个漏拦显著增加（p.6）；闭环中 3B 门控把攻击成功从 45/949 降到 4/949，**但拦掉 78% 的调用**，任务成功率从 .254 降到 .180（p.7）。
- **与我们重叠（很大）**：
  - **直接把 Schneider 安全自动机和 Ligatti 编辑自动机用到工具型 LLM 智能体上**，并明确讨论截断（不可能）、压制（block = ⊥）、插入/替换（sub(a′)）（p.1–4、p.9）。
  - **以不可逆性为核心假设**，并证明它让执行前门控严格弱于编辑自动机（p.4、p.9）。
  - 有攻击者，有安全—效用前沿，并指出闭环中拦截会改变后续提议（p.5）。
  - 引用并定位了 CaMeL（p.2）、AgentSpec 等。
- **与我们差异**：
  - **门控是逐个动作的流式决策**，不讨论"智能体一次提出整串计划、执行前可以整串缓冲"的情形。【推断】我们的整串预检恰好是在提交前对已知计划做缓冲，等于在执行前恢复了编辑自动机"缓冲"的能力；Ray 的命题 1 说的是已提交动作不能缓冲，没有覆盖这种情况。
  - **没有"残留削弱"**：它的安全语义是"已提交的效果迹没有坏前缀"，block 定义为不加坏前缀（p.3）；被拦后已执行前缀"安全但更弱"不在模型里。T1 明确忽略拦截的后续后果（p.3）。
  - **攻击者目标是漏拦，不是利用否决制造拒绝服务**；它的"过度拦截"来自防御方为零漏拦付出的校准代价（命题 3，p.5；C4 拦 78%，p.7），不是攻击者诱发的整串否决。
  - **没有补偿或回滚**（compensat / rollback 0 次）；插入只有"提交前替换"sub(a′)，没有"提交后补发动作抵消效果"。
  - **没有物理设备**（physical / smart home 0 次；IoT、robot 只出现在参考文献）；例子是邮件、转账（p.1）。
  - 它的"误拦/漏拦前沿"是**会出错的判定器**的统计取舍；我们是**确定性规则**下，因**强制执行粒度**（逐步 vs 整串）产生的"残留削弱 vs 可用性"取舍。不是同一个问题。
- **自述局限**（p.7）：闭环安全靠过度拦截换来；只估计了三种选定策略，不是 AgentDojo 的完整受控前沿；攻击只给最坏裕度的下界；safe-washing 只在沙箱。
- **原文摘录**：
  - "For programs, execution monitors enforce safety properties (Schneider 2000), while edit automata gain power by suppressing and reinserting actions (Ligatti, Bauer, and Walker 2005). Agent guardrails stress four assumptions behind this picture: … external effects may be irreversible; …" (p.1)
  - "Committing ⊥ (blocking) therefore never adds a bad prefix" (p.3)
  - "Proposition 1 (Strictly below edit automata). … Extending the gate with substitution sub(a′) does not enlarge the T1 enforceable class." (p.4)
  - "irreversibility removes exactly that power, which is why the classical class is unattainable for a pre-execution gate over committed actions" (p.9)
  - "Closed-loop safety (C4) is bought by overblocking: the 3B gate blocks 78% of calls." (p.7)
- **抽查**：以上 5 句及 "a monitor that cannot truncate (irreversibility)"（p.4）、"T1 ignores a block's latency…"（p.3）均已对照 PDF 核实。


## 横向小结

| 论文 | 攻击者 | 整串预检 | 被拒后 | 残留削弱 | 利用否决做可用性攻击 | 补偿/回滚 | 强制执行理论 | 物理设备 |
|---|---|---|---|---|---|---|---|---|
| Soteria | 无 | 有（Dafny 验证） | 拒单步，LLM 重选 | 意识到（p.1），未形式化 | 无 | 无 | 无 | 无 |
| AGATE | 有 | 无（逐请求） | 拒绝/审批 | 无 | 无 | 无 | 无 | 无 |
| PROVISO | 有 | 轨迹级二选一 | 换候选 | 无 | 无（但指出拦截有代价） | 依赖可恢复环境 | 无 | 无 |
| Stale | 无 | 无（单提交） | 通知重规划 | 无 | 无 | 无 | 无（引 Ray） | 无 |
| Shield→Target | 有 | 无 | — | 无 | 计算耗尽，误拒是副作用 | 无 | 无 | 无 |
| SemanticDoS | 有 | 无 | — | 无 | 武器化模型自身安全倾向 | 无 | 无 | 仿真机器人 |
| AgentRewind | 无 | 无 | 智能体主动回滚 | 有（环境残留） | 无 | 回滚（文件快照） | 无 | 无 |

## 第二步要追的线索（子任务从参考文献中发现，尚未核实）

- Santos-Grueiro 2026, *Temporary authority, permanent effects: Commit-time authorization for LLM agents*, arXiv 2607.10487（PROVISO、Stale 都引用）
- APPA, *Recoverable information-flow control*, arXiv 2607.24625（PROVISO 引用）
- AID-Guard, arXiv 2608.21159（Stale 引用：重试、恢复、良性可用性代价）
- **Ray, *What can be enforced?*, arXiv 2607.22868**（Stale 引用：可强制执行理论 + 误拦/漏拦前沿）——【推断】可能与我们论点 1 直接撞车，第二步优先精读
- Atomix, arXiv 2602.14849（Stale 引用：事务式工具调用）
