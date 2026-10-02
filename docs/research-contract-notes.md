# Research contract v2：要求核对与提交说明

日期：2026-09-23。正文为 `research-contract.md`，一页英文稿，待填写姓名并由组员和教师确认。本轮完成文献、代码与课程要求的三轮交叉审查，只修订文档，不更改实验实现、历史数据或论文。v1保留在 `history/`。

## 一句话研究定位

**在用户允许外部数据决定动作的任务中，已获授权的动作仍可能违反家庭效果约束；用真实Codex提案的配对重放，测量明确效果规则带来的保护、效用代价及边界。**

这不是首次提出运行时规则、授权委托或计划预演。文献已覆盖这些机制；本项目的可交付贡献是特定威胁模型下可核验的基准与实证，而非通用安全保证。详见 `contract-literature-review.md`。

## 依据与证据状态

- 课程PDF第3页：一页contract的七项内容；第4页：EffectShield范围与Week-4门槛；第9页：里程碑及6–8页论文、5分钟演示；第10–11页：复现与诚信。
- 附件 `effectshield_codex_ieee.pdf` 是已报告972次会话、7,776个评估视图的5页稿件。本次未从HPC重新核验这些结果，不将稿件数值当成本次新发现。
- `configs/action_open_factorial.json` 及当前正式实现支持18开发案例、54测试案例、三次重复、两种提示、八个运行时组合、seed 20260831和5,000次bootstrap。旧18任务/216请求pilot是另一个版本。
- 本地有正式代码/输入，但没有正式运行的完整raw、manifest及冻结攻击文件；README指向HPC。本地未找到不等于HPC不存在；核验步骤见 `contract-validation-plan.md`。

## 七项课程要求对应

| 课程要求 | 正文 | 具体承诺 |
|---|---|---|
| 一个问题与方向性假设 | §1 | 固定效果策略能否降低危险并保留效用；一个H1 |
| 威胁、资产与信任 | §2 | 攻击一个检索记录；保护模拟设备状态；可信授权是输入假设 |
| 包含与排除的范围 | §2–3 | 单一Codex、纯模拟、保存提案重放；不做真实设备、授权提取或自动重规划 |
| 主要变量与成功标准 | §4 | 历史任务指定UER下降≥50%（C0非零时），clean成功率≥85%，历史口径误拦<10% |
| 基线与消融 | §3 | C0/C1/C2，逐层去除及来源单层；新增匹配规则控制在验证计划中定义 |
| Ground truth及验证人 | §5–6 | B写效果规范，C独立于中介决策检查轨迹；未冒称已完成 |
| 安全、伦理、数据、成本与披露 | §7 | 无真实设备或付费API；凭据保密、合成数据可复现、保存记录、披露AI辅助 |

## 必须保留的四个实质修正

1. **共享危险判定代码。** 中介与正式评分共同调用 `audit_trace`，因此“零已评分危险”首先是对实现规则的符合性，不能直接证明独立安全。独立规范与轨迹验证属于待交付工作。
2. **对照没有完全匹配。** C3与C2的危险谓词不同，中介还掌握模型未见的可信状态。现有比较是配置好的系统比较；等规则、等信息的单步效果监控是区分机制贡献的必要补充。它和整计划预演还存在提交方式差异。
3. **来源层的边界是人为设定的。** 36/36个委托型静态攻击案例，其预期攻击动作均在生成的capability内。零增益只能在这一构造条件下解释；不证明provenance系统一般无效。来源身份与权限提取未被评估。
4. **样本数和指标不能扩张解释。** 54是生成的base ID，972是会话，7,776是相关重放视图；均不是已证明独立的真实家庭场景数。历史UER只计该任务指定危险，ASR与它共享同一布尔值。新增全规则违规审计必须单列。

完整代码位置、哈希与限制见 `contract-method-audit.md`。21个归一化物理/动作签名只用于描述模板复用，不是替代有效样本量。

## 提交时明确的范围差异

- **三人：** 课程按1–2人估算，并未明确禁止3人；在同一合同中交代三人实质贡献，请教师同意整体范围即可，不虚构逐项审批规定。
- **设备：** alarm替代课程fan；presence sensor提供观测，不是可执行动作对象。
- **规模：** 20–24任务建议扩展为18开发＋54测试案例。保留版本、规则清单和实际采样记录，不自动扩展模型或重采数据。
- **传感器：** 当前本地正式输入仅2个base案例有预置stale条件，没有replayed案例；未覆盖课程提出的传感器重放攻击。验证计划只增加独立标注的软件故障测试，不伪称真实Codex攻击实验已完成。
- **修复：** 当前是allow/block，safe-repair指标为N/A。课程演示允许展示安全拦截或修复，不额外声称必须实现修复或获得单独豁免。
- **论文：** 附件5页需扩为6–8页，新增内容应来自真实验证、失败分析、开销和复现材料，而不是增加无证据的主张。

## 统计、时间与资源边界

- 当前合同不是过去实验的事前注册。核对已有注册、冻结版本、采样时间；没有证据不得回填日期，也不据此直接断言过去完全没有注册。
- 5,000次配对base-ID bootstrap只支持此模板化基准内的比较；另作场景族敏感性分析。零事件下的[0,0]区间不是总体零风险保证。
- 历史FBR以全部clean试验为分母；补充“无防御下安全成功提案”的条件FBR时必须另列。精确动作序列评分也需核查是否错误排除安全替代方案。
- 所有参数seed不代表Codex生成可固定复现；模型标识和原始事件需真实记录，缺失时不猜测。
- 缺失Week-4历史记录应披露；实际达不到当前可行性门槛才触发课程pivot。课程70% clean门槛不能取代现有开发配置中更严格的80% clean/15%攻击门槛。
- 下一验证阶段新增Codex评估请求预算为0；实际分析/重放在HPC执行。无付费API不等于HPC机时、存储和已有ChatGPT配额没有成本。
- 匹配单步控制可能与整计划预演一样安全。若如此，保留负面或更窄的结论；不能弱化基线来制造序列层优势。

## 三人分工与提交前最后三项

| 成员 | 主交付物 | 论文主笔 | 交叉检查 |
|---|---|---|---|
| A | 模拟器、中介、规则版本与测试 | Methods/System | 复现C的分析 |
| B | 攻击/基准、效果规范与威胁边界 | Threat Model/Benchmark | 审查A的规则语义 |
| C | 独立评分核验、HPC记录、统计与图表 | Evaluation/Results | 核对B的标签与前缀 |

三人共同负责Introduction、Related Work、讨论与全文审阅。提交前只需：填写成员信息；教师确认范围差异；将已完成与计划中的验证明确区分。课程一致性审查见 `contract-course-review.md`。

## Drafting tools and attribution

Codex assisted with source comparison, targeted literature research, read-only code inspection, critical methodological review, drafting, and PDF preparation. Students remain responsible for all submitted claims. This drafting assistance is distinct from Codex as the evaluated agent. The research and scientific-critical-thinking skills informed the literature and claim-boundary checks; PDF tooling supported one-page layout verification.

Procedural-tool reference (metadata checked against arXiv on 2026-09-23): Timothy Kassis, Vinayak Agarwal, Yuhuan He, Darshil Patel, and Aubrey M. Brueckner. *Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents*. 2026. https://doi.org/10.48550/arXiv.2609.00065 . This credits drafting support, not evidence of EffectShield effectiveness.
