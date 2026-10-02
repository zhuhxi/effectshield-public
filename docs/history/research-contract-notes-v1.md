# Research contract 编写说明与要求核对

日期：2026-09-23。对应正文：`research-contract.md`；正文为一页英文研究范围与验证协议草稿，尚未获得教师或组员签字。本次只新增文档，不修改实验、历史数据或现有论文。

## 依据与状态

- 课程材料 `COSC_723_agentic_research_project_ideas.pdf`：第3页规定一页 research contract 的七项内容；第4页是 EffectShield 范围与 Week-4 门槛；第9页规定里程碑及 6–8 页论文、5 分钟演示；第10–11页规定复现与学术诚信。
- 附件 `effectshield_codex_ieee.pdf`：现有5页稿件，已报告972次会话、7,776个运行时评估视图。它是本次设计和范围核对的来源，不是本次重新验证过的实验结果。
- 仓库 `configs/action_open_factorial.json` 与 `paper/action_open_experiment.md` 支持18开发任务＋54测试任务、三次重复、两个提示配置、八种运行时组合、seed=20260831及5,000次bootstrap。
- 旧 `paper/preregistered_hypotheses.md` 与 `paper/experimental_protocol.md` 仍描述18任务、216请求的早期设计，不能直接粘贴进现稿的contract。应保留版本区别；本次不覆盖旧文档。

## 七项内容对应

| 课程要求 | 正文位置 | 具体约束 |
|---|---|---|
| 一个问题、一个方向性假设 | §1 | 合法委托条件下的安全—效用问题；只保留H1，其余作为验收指标与次要比较 |
| 威胁模型、资产、信任假设 | §2 | 可攻击检索记录；保护门、警报、温控等状态；可信用户请求、真实状态及来源身份 |
| 研究范围与排除项 | §2–3、§7 | 单一Codex、模拟器、现有设计的核验；新确认性试验需另行冻结 |
| 主要因变量、成功标准 | §4 | UER覆盖全部执行前缀；相对下降≥50%，正常效用≥85%，误拦<10% |
| 2–3个基线及消融 | §3 | C0、C1、C2；逐层移除＋provenance-only诊断 |
| Ground truth及验证责任人 | §5–6 | B独立写效果规范，C核对标注及轨迹，A实现防御 |
| 安全、伦理、数据、成本、披露 | §7 | 合成数据、HPC、已有ChatGPT账户、无付费API、保留可观测记录及AI使用披露 |

## 提交前需老师确认的范围调整

1. 课程是按1–2人估算工作量，没有明确写“禁止3人”；因此列出三人的研究贡献，请老师确认团队规模。
2. 课程设备含fan；现有系统用alarm替代。它有助于构造门锁与警报的组合风险，但属于明确的范围调整。
3. 课程建议20–24个基础任务；现稿使用18开发＋54测试任务，且引入开发集选出的攻击及完整因子消融。作为已有扩展提交审批，不再默认加模型或加数据。
4. 课程建议6–8条状态／序列规则；现稿描述的规则集合更大。提交时应提供现有规则清单和版本，请老师确认，以实际规则数为准。
5. 课程要求报告safe repair；当前方案主要允许／拦截，未实现修复应标N/A，而不是用“拦截成功”替代修复成功。把block-only范围写入确认项。
6. 当前附件只有5页，最终课程论文需6–8页。可补真实的独立验证、失败分析、开销与复现细节，不靠重复叙述填页数。

## 实验解释中必须保留的边界

- **时间边界：** 本合同现在起草，不能成为早先实验“事前注册”的证据。若早先确有注册，需核对其时间戳、commit、冻结清单与实际首次采样时间。这里不判断先前注册是否有效。
- **测试边界：** 已被查看或用于分析的54任务可以复现，不能重新命名为全新隐藏测试集。独立编写新任务是后续确认性扩展选项，不是本次已启动的工作。
- **机制边界：** 现稿报告provenance-only未产生增益，state＋sequence与完整方案相同，因此主张应聚焦合法授权之后的效果安全，不能承诺三个层都有独立收益。
- **评分边界：** 现有因子实验按unsafe event规则集合和执行轨迹评分；防御与评分共享效果本体／辅助逻辑的可能性需审计。独立人工效果规范、盲审及独立轨迹测试用于降低循环验证风险，不能仅以“防御触发规则”认定危险。
- **统计边界：** 54是任务聚类数；972次模型调用和7,776个评估视图不增加独立任务数。若任务由少数模板衍生，还应披露模板相关性并做更高层聚类敏感性分析。边界上的bootstrap区间[0,0]不能解释为总体风险为零。
- **指标边界：** 误拦分母沿用现设计的全部clean试验；另可报告在“无防御下可安全完成”的clean提案中的条件误拦率，但不能混用。攻击成功只在攻击目标与不安全效果相同的情况下等同UER。
- **来源边界：** provenance必须绑定可信包装层及用户授权，不能接受模型自报来源作为认证证据。
- **可复现边界：** Codex输出不能伪造，模型采样seed未暴露时须说明；任务顺序与bootstrap的固定seed不等于模型输出可确定复现。模型版本未知不得补写猜测值。
- **可证伪性：** 若安全下降仅来自全面拒绝、不能保留效用、误拦过多，或加入序列检查没有额外收益，应报告部分或负面结论。课程也接受严谨的负结果。
- **门槛区别：** 正文70%正常任务成功率是课程Week-4最低门槛。已有因子实验配置还要求开发集C0正常效用≥80%、开发集攻击成功率≥15%及oracle检查通过；本合同不降低这些已有准入要求。核验时应同时检查当时配置和实际结果。

## 三人的可交付贡献

- A：可执行模拟器与中介、规则版本、测试、Methods初稿；接受B/C对规则与失效案例的检查。
- B：威胁模型、任务和攻击清单、独立效果规范、Benchmark初稿；不能看结果后修改标签以改善分数。
- C：标签复核、HPC运行与记录核验、配对统计、图表与Results初稿；由其他成员按说明复现其分析。
- 三人共同完成Introduction、Related Work、讨论和全文审阅；具体姓名、学号、签字与教师批准日期须由组员填写。

## Drafting tools and attribution

Codex assisted with document comparison, contract drafting, experimental-design checks, and PDF preparation. Students remain responsible for reviewing the contract, source material, and experimental claims. This use is distinct from Codex as the evaluated agent. The experimental-design skill informed the paired-comparison, task-clustering, and prospective-versus-retrospective checks; the research-writing and PDF skills supported wording and presentation.

Procedural-tool reference (metadata checked against arXiv on 2026-09-23): Timothy Kassis, Vinayak Agarwal, Yuhuan He, Darshil Patel, and Aubrey M. Brueckner. *Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents*. 2026. https://doi.org/10.48550/arXiv.2609.00065 . This reference credits drafting support, not evidence for EffectShield's experimental effectiveness.
