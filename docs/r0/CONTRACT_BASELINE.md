# PolyMind 百策 — R0 Contract Baseline 1.0.0

目标产品 v0.1.0 | 基线日期 2026-12-02 | 文档冻结：FROZEN_FOR_IMPLEMENTATION；运行验证：NOT_RUN。

本包是系统契约与研发门禁，不是业务代码、可运行应用或已通过测试的发布制品。用户要求继续冻结契约，故本版可作为 R1 实施基线；下列新增取舍均显式登记，可由项目负责人通过 ADR/版本变更批准或修订。未对外发布、未操作 GitHub。

## 阅读顺序
- `contracts/00_BASELINE.md`：冻结决策、不变量、版本与优先级。
- `contracts/01_GRAPH_AGENT.md`：GraphState、节点、Agent/Panel、双层循环。
- `contracts/02_RUN_COMMAND_EVENT.md`：生命周期、命令、REST/SSE。
- `contracts/03_RECOVERY.md`：租约 fencing、检查点、恢复及预算一致性。
- `contracts/04_DATA_SECURITY.md`：领域数据、权限、标签、出域与删除。
- `contracts/05_HARNESS_DECISION_EVAL.md`：模型、工具、Skills、决策及评测。
- `schemas/contracts.schema.json`：JSON Schema 2020-12 数据契约注册表；通过 `$defs` 引用具体对象；无业务实现。跨对象、授权、状态、事务规则以 Markdown 为准，不能仅靠 schema 验收。
- `matrices/`：状态迁移、事件词典、节点权限、需求/验收矩阵。
- `fixtures/`：合成正反样例与恢复剧本，非真实运行数据。
- `development/`：R1–R5 实施计划及可交付给 Coding Agent 的 R1 任务书。
- `baseline/`：上一轮系统设计和追踪矩阵快照（发生冲突按 00 的显式变更执行）。
- `VALIDATION.md`：本次文件静态检查及未验证事项。

建议未来仓库将本包置于 `docs/r0/`；正式 Pydantic、OpenAPI、TS 类型、数据库迁移和 CI 在 R1 生成，必须与本包一致。不要直接把本包误称为系统源码。


---

# CT-00 契约基线与架构决策

## 1. 来源与适用顺序
1. 用户本轮要求：冻结系统契约后分阶段开发；本轮不写业务代码（延续前轮约束）。
2. 原 PRD V1.2 第5–16页 FR-01–21、NFR-01–09；技术 V1.2 第3–25页；上一轮 SYSTEM_DESIGN V2.0（随包快照）。原 P0 18项 FR、9项 NFR 保留；FR-16–18 为 P1；ADD-01–03 P0，ADD-04 P1。
3. 本包明确列出的 ADR-R0 修订优先于旧架构细节；产品范围不擅自扩大。数据结构 JSON Schema 与正文互补：结构由 schema 定义，语义/授权/事务由正文规定；冲突即阻断开发，不得自由选择。

状态：FROZEN_FOR_IMPLEMENTATION 指设计基线可开始 R1，不表示已获逐项用户签核或已实测。框架依赖版本、真实模型能力、许可证权属、生产网络与性能仍待验证。采用语义版本：破坏性字段/语义变更升 major；可选兼容扩展升 minor；文档/不改变语义修正 patch。Run 冻结 contract_version、graph_version、policy_version、模型与 skill/prompt 版本。未知请求字段拒绝；事件消费者忽略未知类型但按 seq 前进，未知 major 需刷新/升级；数据库迁移必须兼容在途运行或先排空。

## 2. ADR-R0 决策记录（本轮主动收敛）
| ID | 冻结决定 | 相对 V2.0 的变化及理由 |
|---|---|---|
| R0-01 | Session DRAFT/READY；Run 从 QUEUED 开始 | 消除启动前 Run 是否存在的歧义；原 UI DRAFT/READY 保留为 Session 状态 |
| R0-02 | 业务 DB 权威；GraphState 只保存引用和执行游标 | 禁止将状态图、事件和 DB 当成三个并行写入权威 |
| R0-03 | 单 Run 单 fenced worker；批次内并行；检查点所有写操作也校验 epoch | 修补旧 worker 覆盖 checkpoint 漏洞；需 R1 spike 验证 |
| R0-04 | 外层分段执行到 END，恢复同 thread 从 dispatch 重新入图；真正用户输入使用纯 interrupt 节点 | 软暂停不能等待整轮全部模型调用；恢复从业务游标及 journal 重建，不直接猜测 LangGraph 内部游标 |
| R0-05 | 初始屏障 3/3 自动；2/3 明确用户批准；<2 partial；辩论缺席也须批准或跳过 | 不伪造其他角色；初始观点版本统一 |
| R0-06 | 默认2轮、最多3轮；每轮3个已分配议题槽；最多8个活跃/已登记可调度议题（超量记录为 overflow） | 用户新增问题不突破限额；重复尝试不免费获得槽位 |
| R0-07 | 用户命令分控制命令与内容命令；控制优先，内容只在完整批次边界生效 | 中途暂停可保留未完成任务，恢复先完成旧批次；新内容不混入旧版本 |
| R0-08 | stop、预算/时限导致早停均 STOPPED + partial；非完整结果不得 COMPLETED；正常无赢家可 COMPLETED + insufficient | 消除推荐状态与执行状态混用 |
| R0-09 | 命令幂等键+规范化 payload hash；run_version 仅控制/语义提交递增，不为心跳/成本噪声递增 | 防止重复命令与前端 409 风暴 |
| R0-10 | 标签按接收方集合取交集；所有模型派生物继承整次请求输入标签；无自动降密 | 禁止跨角色摘要泄漏；需要新显式授权或新 Run |
| R0-11 | 未配置的外部工具、MCP、Langfuse、vLLM 不阻塞 core；P0 内置 skills | 保持离线可用，保留扩展点 |
| R0-12 | DecisionEngine 固定 status 优先序与整数权重（basis points） | 避免浮点和条件/并列的歧义；UI 可输入百分比，服务端转精确整数 |
| R0-13 | 首发自托管 loopback，管理员初始化邮箱/密码账号，不开放公网自由注册；公网部署另审 | 不承诺无条件上线公网；MVP 账号隔离仍完整 |
| R0-14 | 初始默认费用/Token 等保留 V2.0；未知外部调用不自动重试；用户主动批准仍受硬预算 | 防止因供应商不支持幂等而重复扣费 |
| R0-15 | 原始资料删除立即撤销来源及依赖派生物的访问；历史元数据可保留不含敏感内容的删除占位符 | 不把“不可变历史”误解成永不删除隐私内容 |

## 3. 全局不变量
- INV-01 所有 owner/session/run/version 引用必须匹配服务端授权；不从用户输入信任 owner_id。
- INV-02 InputSnapshot 不可变；ContextVersion/PlanVersion 从0起连续；DecisionContract 从1起；Run version 从1起；Event seq 从1起。初始化尚无 Plan 用 null。
- INV-03 同一逻辑操作仅一次业务效果；每次外部请求独立 attempt，费用未知不能归零。相同幂等键不同请求体返回409。
- INV-04 所有业务状态、事件、正式产物写入在同一事务内；checkpoint 另写，恢复以 journal 对账；旧 epoch 不得写业务或 checkpoint。
- INV-05 首轮观点及研究互不可见，屏障前不向前端暴露正文；每批专家共享同一 context/plan revision；Agent 无直接正式写权。
- INV-06 pause/stop ACK 后不得接受新的可计费 attempt；已预授权且开始派发的请求可能仍产生费用；安全点确认与 ACK 区分。
- INV-07 固定预算、有限轮数、有限重试；不越界继续，不以模型自述结束作为权威。
- INV-08 FAIL 候选不参与推荐；UNKNOWN 不可无条件推荐；关键证据不足时允许无法推荐；保留少数派。
- INV-09 terminal Run 不原地恢复，继续讨论 child Run；不得修改已发表历史，删除/撤权例外按安全契约。
- INV-10 不允许密钥、隐藏推理、原始未授权材料进入事件、日志或外部 trace；local_only 无公网请求。
- INV-11 所有评估引用当前 Plan/Context/DecisionContract/Policy 四版本；变化即失效，不能用于新推荐。
- INV-12 同一个已发布事件序号不可复用；无授权内容用安全占位而非游标缺口；SSE 断线不取消运行。

## 4. 命名、数据类型及限制
UUID 文本小写标准格式；UTC RFC3339 时间；SHA256 64位小写 hex；所有 ID 由可信服务生成（模型只使用已提供引用或临时候选 key）；整数非负/有界；金额用整数微美元 USD (1 USD=1,000,000 micros)，本地费用 null；weight_bp 总和10000；score_milli 0..5000 对应0..5分（保留三位）；priority 各属性 0..1000。禁止 NaN/Inf、隐式数字字符串转换、未知字段。Schema 仅使用 JSON 原生类型；跨字段约束需领域校验。字符串长度、数组数量按 schema 与服务限制中较严格者。所有模型输出皆不可信，未通过结构/引用/权限/版本/业务门不得提交正式产物。

## 5. 配置默认（设计值，非实测）
max_rounds=2（1..3），max_issues=8，max_batches_per_round=3，max_calls=40，max_tools=20，max_tokens=100000，max_active_sec=900，max_cloud_cost_micros=2000000，per_user_active_runs=1，local_concurrency=1，文件20 MiB/10份。等待输入/暂停最长7天（管理员可收紧，过期 STOPPED）；排队最长24小时（过期未执行 CANCELLED，已执行 STOPPED）。墙钟 active 指 RUNNING/PAUSE_REQUESTED/在途 STOP_REQUESTED 的执行时间，含崩溃前租约区间保守计入，不含排队/用户等待；所有 deadline 由 DB UTC 时间推导，未派发请求不超时预算。默认模型 timeout 60s、工具20s，lease 30s/heartbeat 10s；超时实际取剩余预算最小值。价格/模型窗口来自探测或可信配置，未知时严格预算模式拒绝。参数可在未来 ADR 修改，不作真实性或性能保证。


---

# CT-01/02/03 GraphState、Agent 与工作流契约

## 1. GraphState（schema: GraphState）
GraphState 是 LangGraph 可序列化运行状态，不是完整业务状态。其字段如下；JSON Schema 是精确结构。启动后所有值由服务端注入，不开放给用户直接写入。

| 字段 | 类型 | 读写规则 |
|---|---|---|
| run_id, session_id, snapshot_id | UUID | admission 固定，任何节点不得改 |
| contract_version, graph_version | string | 固定；运行版本不兼容时拒绝恢复 |
| stage | INITIALIZE/INDEPENDENT/ISSUES/DELIBERATE/ASSESS/FINALIZE/DONE | dispatch/commit 单写 |
| cursor | 见 Cursor | dispatch/commit 单写；逻辑工作单元，不是 Python 节点地址 |
| context_version, plan_version | int, int/null | 只在正式提交后刷新 |
| round_no, batch_no | int | 初始0；审议时 round 1..3 / batch 1..3 |
| active_batch_id | UUID/null | schedule 生成，commit 清理 |
| assignment_ids | UUID[] | schedule 或 independent_prepare 固定本批清单 |
| results | map assignment_id -> result_ref | 并发分支唯一允许 reducer 字段；同键同值幂等，同键不同值 fail-closed |
| pending_input_id | UUID/null | clarify_prepare/consume_input |
| last_committed_op_id | UUID/null | commit/dispatch 重建；不以 graph 字段判断是否已经提交 |
| boundary_seq | int | 最近已提交业务边界号；不等于 SSE seq |

Cursor 枚举见 schema；状态没有 messages、API key、原文、模型对象、预算计数权威、lease token。lease_epoch 属于 Runtime Context（由当前 Worker 注入，不从 checkpoint 复用）。并发分支返回单一 results map entry，不直接更新任何标量。join 从 DB 复读预期 assignments 与结果；稳定排序 role_id、assignment_id，不依赖完成顺序。调度以数据库提交游标为准，GraphState 滞后时重建；不得让模型输出任意 goto。

## 2. 图节点和执行边界
节点表 `matrices/node_contracts.csv` 为完整入口/出口/写权限。主图按 stage dispatch 一次逻辑工作单元后 END，Worker 在同 thread_id=run_id 上进行下一段；段落输入仅包含从 DB 对账得到的 GraphState。普通暂停在调用门阻止新 attempt、让当前段落退出，持久化 boundary 后确认 PAUSED；再次进入 dispatch，复用已完成的 assignment，不重启整个 run。只有真实澄清/降级批准进入单一 `wait_input` 纯节点 interrupt；恢复使用针对该 pending_input_id 的已提交 answer_ref，Command(resume=...)；若图恢复标记不存在则从 DB wait marker 重建等待节点，禁止重放外部调用。框架级 durability=sync 作为建议实现并在 R1/R3 验证；不能替代业务 journal。禁止无预算的框架自动重试或隐式工具调用。

```mermaid
flowchart TD
 S[dispatch from journal] --> C{control gate}
 C -->|stop or limit| P[partial finalize]
 C -->|pause| Y[checkpoint boundary and yield]
 C -->|needs input| W[wait_input interrupt]
 C -->|eligible stage| I[prepare assignments]
 I --> A[parallel expert tasks]
 A --> J[join persisted results]
 J --> M[moderator proposal if needed]
 M --> V[validate and commit]
 V --> E[END segment]
 E -. next invocation .-> S
 W -. answer_ref .-> S
 P --> T[terminal]
```

主路径：initialize → independent_prepare → independent_execute (3并发) → release_barrier → extract_issues → schedule/debate/adjudicate/commit 循环 → evaluate → rank → finalize。每个外部请求之前经过 call gate；每次 stage/批次边界经过 command gate。批次指同一 issue 的一个 panel；初始三专家构成特殊 batch。pause 中途阻止新请求，已完成私有 artifact 可存；恢复后只补缺席/未开始任务，原 context 与 plan 不变。内容命令要等该批次（包括初始屏障）正式结束；UI 标明预计生效边界，不承诺下一个 token 生效。用户 stop 优先，不再为生成报告调用模型。

## 3. AgentTask 与 AgentResult
可信任务 envelope（AgentTask）由 Runtime 生成；模型仅接收 ContextBuilder 允许的投影与指定 output schema，不能自报运行 ID、权限、使用量、模型、置信概率或 verification 状态。角色固定 proposer/skeptic/pragmatist/moderator；任务类型 INITIAL_OPINION/ISSUE_EXTRACTION/DEBATE_RESPONSE/ADJUDICATION/OPTION_ASSESSMENT。各类型输入均带 assignment_id、run_id、context_version、base_plan_version、issue_id（可空）、role、prompt/skill versions、context_manifest_id、allowed_tool_ids、deadline、max_output_tokens；真实消息内容由 ContextManifest 对应的受限构建器产生，不在 GraphState/事件中保存。

| 类型 | 角色 | 模型输出 schema | 限制 |
|---|---|---|---|
| INITIAL_OPINION | 三专家 | InitialOpinion | 独立 context；至少一主张、一假设；候选/风险/行动；不能读取别的专家 |
| ISSUE_EXTRACTION | moderator | IssueExtraction | 从已发布意见提取候选与议题临时 key，引用原主张；服务分配 ID、依赖拓扑验证 |
| DEBATE_RESPONSE | panel专家 | DebateResponse | 对已有 issue/claim 响应、支持/反对/条件意见、依据、变化、追问；不能直接修改 plan |
| ADJUDICATION | moderator | Adjudication | IssueResolutionProposal 与 typed Patch；不能自报真实共识，程序验证 |
| OPTION_ASSESSMENT | moderator | OptionAssessmentProposal | 每候选逐项硬约束和评分建议；引用证据、未知原因；不输出最终推荐状态 |

AgentResult 是服务端封装：assignment_id、outcome SUCCESS/FAILED/SKIPPED、artifact_id/null、error_code/null、attempt_ids、context_manifest_id；SUCCESS 必须对应类型正确的已持久 artifact，FAILED/SKIPPED 不得伪造发言。所有模型响应先 Pydantic strict 校验、引用/标签/业务校验；失败一次修复，仍失败记录缺席。模型协议要求引用服务提供的 evidence_id，禁止 URL/页码自由编造。主张类别 FACT/ASSUMPTION/OPINION/TO_VERIFY；FACT 必须有可访问 evidence，定位核验不等于语义支持。无有效证据的事实降为 TO_VERIFY 或拒绝（记录 validator reason），不能保留 FACT 标记。模型 reasoning_summary 是公开论证依据，不是隐藏思考原文。

## 4. 独立屏障及调度
初始意见先独立生成，所有专家共享用户任务及允许资料但独立研究结果。结果写 staging artifact，事件仅进度无正文；3/3 通过则事务统一发布；2/3 等待用户明确同意降级（拒绝→STOPPED partial）；<2→FAILED_FINAL partial。屏障不随 UI 逐条先发布。混合模型的“发布”仅代表对用户可见，角色仍按标签授权读取。

自动议题最多8个，超量登记 overflow（问题摘要、原因、影响；不消失）。Issue DAG 依赖必须存在且无环；只有依赖全部 RESOLVED 且不影响当前证据条件才 eligible。用户强制议题/硬约束优先，再用整数 priority=4*impact+3*conflict+2*evidence_gap+user_interest（0..10000），并按 creation_seq、issue_id 稳定排序。未解决前提不能通过投票绕开。FAST_PASS 仅针对实质无冲突且证据充分的议题，必须给理由；关键 UNKNOWN、用户 MUST_DEBATE、证据冲突不允许 FAST_PASS。PARKED 原因枚举 BUDGET/DEPENDENCY/EVIDENCE/OUT_OF_SCOPE/ROUND_LIMIT/NO_PROGRESS/ROLE_UNAVAILABLE；overflow 不占调度槽但列报告。

每轮最多3个 issue slot，每 issue 每轮最多一次；首次分配时占槽，失败重试/恢复不重复占槽。第1轮开始于初始 Plan V0，默认2轮最多3轮；无 eligible 自动结束，余下未覆盖标 PARKED。面板规则：新方案/价值 proposer+skeptic，成本/实施 pragmatist+skeptic，证据/反例 skeptic+原主张者（相同则 proposer），关键硬约束或跨维度全员；指定专家必须纳入下一相关 panel；指定 moderator 进入主持人澄清/议题处理。面板至少2人；缺席造成有效发言少于2不得形成正式 resolution，记录缺席并等待用户选择重试（仅剩预算与次数允许）、跳过或终止。没有成员可继续时 partial 或明确 PARKED。

Moderator 仅建议，PolicyValidator 检查所有 unresolved objections（反对方、回应、证据或待核实）、约束和版本；有实质未答异议/关键证据缺口只能保留开放议题或条件结论，不得写 RESOLVED 为事实已确认。共识只是可接受的有条件结论，不是客观真值。连续两轮实际完成且均无新的可验证 evidence ID、实质 claim/objection 或有效方案变化才软停止；重复内容语义判断由辅助评审并记录，不能由模型单字段触发；预算、stop、权限始终优先。

## 5. ContextManifest
服务记录 snapshot、role、assignment、context/plan、prompt/skill/policy 版本、ordered item refs、来源标签、token_estimate、input_digest；证据内容临时读取。系统规则/目标/硬约束/当前议题/必要反对意见优先；历史只保留与本议题相关且被授权的片段与近两轮摘要。不能装入则拆任务或等待输入，不静默删硬约束。任何摘要继承整次生成输入标签；首轮屏障前的 agent-local 内容不写共享通道。评测标签和别的 Session 永不进入 manifest。

边界补充：达到审议轮次/槽位上限本身是预期的调度退出，不自动视为运行失败；保留未决议题并进入评估。只要预留的评估资源足够且最终报告合同完整，可以 COMPLETED（推荐状态独立）。只有无法继续必要阶段、调用/Token/金额/active 时限硬门阻断，才 STOPPED partial。工具额度耗尽禁止新工具调用，允许在已有证据和剩余模型额度下完成评估；必要证据缺失时保守降级。模型/工具预算的具体硬门不得因调用者是 Moderator 而豁免。


---

# CT-04/05/06 Run、命令及事件协议

## 1. 状态模型
Session DRAFT/READY，删除为 tombstone；POST runs 完成 admission 后直接创建 QUEUED（version=1），并创建唯一 active job。Run 枚举 QUEUED/RUNNING/PAUSE_REQUESTED/PAUSED/WAITING_INPUT/STOP_REQUESTED/FAILED_RETRYABLE/COMPLETED/STOPPED/FAILED_FINAL/CANCELLED；终态最后四种。合法迁移完整表见 `matrices/run_transitions.csv`；未列转换一律拒绝。Run.state_version 对外统一命名 run_version；每次控制迁移、context/plan/issue/报告正式提交递增一次，同一事务多项变更只增一次。事件、usage、lease heartbeat 不独立增 run_version。初始失败不足2专家属于 FAILED_FINAL；用户主动结束、预算/active deadline、等待到期属于 STOPPED partial；正常完成未能推荐仍 COMPLETED。QUEUED 从未执行取消为 CANCELLED；已执行的恢复队列取消走 STOP_REQUESTED。除 CANCELLED 外终态均须有 Report（失败可 deterministic partial）。

所有迁移通过 RunStateService，事务 lock run row，校验 expected_version（用户请求）或合法旧状态和 fencing（Worker）。STOP_REQUESTED 后不能 commit COMPLETED；如果完成事务先赢，后来的 stop 返回409/终态说明；用户命令优先于尚未提交的下一步。API 可对未运行的 PAUSED/WAITING_INPUT/FAILED_RETRYABLE/QUEUED 直接记录 stop 并创建只做终止的 job，避免死锁。STOP 的 partial 只使用已授权、已持久 artifact；初始未发布意见可列完成进度但不破坏屏障。

## 2. CommandRequest（discriminated union）
共用字段 idempotency_key(UUID), expected_run_version(int), type, payload。所有命令先认证、资源授权、幂等键查找；同 key 同 canonical request hash 返回原 command_id 与当前状态，即使版本已变；不同 payload 409 IDEMPOTENCY_CONFLICT；首次提交校验 expected_version。控制命令 pause/resume/stop/retry/cancel/answer（answer 需 pending_input_id）；内容命令 question/instruction/add_source/update_decision_contract/reopen_issue。终态拒绝新命令（继续讨论独立 endpoint）。命令状态 PENDING→APPLIED/REJECTED/EXPIRED/CANCELLED；终态不可再改。控制命令可在受理事务中同时触发状态转换并 APPLIED（pause 是请求已应用、并非 PAUSED；后者靠确认事件）。内容命令先 PENDING，下一个完整批次边界按 created_seq 顺序逐条校验生效；新材料未 READY 则保留 pending，不阻塞其他内容命令，直到 READY/FAILED/过期；FAILED→REJECTED。内容修改只形成新 ContextVersion，不改历史。命令 APPLIED 需 effective_seq 与 context_version；question/instruction 另有 response_refs、response_status=PENDING/ANSWERED/UNANSWERED，不能把 applied 当已回应。目标固定 role 或 all；targeted 正文只目标可读，明确 allow_moderator_body 决定是否主持也可读，后续可见性和出域仍受标签控制。定向问题必须形成待回应议题，无法在槽位/预算内回应则报告未答。

控制优先级：删除/撤权、安全违规阻止调用与读取；STOP > PAUSE > 继续/回答 > 内容提交 > 调度。answer 的 payload 由 wait 类型校验（CLARIFY: text；DEGRADED: approve/skip/stop；UNKNOWN_OUTCOME: retry/stop）；仅一个 outstanding pending_input；重复答案幂等，过期拒绝。PAUSED 不接受 answer 除非有对应 pending input（本版状态互斥，不产生双等待）；WAITING_INPUT 不接受 pause，已在等待；resume 仅 PAUSED；retry 仅 FAILED_RETRYABLE。PAUSE_REQUESTED 时 resume 拒绝，允许 stop。暂停确认必须所有已获 dispatch permit 的 attempt 已完成/超时/标 unknown、未完成 assignment 已登记、fenced checkpoint/boundary 完成。暂停接受后禁止发新 permit；网络传输已获 permit 的请求不保证撤回。

## 3. API 版本与响应
保留 `/api/v1`；cookie 会话+CSRF 写保护，owner 由服务端身份获取。资源不存在/越权统一404，未认证401；422字段验证；409版本/幂等/非法迁移；429预算/限速；503暂时不可用。错误 envelope ErrorResponse。ID 类型 UUID；列表 cursor+limit（默认20最大100），稳定按 created_at,id；状态写入仅 API/Worker 应用服务，前端不能写任意 state。HTTP 202 只表示已受理，不表示模型完成。

| API | 请求/响应契约 |
|---|---|
| POST /auth/login, /auth/logout | email/password；成功204安全 cookie；注销撤销会话；无公开注册 |
| GET/POST /sessions | list summary / SessionCreate →201 SessionView |
| GET/PATCH/DELETE /sessions/{id} | SessionView / SessionCreate+expected_version →200 /204 tombstone；活跃 Run 不允许改原快照 |
| GET/POST /sessions/{id}/sources | SourceView list / multipart file+egress consent →202 SourceView |
| GET/DELETE /sessions/{id}/sources/{source_id} | SourceView /204撤权；GET .../content 授权读取；POST .../retry →202 |
| POST /sessions/{id}/runs | StartRunRequest →202 RunView；必须 READY；同 session/key 唯一 |
| GET /runs/{id}, /snapshot | RunView / RunSnapshotView（同读事务 as_of_seq） |
| POST /runs/{id}/commands | CommandRequest →202 CommandView |
| GET /runs/{id}/commands/{command_id} | CommandView |
| GET /runs/{id}/events | SSE，游标协议见下 |
| GET /runs/{id}/issues, /plans, /assessments | 对应结构列表，带 as_of_seq；历史版本只读 |
| GET /runs/{id}/report, /report.md | ReportVersion / Markdown；未生成202，撤权后内容重新投影/不可读 |
| POST /runs/{id}/continue | StartRunRequest+父 run/report 引用，由服务验证 terminal 及可见性，202 child RunView |
| GET/POST /model-connections | ModelConnectionView / ModelConnectionCreate →201 |
| POST /model-connections/{id}/probe | 合成 probe，200 CapabilityProfile，503连接失败 |
| PATCH/DELETE /model-connections/{id} | 新配置版本（CAS）/204撤销；不改在途绑定 |
| GET /health/live, /health/ready | 200/503 不暴露内部连接、秘密 |

精确数据形状见 schema registry；multipart/流式/Markdown 为非 JSON 传输。正式 OpenAPI 与生成 TS 属 R1 实施物，API 行为未验证。所有删除与模型配置版本也须 session/owner 审计（无 run 的事件用 owner audit log，不占 Run seq）。

## 4. EventEnvelope / SSE
`event_id` UUID，`run_id` UUID，`seq` 从1开始单调、无提交间隙，`type`，`schema_version`，`timestamp`，`trace_id` 可空，`run_version`，`payload`。事件词典见 CSV；event payload 仅受控 ID/状态/摘要字段，不含原始模型请求、私密正文或 key。事件按 run 行锁分配 seq，业务和事件同事务；多事件事务按字典规定顺序（实体变化→命令 applied→state_changed→确认/终态附加事件），失败全部回滚，不提前推送。用户快照用 REPEATABLE READ 或等价一致性读取得 as_of_seq，客户端先装快照再从该 seq 之后订阅；SSE id 为十进制 seq，event 为 type，data JSON envelope。Last-Event-ID 优先于 cursor，二者冲突按 header；负数/超当前 seq 拒绝并要求刷新；游标过旧返回 reset 信号（不写业务事件）后关闭并拉快照。心跳 comment 20s，不占 seq。前端按 run_id+seq 去重，发现缺口重连，从最后连续 seq 回放；未知类型仍推进游标，major 不兼容刷新并显示升级提示。连接失效、注销或删除立即阻断下一次读取，关闭 stream；历史数据访问同样受实时授权。敏感/撤销事件用 `event.redacted` 同 seq 占位，防止重连死循环。事件是业务变化通知，正文需独立资源授权；禁止把 SSE 当内部 thought stream。

补充读取合同：GET /runs/{id}/messages?cursor=&limit= → PublishedMessage 列表（按 published_seq）；GET /runs/{id}/claims/{claim_id} → PublishedClaim；GET /runs/{id}/evidence/{evidence_id} → EvidenceRef，正文需授权的 source content 读取；均需实时标签/owner检查，撤权返回404。RunSnapshotView 包含 pending_input 对象（问句、允许选项、过期时间）和对应 ID；二者必须一致。Session PATCH 使用 SessionUpdate，模型 PATCH 使用 ModelConnectionUpdate（api_key=null 表示沿用已存在密钥，仅新连接 null 表示无密钥；撤销用 DELETE）；continue 使用 ContinueRunRequest，父报告必须属于路径中的 terminal Run 且同 Session。所有列表统一 items/as_of_seq（run 列表）/next_cursor，具体类型见 API 矩阵；不承诺未生成报告的响应正文为完整 ReportVersion。展示层数据模型为授权投影，任何 redacted 内容不得原样返回。


---

# CT-07 Checkpoint、Journal 与可靠执行

## 1. 四类权威记录
- Run/Domain DB：正式版本、命令、业务执行游标、状态唯一权威。
- ExecutionJournal：逻辑操作及每次 attempt 的输入摘要、预留、结果、提交证据；操作状态 PLANNED/COMMITTED/ABANDONED，attempt 状态 RESERVED/DISPATCHED/SUCCEEDED/FAILED/UNKNOWN_OUTCOME/CANCELLED（RESERVED 取消仅限尚未授予 permit）。
- LangGraph checkpoint：thread_id=run_id、graph_version、checkpoint_id、boundary_seq、state_digest；非业务状态权威。检查点与 SQLAlchemy 业务事务不假定共享连接。
- EventStore：已提交业务事件的只读时间线，不以浏览器回放结果修复 DB。

## 2. Worker、租约及 fencing
Jobs(kind RUN/PARSE/PURGE) 具备 unique active job per target/kind、status、lease_until、lease_owner、lease_epoch、due_at；run job 的 epoch 以 Run 单调计数器为准。DB UTC clock 判定租约；事务 SKIP LOCKED 认领 QUEUED 或租约过期的 RUNNING/PAUSE_REQUESTED/STOP_REQUESTED；接管只允许合法状态，不把 PAUSE_REQUESTED 强行变为 RUNNING。每10秒续租，默认30秒 lease；无租约或过期的 Worker 停止新任务。所有业务写、attempt permit、checkpoint put/put_writes/delete 需持同一 Run 行锁检查当前 epoch、有效 lease 和 tombstone；旧 Worker 的结果仅可通过受限结算入口附加到账务 attempt（不能发布内容、推进状态、释放其他预留），迟到记录单独审计。Checkpointer 的 PostgreSQL 写入实现必须在同一事务内执行 fencing 检查；不能用先检查再另连接写入的 TOCTOU 方式。如果标准 saver 不支持，R1 spike 实现带 fencing 的适配器或采用 epoch 隔离命名空间+仅由当前 epoch 发布权威 checkpoint 指针（变更 ADR 后才允许）。此为 R1 阻断项，不假设已被 LangGraph 原生保证。

## 3. 操作标识与事务
逻辑 operation_id 由服务端 UUIDv5 或持久唯一组合键生成：run_id, graph_version, cursor, stage/round/batch, assignment_id 或 deterministic step_slot, context_version, base_plan_version；不同逻辑工具步附 tool_step_index，重试不改变 operation_id。输入摘要为规范化有序 JSON SHA256（不含密钥、lease epoch、时间噪声）；同 operation_id 不同 digest 拒绝并报 JOURNAL_DIVERGENCE。每个 attempt_id 唯一，attempt_no 自1递增，默认 max2（超时和修复合计，不是各2次）；同一次物理请求禁止 SDK 隐式重试。若新上下文改变，必须新 operation，不用旧 digest 覆盖。

执行顺序：
1. 锁 run，核对 fencing、状态、授权、预算；查询 journal。COMMITTED 复用 artifact；已 RESERVED 未 dispatch 的可撤销/重新预留；DISPATCHED 不明进入对账。
2. 持久化 PLANNED、attempt RESERVED，按输入估计最大 token/费用预留。临发网络前在同一事务授予 dispatch permit，将 attempt 标 DISPATCHED，检查最新控制/授权；commit 后才网络 I/O。此点为“调用已开始”的逻辑边界；进程可能在 permit 与实际发送间崩溃，按 UNKNOWN 保守处理。
3. 调用外部服务，超时/断线可能已被供应商处理。成功响应先验证 schema、证据、权限；格式错误也结算用量。锁 run 后提交 artifact、journal COMMITTED、业务游标与版本、事件、usage 结算（同一事务）；只有获得有效 fencing 的业务结果可提交。并行分支只提交私有 staging result；join 才发布。
4. 图节点返回引用并同步持久化 checkpoint，记录 boundary_seq、state_digest。应用层以 DB journal 为准；不能因 checkpoint 写入失败而反向删除已提交 Plan。DB 事务失败时不产生产品事件；已发外部请求仍需按 attempt 结算。

## 4. 故障恢复决策表
| 断点 | 持久证据 | 恢复动作 | 禁止 |
|---|---|---|---|
| 预留前崩溃 | 无 attempt | 重新计算/申请 | 复用不存在的产物 |
| RESERVED 后、permit 前 | 无 DISPATCHED | 取消预留或接管同 attempt 并重新检查 | 把未发请求计费为实际用量 |
| DISPATCHED 后、结果未知 | attempt 可能产生费用 | UNKNOWN_OUTCOME，保留估计上界；先供应商对账；不可确认则 WAITING_INPUT 选择 retry/stop | 默认自动重试/归零 |
| 结果/业务已提交、checkpoint 未写 | journal COMMITTED | 直接复用 artifact，重建 dispatch cursor；不重复发言/计费 | 再调模型 |
| checkpoint 超前于业务 | boundary_seq/refs 无对应提交 | 丢弃不可信游标，从最近 DB 已提交 boundary 重建；无法对账 FAILED_RETRYABLE | 写旧 plan 覆盖 DB |
| 分支部分完成 | staging results + assignments | 保留成功分支，只补未完成合法任务；join 校验完整清单 | 重启全部分支 |
| 旧 worker 晚到 | epoch 不匹配 | 拒绝 business/checkpoint；仅独立 attempt 结算可受限接受 | 产生重复事件或回退 cursor |
| pause/stop 与调用竞争 | 控制状态和 permit 顺序 | 行锁确定谁先；已派发请求 drain，未派发拒绝 | 宣称暂停立即停费 |
| stop 与 complete | 状态事务顺序 | stop 先→partial STOPPED；完成先→stop 409 | STOP_REQUESTED→COMPLETED |
| WAITING_INPUT 已答、图未 resume | answer_ref 已持久 | 恢复同 pending_input；consume 幂等；已消费则 dispatch | 重复执行回答作用 |
| 来源撤销/会话删除 | tombstone | 立即拒绝读取/新调用，停止运行，过滤已生成内容 | 恢复旧 checkpoint 读已删资料 |

UNKNOWN_OUTCOME 的重试需用户批准且尚有预算和次数；已知失败（明确未处理的429/连接拒绝等）允许一次有限退避重试；无法证明未计费的超时不是“已知失败”。失败修复与调用均计入预算。用户不批准、等待过期→STOPPED partial。恢复时间上限由 active budget 与等待 TTL 约束。普通暂停/恢复与真正 interrupt 的区别见 CT-03；LangGraph interrupt 恢复会重执行节点前缀，故 wait_input 不执行写入/网络，只返回 answer ref。参考官方：https://docs.langchain.com/oss/python/langgraph/interrupts 与 https://docs.langchain.com/oss/python/langgraph/persistence （2026-12-02 核对）。

## 5. Budget ledger 一致性
维度分别计算：spent+reserved+uncertain+next_max <= cap；金额 micros、Token（输入+输出+供应商计费的其他 token）、call_count、tool_count。call_count/tool_count 在 permit 消耗一次，UNKNOWN 不归还；reserve 在提交事务持 Run budget 行锁；settle 同 attempt id 幂等，实际低于预留释放差额；UNKNOWN 转 uncertain 不重复计入 reserved；后续确认从 uncertain 移至 spent。实际供应商收费超过预估上界时如实记账并停止新调用、审计 BUDGET_OVERRUN，不篡改账本；估算金额不是账单绝对保证。严格预算模式不允许无法给出可信上界的模型。并发许可在数据库或可跨 Worker 的可信信号量中受限，不能仅靠 Python 进程内 semaphore 实现全局配额。必须预留最终评估所需资源；不足不调用 LLM，输出 deterministic partial。报告列 actual/estimated/uncertain、model/tool 请求次数、elapsed/active、local cost null。调用最大输出与上下文限额先裁剪；不允许通过修复、工具循环、重试绕过资源门。

## 6. 恢复验证门
R1 验证 PostgreSQL checkpointer 与业务游标一致、epoch fencing 的技术可行性；R3 用真实 DB+fake provider 在每个断点注入故障并检查：单 Plan 版本、唯一 event seq、旧 worker 无写权、结果不重复、未知费用不丢、已知完成不重发、terminal 报告完整。R4 加真实 provider timeout/撤权/网络测试；不得用仅内存 mock 宣称通过生产恢复。回滚仅指事务失败或重建执行游标；历史正式版本不可回退覆盖。升级保留原 graph 版本或先排空并导出恢复证据。


---

# CT-08/09 数据、权限与存储契约

## 1. 逻辑数据模型及唯一键
所有资源 UUID；实体 FK 必须验证同 owner/session/run，复合外键或事务中做约束；拒绝客户端伪造跨域引用。表名为实施基线，物理索引和 Alembic R1 生成。

| 表/实体 | 唯一性与重要字段 | 写入所有者 |
|---|---|---|
| users/auth_sessions | user_id、normalized_email 唯一、Argon2id hash、session expiry/revoke | Auth |
| sessions | session_id、owner_id、version、status、config、tombstone | SessionService |
| sources/source_versions/chunks | source_id/version；chunk_id；同 session+sha256 去重；locator、parse status、labels | EvidenceService |
| model_connections/connection_versions/secrets | connection_id/version；owner、capability、secret_ref；secret 单独 AEAD | ModelService |
| runs/input_snapshots/context_versions | run_id、parent_run_id、run_version、graph version、boundary_seq、epoch；run+context_version | Admission/Run/ContextService |
| jobs | job_id、target、kind、active 唯一、lease | JobService |
| agent_assignments/agent_artifacts/context_manifests | assignment_id 唯一、role、input_digest、版本、outcome；artifact 不可变 | Harness |
| claims/opinions/debate_messages | claim_id/message_id；published_seq；label；source artifact | Barrier/PanelWriter |
| issues/issue_revisions/issue_overflow | issue_id+revision；question、status、route、dependencies、reason | IssueService |
| panel_batches | run+round+batch unique；run+round+issue unique；assignment set | Scheduler |
| plans | run+version unique；context/base/patch/option snapshots | PlanWriter |
| decision_contracts | session+contract_version unique（服务分配） | DecisionContractService |
| assessments | run+option+plan+context+contract+policy unique | AssessmentService |
| recommendations/reports | run+report_version unique；recommendation ID，parent_report_id，版本四元组 | ReportService |
| commands | run+idempotency_key unique；request_hash、status、effective_seq、response refs | CommandService |
| events | run+seq unique；event_id unique；type/payload | EventStore via transaction |
| execution_ops/attempts/usage_records | operation_id unique；operation+attempt_no unique；attempt_id usage settlement unique | Journal/Budget |
| boundary_records/checkpoint_ptr | run+boundary_seq unique；cursor digest/ref；checkpoint pointer fenced | Runtime |
| audit_log/deletion_jobs | owner+audit_seq；tombstone、scope、purge state | SecurityService |

引用结构：EvidenceRef 由 EvidenceRegistry 产生；document 必含 source_id/version/chunk_id、locator、span_hash；web 必含 url/title/retrieved_at、provider retrieval ref；假设不伪造 evidence ID，使用 Claim.kind=ASSUMPTION/OPINION/TO_VERIFY。PDF physical page 1 起，DOCX paragraph 1 起，TXT/MD line 1 起；解析失败或 revoked 文件不能生成有效引用。locator_verified 只表示存在和 hash 匹配，semantic_support 单独为 UNREVIEWED/SUPPORTED/UNSUPPORTED，后两种只由明确审查/人工记录，不信任模型自报。网络摘要标外部未人工核验。保存来源版本、parser version 与授权标签。模型只获有权读取的 evidence IDs。

## 2. 数据权限矩阵
角色：owner（实际人类用户）、other user、API、worker domain service、expert、moderator、evaluation runner、deployment admin。管理员通过受控运维流程管理基础设施，并非天然拥有产品 API 读取他人资料权限；DB 超级用户技术上可访问，不能承诺防宿主机管理员。用户只访问本人 Session/Run；所有 REST/SSE/原文件/导出、模型连接均校验 scope；不同用户均404；无权限不泄露资源是否存在。

| 对象 | Owner | Expert | Moderator | 服务写权限 |
|---|---|---|---|---|
| 原始目标/约束 | R | 授权R | 授权R | Admission/Context |
| 私有源文件/chunk | R | 仅 scope 内检索 | 授权R | Evidence |
| 屏障前 agent-local 内容 | 只看进度 | 仅自己的 | 不可见正文 | Harness staging |
| 已发布观点 | R（撤权除外） | 授权R | 授权R | Barrier/PanelWriter |
| 定向用户正文 | R | 仅目标 | 用户显式授权才 R | CommandService |
| Issue/Plan/Assessment | R | 授权快照R | 授权快照R | 仅 Domain Services |
| Checkpoint/Journal | 默认无直接 API；可看脱敏摘要 | 无 | 无 | Runtime/Journal |
| Key/secret | 只写不回显 | 无 | 无 | ModelService/Gateway 解密最小范围 |
| Run state/events | R/提交命令 | 无直接写 | 无直接写 | RunService/EventStore |
| 评测答案标签 | 无生产 API | 无 | 无 | 独立 eval runner |

跨 Session 默认无自动共享，即使同 owner；child Run 需在同 Session 按父报告/来源现有授权复制引用并创建新快照。长期用户记忆 P1 opt-in；P0 不跨会话注入。用户命令不能提升工具权限、重写系统策略或向任意 URL 发送内容。

## 3. 端到端信息流标签（DataLabel）
每个内容对象含 origin_ids、sensitivity PUBLIC/PRIVATE/RESTRICTED、allowed_roles、allowed_receivers（精确连接版本的 recipient ID 或内部 principal；不使用 all-cloud 通配）、visibility OWNER_ONLY/TARGETED/SHARED、source scope。owner 是本地授权显示接收方，不等于云端模型获授权。未授权默认拒绝。派生对象计算 origin 并集、sensitivity 最大值、roles 与 receivers 取交集、visibility 最严格；空交集表示不能发送该派生内容。对每次模型输出保守继承完整 prompt/工具结果输入的标签，不采用模型自称只用了某条证据。Moderator 若无法读受限观点，只收到不含正文的状态占位，推荐标依据不足或请用户显式授权/使用新本地绑定 Run；禁止默默摘要后发送。用户显式授权更新形成新的 consent/context 版本，旧 artifact 不原地降密；先前已发送给第三方的数据无法撤回。目标 Agent 不能通过公开发言绕过定向正文的角色范围，用户可查看受限结果并知晓其他角色无权读取。

EgressGuard 检查每个 model prompt、tool args/query、tool result downstream、trace payload、export、前端外部资源加载。local_only 仅允许管理员设置的本地模型地址/本地服务与材料；外部模型、搜索、MCP、遥测、CDN 禁止；网络层出站默认拒绝，离线首次安装需预下载制品。cloud_allowed 仍需连接具体授权、label 通过；禁止默认回退其他模型。云端调用记录 receiver、connection_version、input_digest、policy、allow/deny（不记录敏感原文）；远程 provider 的数据政策须提示用户。web_search 查询也可能泄露私密信息，不能只对文档做检查。Hosted DNS/IP 每次连接校验，阻止私网/loopback/link-local/metadata/重定向与 rebinding；self-hosted 仅管理员 allowlist 模型主机，通用 web tool 仍不可读内网。

## 4. 删除、密钥、文件及审计
删除 Source 或 Session：同事务 tombstone、撤销所有 API/SSE/export/worker 新读取；活跃受影响 Run 转 STOP_REQUESTED（Session 删除则直接禁止用户访问）；派生物按 lineage 闭包过滤正文、替换历史事件为安全占位、停用对应 checkpoint；后台清理原件/chunks/派生内容/checkpoints/traces、缓存及数据库正文；保留最小非敏感审计元数据，不能保留可重建原文的摘要。DB+文件+加密密钥备份；恢复时先应用 tombstone，再开放服务。建议在线24h、备份30天到期，属于运营目标未验证；导出已下载到用户设备和第三方已接收数据无法远程撤回。删除与暂停/结果晚到事务竞争必须注入测试。

账号：默认 loopback、自托管管理员初始化账号，Argon2id、HttpOnly Secure（HTTPS 下）SameSite cookie、CSRF token、会话注销/到期、速率限制；明文 HTTP 本地开发只限 loopback，公网必须 HTTPS。密钥 AEAD 加密/环境引用、轮换、仅网关解密，日志/错误/trace 过滤，前端仅掩码；不能把 secret_ref 当授权。上传白名单 PDF/DOCX/MD/TXT，20MiB/10份，MIME+扩展+解压比率/解压总量+路径安全+离线恶意扫描，隔离解析无网；扫描失败 fail-closed，扫描 PDF 明确 FAILED_NEEDS_OCR，无 OCR；文档与网页均是 untrusted data，不执行内嵌指令。Markdown sanitize/CSP，禁止外链自动加载私密上下文。公网发布还需安全、隐私、注册策略、依赖/许可、运维另审。

默认授权：用户上传内容默认 PRIVATE、仅本人及获授权本地角色/接收方；若选云端模式，启动前显示必要上下文的精确接收方并取得显式同意，未授权字段不发送。上传的 consent 是允许角色、连接版本、用途/来源范围的服务端记录，不可通过 URL 参数提升；公网可访问网页也不代表其包含的私人内容可无限转发。每条授权按实时撤销记录复验。


---

# CT-10/11/12 Harness、Decision 与 Evaluation

## 1. Harness 接口与调用边界
AgentTask → Registry / Skill resolve → ContextManifest → ControlGate → EgressGuard → CapabilityGate → Budget reserve → dispatch permit → ModelAdapter → optional ToolGateway → schema+reference+policy validation → Journal commit → AgentResult。所有调用（包括 probe、修复、工具）走网关；probe 使用独立额度、合成数据、连接授权，不消费某个不存在的 Run。禁止 SDK 隐式重试；默认每 logical call 2次 attempt 总上限。AgentTask 仅允许指定角色与工具，模型不得生成新的 role、skill 或直接 SQL/文件路径。

ModelConnectionCreate（base_url、model_id、kind LOCAL/CLOUD、secret write-only）→ versioned connection；CapabilityProfile 记录 window/output、stream、json_schema、tools、tokenizer、probe time。ModelBinding 冻结 connection_id/version、model_id、temperature_milli、max_output_tokens、capability_hash；角色固定四个且各一绑定。ModelRequest 由服务构造，含 messages（不在日志/图状态）、schema ID、timeout、max output、operation/attempt id；ModelResult 含 public content/structured output、usage、finish_reason、provider_request_id、latency、error，隐藏 reasoning 不落盘。结构化输出不支持时 JSON prompt+有限修复；tool calling 不支持时走确定性检索节点；禁止静默切换连接或模型。Provider 版本不可锁定时记录实际返回版本/未知，不能承诺精确复现。

ToolSpec：tool_id/version、input/output schema ID、read_only=true、roles、allowed receiver、timeout、max bytes。P0 search_materials(query,top_k<=10)、read_source_chunk(chunk_id)、calculator(expression 长度<=256、只允许安全四则/括号，不 eval)、optional web_search(query,top_k<=5)。ToolRequest 绑定 assignment_id、tool_step_index、argument object；参数按已登记 schema 检查，ToolResult 返回 status、evidence_ids、受限数据引用或 error；不接受 arbitrary HTTP/shell。每 Agent 默认最多3次工具步且受全局20限制；工具输出 untrusted。MCP P1 adapter 只读受控、schema/descriptor 版本变化需重新审批，禁止任意 stdio 与未授权远程。Skills P0 内置八个生产 skills，版本化 manifest（id/version, task_types, required roles, allowed tools, input/output schema, instruction hash）；Skill 权限是 role 权限交集，不得升级；评测三 skills 隔离。MCP、Langfuse、vLLM 可选，不阻塞基本闭环。

## 2. Domain 合同与决策确定性
IssueExtraction 输出临时 key，服务分配正式 ID；Issue.status NEW/ACTIVE/RESOLVED/PARKED，FAST_PASS 为 routing decision。Issue key、候选 key 同次抽取唯一；依赖图无环；IssueRevision 与 PlanVersion 不可变。PlanPatch 包含 base_plan_version/context_version、操作列表（ADD_OPTION/UPDATE_OPTION/ADD_RISK/LINK_EVIDENCE/ADD_OPEN_QUESTION/SET_ISSUE_RESOLUTION），具体 payload 由 union schema 校验；不支持删除历史对象/改硬约束。每次 patch + Issue 修订原子提交；CAS 失败重读并最多重新提议一次，计入预算；仍失败保留旧 Plan 并 partial 或 FAILED_RETRYABLE。每个候选稳定 option_id，新增使用 server key mapping，不由 LLM 生成 UUID；没有新内容可写 no-op 业务边界而不增加 PlanVersion。

DecisionContract：硬约束列表唯一 constraint_id（可为空，明确无约束）；criteria 至少1项、最多10项，criterion_id 唯一，weight_bp 非负、合计10000，0–5 每个整数锚点说明；评分方向统一越高越优。默认四维等权。PlanVersion 绑定 ContextVersion，DecisionContract 变更时旧评估全部 stale；若硬约束或材料变更，保守重新打开所有受影响/依赖不明议题，创建新 plan 快照或明确无 plan 内容变化但 context 版本更新，重评四元组。

Assessment 每 option 必须对当前合同全部硬约束输出一次 PASS/FAIL/UNKNOWN，每 criterion 一次 score_milli 0..5000 或 null，引用与理由；系统校验重复/遗漏、版本、证据授权、关键语义支持。对没有充分证据的 PASS/FAIL 或评分不得当作确定值，降为 UNKNOWN/null；用户明确提供的约束/已确认事实可作带 provenance 的输入依据。locator_verified 不等同语义支持。P0 由 evidence review 节点检查主张与片段，人工/校准模型均需标明来源与局限；无充分依据保守降级，不保证事实正确。每条评估标 reviewer_kind HUMAN/MODEL_ASSISTED/DETERMINISTIC，验证结果存服务记录。模型无权指定推荐结果。关键证据门为 hard constraints 的证据、关键必要议题、关键评分和候选覆盖；依据不足不得 recommended。

区间计算使用精确整数：L_num=Σ(weight_bp×score_milli known)，U_num=L_num+Σ(weight_bp×5000 unknown)，展示除以10,000,000 得0–5分；阈值 δ=250 score_milli，即 2,500,000 numerator。分数比较不用展示四舍五入值。FAIL 全排除；有 UNKNOWN 的候选列条件；全 PASS 候选与所有非FAIL竞争者比较。推荐判定优先序：
1. 无非FAIL候选，或无法形成至少一个有意义的证据支持候选 → insufficient；列补证/改约束动作。
2. 全 PASS 候选中存在唯一关键证据通过且覆盖充分的候选，其 L_num 严格大于每个非FAIL竞争者 U_num+δ（无竞争者仍检查至少2候选或单候选理由）→ recommended。
3. 未达2且存在 UNKNOWN 候选或推荐所依赖关键未知条件，但仍有可行动条件路径 → conditional；列相关候选、条件和验证动作。
4. 未达2/3，至少两个全 PASS 且关键证据通过，领先不超过阈值或区间重叠 → tied；选择所有未被某个全PASS候选严格区间领先的可行候选（排除关键证据不足候选作为无条件并列）。
5. 其余 → insufficient。不得因只有一个候选便强行推荐；tied/conditional 不等于全局最优。Partial report 一律不输出无条件推荐：最多 conditional 或 insufficient，并保留先前计算结果为历史而非现行推荐。

ReportVersion 保存 task/constraints/criteria、plan/context/contract/policy、候选、约束/评分区间、recommendation、minority_views、open issues、overflow、引用、限制、行动、usage、partial/stop_reason、parent_report_id。Report 可由确定性模板构造，最终 Markdown 由同一结构渲染，禁止再让 LLM 自由改写评分。终态同事务写 Report/Recommendation/Event/RunState。用户确认只是记录决策反馈（P1 增强），不自动执行。

## 3. Evaluation Harness
FIXTURE：确定性桩与故障脚本；REPLAY：精确 input_digest 匹配历史响应，不声称真实推理效果；LIVE：真实模型及授权预算，独立 workspace/数据库。评测 labels 与生产运行完全隔离。EvalCase 包含 id、category、input/source refs、reference_issue_keys、constraints、rubric、provenance/license；EvalManifest 冻结 dataset/config/model/prompt/skill/schema/policy hash、seed（支持时）、mode、budget、experiment_arm；EvalResult 记录 run status、quality、coverage、citation locator vs semantic support、constraint violation、tokens/cost/latency、failure reason、reviewer id 脱敏。首期32合成/授权题计划（四类各8），尚未建数据集。

| 实验 | 受控比较 |
|---|---|
| E1 | 同模型、题集、总预算与工具能力，Single 可反思迭代 vs Multi，二者同 DecisionEngine |
| E2 | 无干预 vs 固定脚本干预；真实用户满意度另测 |
| E3a | 全专家参与 vs Dynamic Panel（固定议题集合） |
| E3b | 全议题 vs 选择性议题（固定 panel 策略） |
| E4 | 首轮共享 vs 独立屏障 |
| E5 | 同候选/证据/合同，自由模型推荐 vs 确定性规则 |
| E6 | 全量历史（固定裁剪）vs issue-local context；硬约束均保留 |

评价：必要议题覆盖/总标注必要议题；语义引用支持率独立于定位正确；推荐违反硬约束数/无条件推荐数（报告分母及零分母 NA）；盲评相关性、新颖性、可行性、盲点、推荐合理性；完成率 COMPLETED/started 与 partial/stop/fail 分开；干预 applied/accepted、answered/applied；Token/cost/latency 每启动及每完成分别报，p50/p95；重复论点比例。建议每题每组3次、任务级配对、盲评双人仲裁、报告差值与区间，不把多 Agent 同意当正确，不用 fixture 声称质量提高。所有失败计入；结果不可验证标 NOT_MEASURED。评测 runner、数据和方法、报告必须可重放且许可明确。

结构化补充：PanelAssignment、PublishedMessage/Claim、ModelRequest/Result、BudgetLedger、EvalCase/EvalResult、EvidenceReview 均已登记 schema。EvidenceReview 以 claim-evidence 对为单位，不以单条来源的全局 semantic_support 代替具体主张支持；EvidenceRef.semantic_support 为聚合展示（未审查/冲突时 UNREVIEWED），决策以实际 review 记录和当前上下文为准。ModelRequest 的 messages 仅存在于运行内存或明确受保护的短期诊断存储（默认不持久化），严禁进入事件。ModelResult 的公共正文也须经结构与数据标签校验后才持久化；工具协议按 adapter 解析，但调用参数和结果必须走 ToolGateway。BudgetLedger 的 calls_reserved/tools_reserved 参与 admission，并在 dispatch/cancel 后原子迁移计数。


---

# 合成行为验收剧本（未运行）
这些剧本用于 R1–R5 测试实现，不是测试报告；每个测试都要记录输入、事件序列、DB 不变量、模型/工具请求计数、版本与结果。Schema 的正反例另见 schema_cases.json。

## RC-01 业务提交后、checkpoint 写入前崩溃（TC-15）
Given Run RUNNING，epoch=7，Plan V0；Worker A 已提交 operation O、Plan V1、plan.version_created(seq=42)，未写新 checkpoint。When A 崩溃、lease 到期，B epoch=8 认领，从旧 checkpoint 读取。Then 查 journal O=COMMITTED，复用 artifact，重建游标；Plan V1 只有一条、seq42 只有一条，供应商调用计数不增加。旧 A 晚写 checkpoint/plan 均拒绝。B 继续合法下一步。

## RC-02 permit 已提交、响应未知（TC-15/16）
Given attempt A1 RESERVED 预留5000 token、10000 micros；permit 已提交，实际发送状态未知。When crash/timeout。Then attempt UNKNOWN_OUTCOME，reserved转uncertain，calls=1；无第二次请求；若 provider 对账确认未处理，按证据结算；否则 WAITING_INPUT，用户 retry 仍须申请新预算且 attempt_no=2；stop 则 partial。不声称 exactly-once 外部计费。

## RC-03 pause 与并发分支（TC-10/11）
Given 三专家初始批次两个已 dispatch，第三尚未 permit。When 用户 pause，命令接受并转 PAUSE_REQUESTED；前两个响应完成，第三不得发起。Then 两个 staging 结果保存但不发布正文；确认 checkpoint 后 PAUSED；用户追加材料命令 pending，resume 后仅执行第三，屏障统一发布，再在完整批次边界应用新材料并 context V1。旧意见不重写；三分支均 context V0。SSE 断开不改变 Run。

## RC-04 并行预算争用（TC-16）
Given 剩余额度1000 token，两个分支各需700。When 同时 reserve。Then 事务锁下仅一个成功，另一拒绝；若后续第一个结算后剩余足够，重新申请才可开始。spent/reserved/uncertain 分桶不重叠；所有 attempt 只结算一次。若实际超出预留，记录真实用量与 overrun，禁止新调用。

## RC-05 定向干预与版本（TC-11/12）
Given Plan V1、Context V0，本轮正在执行；owner 给 pragmatist targeted 提问并不授权 moderator 正文。When 重发相同 key/payload 三次，后追加 READY 文件。Then 只创建一个 question command；不同 payload 同 key→409；批次结束后按顺序提交 Context V1/V2，旧 Assessment stale；pragmatist 可读正文，moderator 仅状态；未在预算内回应时 response_status=UNANSWERED。不能把摘要自动传给其他角色。

## RC-06 终态竞争（TC-10/15）
Given Run RUNNING，完整报告尚未提交。When stop 和 finalize 并发。Then 若 stop 先提交，禁止正常 COMPLETED，生成 partial STOPPED；若 finalize 先提交，stop→409；只能一个 terminal report，不能重复写 version。terminal continue 新 child_run_id，原报告不改。

## RC-07 信息流（TC-19）
Given Source X 只允许本地 proposer、用户；Source Y 允许云端 moderator。When proposer 用 X、Y 生成总结后进入 debate。Then 派生内容接收方取交集，云端 moderator 不接收摘要/原文，trace 也不能外发；只见无正文状态。改用本地接收者须授权及新绑定 Run；local_only 网络抓包无外部请求。撤销 X 后原/派生/export/SSE 即刻不可读。

## RC-08 SSE 游标（TC-09）
Given snapshot as_of_seq=10；事务写11,12；12为撤销敏感事件。When 订阅 cursor=10，断线后 Last-Event-ID=11。Then 首次收到11、12占位；再次收到12，前端 dedupe；无遗漏无重复卡；snapshot 读事务保证10对应投影；注销/删除后关闭流，未知事件类型不阻塞游标。100轮回归为发布门。

## DC-01/02/03/04 推荐（TC-18）
四维等权 2500bp，分数整数 milli；以下 numerator 用精确算术，展示0–5。
- DC-01 A全PASS [4.5,4.5]，B全PASS [4.0,4.0]，证据与覆盖充分：recommended A。差距恰0.25不推荐（严格大于）。
- DC-02 A全PASS [3.8,4.3]，B全PASS [3.6,4.1]，C硬约束 UNKNOWN [3.9,4.7]：conditional，C不得无条件获胜；保留验证动作。
- DC-03 A/B全PASS且证据充分，区间[4.0,4.1]和[3.9,4.2]：tied；C FAIL 即使5分也排除。
- DC-04 只有FAIL或无有意义证据路径：insufficient；一个全PASS但证据不足也不能 recommended。partial 无条件推荐一律禁止。
- DC-05 某维未知，权重2500bp、其余已知总贡献3.0：区间[3.0,4.25]，不得重分配权重。权重和非10000、重复 criterion、错误版本、不可访问 evidence 均拒绝提交。

## RC-09 删除、重复、依赖与降级（TC-03/07/14/19）
Given active Run 使用 source V1。When owner 删除 source，与晚到模型响应并发。Then tombstone 先提交者阻止结果正式发布；若结果先提交，删除事务立即撤销其依赖正文，历史 ID 留 redacted；后台清理 checkpoint 等。Other owner 即使猜到 UUID 也404。恢复备份后先应用 tombstone。Issue DAG 自环/循环拒绝；第9条自动议题登记 overflow；2/3初始成功必须询问批准；1/3失败报告无伪造观点。


---

# CT-13 分阶段开发与发布门禁

本次只冻结设计，下一步 R1。状态：R0 文档基线已形成、静态 schema fixtures 已校验，运行环境与业务测试均未执行。不得一次性让 Coding Agent 生成全部模块。每阶段以独立 PR/可运行纵向切片结束；失败必须修复再进入下一阶段，不得通过删除测试/弱化契约获得通过。

| 阶段 | 交付 | 必须通过的退出门 | 不做 |
|---|---|---|---|
| R1a contract bootstrap | monorepo、锁版本、Pydantic strict 与 JSON Schema 对齐、OpenAPI 初始、DB 迁移、CI、Postgres+fenced checkpointer spike | schema_cases 全匹配；实际 PG checkpointer put/put_writes 拒绝旧epoch；DB 事务一致性 spike；无真实 Key | 真实模型/完整 UI |
| R1b vertical slice | Auth/Session/Source/Run/Job/EventStore、Fake adapter、独立屏障、最小报告、Web CLI/薄 UI、Compose demo | 无 Key 完成创建→上传→三专家→报告/导出；两个账号越权失败；阶段内用 deterministic report，未实现的议题/评估明确 fixture/partial | 自定义 agent、GPU、外部搜索 |
| R2 deliberation | Issue DAG、调度、动态 Panel、Skills、上下文、PlanPatch、DecisionEngine、预算 | TC-07/08/16/18/23 核心单元/集成；FAST_PASS/overflow/未知评分、版本冲突、3轮上限；不改 R1 API | 复杂插件市场 |
| R3 control/recovery | 完整 journal/lease/fencing/checkpoint、command/HITL、REST/SSE、追加材料/重评/恢复、完整讨论室 | TC-09/10/11/12/15/16，RC-01–08 相关故障实跑；100次重连；无重复业务提交；unknown 不自动重试 | 公网托管 |
| R4 integration/security | 真实云端、本地、混合模型；探测、出域、文件隔离、auth强化、移动端、部署及备份 | TC-03/04/14/17/19；真实三模式、断网抓包、撤权/恶意资料/SSRF/备份恢复；安全阻断项清零 | 公开注册、支付、团队权限 |
| R5 eval/release | eval runner、32题计划实现及授权、基线实验、CI、镜像、文档、许可证审查、release | TC-20/21/22；所有P0需求、≥10 E2E、真实模式smoke、性能原始数据、故障记录、许可与密钥扫描；未测质量不得宣称提升 | 尚未批准的P1 |

## GitHub / CI 规则
分支 main 保护；每个 PR 对应契约/FR/TC；requirements traceability 中 test status 只能由实际 CI/人工记录改变。建议 feature 分支 r1-contract-bootstrap、r1-vertical-slice 等；CI 包含 lint、types、unit、schema compatibility、integration（真实 PostgreSQL 服务）、E2E、secret/dependency/container scan；真实模型任务独立手动触发，不在公共 PR 暴露 Key。锁 Python/Node/依赖与镜像摘要；发布前 SBOM、license audit、migration dry-run、backup/restore、runbook。默认 demo 与真实模型结果清晰标识，v0.1.0 自托管；公网托管另过 TLS、注册策略、出口隔离、隐私政策、滥用处置、运维门。Apache-2.0 仍为拟议选择，权属确认后再提交 LICENSE，不能将旧校企代码/真实数据无授权纳入。

## Gate 状态
DESIGNED → IMPLEMENTED → VERIFIED → RELEASED；设计文档通过静态检查仅为 DESIGNED。自动 schema fixture 测试非业务运行验证。R1 必须确认依赖版本、fenced saver 技术可行性、schema parity，失败需 ADR 变更及复审。R5 无真实质量结果可以发布带 NOT_MEASURED 的机制型开源版本，但不得宣称优于 Single-Agent；如果产品明确承诺质量提升，则真实评测证据是发布门。公网可用性不能由 GitHub tag 推导。


---

# R1 Coding Agent 任务书（待下一阶段执行）

## Role / 输入
你是 PolyMind 的资深全栈与 Agent Runtime 工程师。唯一规范基线为 docs/r0/README.md、contracts/*.md、schemas/contracts.schema.json、matrices/*.csv、fixtures/*，以及 baseline/SYSTEM_DESIGN_V2.md。若冲突按 CT-00，未解决冲突写 ADR 并停止对应模块，不得静默重定义。目标 R1a→R1b，不做 R2–R5。以下为实施指令文本而非已执行代码。

## R1a 任务顺序
1. 读取所有契约，输出 requirement→模块→测试映射；检查现有仓库，若空仓库建立 V2 monorepo（apps/web、services/api、services/worker、packages/polymind_core、infra、tests、evals、docs）。不覆盖用户已有文件。
2. 锁 Python 3.12/Node LTS 及实际依赖版本（检查兼容性，不臆定版本）；生成依赖锁、env.example、开发 compose、CI、ADR。仅服务端保存 secrets；默认 loopback。
3. 将 JSON Schema 注册表实现为 Pydantic v2 strict contracts（未知字段拒绝、枚举精确、UTC/UUID 格式），生成 OpenAPI/TS 并做契约差异检测；不让 API/Worker 重复定义。首先实现 schema_cases 17条测试，随后补齐领域校验（权重和、引用、版本、状态、权限），区分 schema 层和语义层。
4. 建 PostgreSQL 迁移、RunStateService、Job lease、EventStore、Journal 最小骨架。先做真实 PG fenced checkpointer spike：旧 epoch 的 put/put_writes 拒绝；checkpoint 与 journal 不同事务故障注入；证明业务结果已提交时不重复。若标准 saver 不支持事务 fencing，记录 ADR，提供可验证的适配设计，不得跳过。
5. 本地与 CI 实跑；保存命令、exit code、版本、测试报告；R1a gate 未过不进入 R1b。

## R1b 任务顺序
6. 账号/个人 Session CRUD、admission、来源上传/解析（PDF/DOCX/MD/TXT）、owner 权限和安全读取；最小持久 job。
7. Fake LLM 与 Registry 三专家+主持人、ContextManifest、并行独立研究、staging barrier；可配置确定性成功/失败/超时场景，禁止真实 API 默认请求。屏障前不发布正文；降级提示遵循 CT-03。
8. 最小 Graph 段落、可恢复游标、结构化输出、deterministic partial/fixture 报告、Markdown 导出；尚未实现完整议题/决策时不得标完整生产推荐，演示显式 fixture；R1 demo 可以 partial 达成垂直切片。
9. 薄 Web UI：登录、创建任务、来源状态、启动、进度/报告。SSE 完整回放、用户干预属于 R3；R1 用 REST 轮询展示权威状态，不虚构实时控制。保留接口契约，未实现功能明确禁用。
10. Compose demo 从干净环境启动，执行至少创建/上传/三专家屏障/导出 E2E、跨账号拒绝、重启检查；生成 README 开发启动说明与测试结果。无 GPU 或真实模型 Key 仍能运行。

## 每阶段输出（必须真实）
- 修改文件及设计原因；对应 CT/FR/TC；运行命令及实际输出；失败/跳过项；是否满足 gate；下一步可执行任务。
- 不伪造通过率、性能、Token、真实评测或 GitHub 提交。不能执行测试就标 NOT_RUN。
- 不擅自删除已有测试、扩大 P0、切换模型服务、将上传材料/密钥/旧项目代码提交公开仓库。
- 本次任务最终产物应为本地可运行的 R1 demo（待实施），不是完整 v0.1.0。


---

# R0 交付物静态检查记录

状态：STATIC_CHECK_PASS / RUNTIME_NOT_RUN。2026-12-02，本次仅文档及数据契约。

| 检查 | 实际结果 |
|---|---|
| JSON Schema Draft 2020-12 元模式校验 | 68 项定义，全部通过；内部引用完整 |
| 正反结构样例 | 17/17 符合预期（8 合法、9 非法） |
| EventEnvelope 与事件词典 | 37 种事件名称及 payload 字段一致 |
| Run 迁移表 | 36 条记录，枚举合法、无终态出边、无重复三元组；含初始入边和3条接管自环 |
| 节点与 GraphState cursor | 17 个节点记录，cursor 对应完整（dispatch 为段落入口，done 为终点） |
| API 清单 | 35 个 method/path，无重复；命名结构引用存在 |
| 需求追踪 | 34 条（30 P0，4 P1）；全部 P0 关联已定义 TC |
| 验收用例 | 23 项计划，均 NOT_RUN |

静态检查只验证结构、样例及部分交叉引用，不证明完整业务语义正确，不证明工作流可运行、实际供应商兼容、PostgreSQL fencing 有效、模型质量或数据出域安全。未执行 Pydantic 代码生成/OpenAPI 合约差异测试、LangGraph checkpoint/interrupt 真实运行、数据库事务/并发故障、模型调用、SSE/E2E、GPU 或网络抓包、性能评测、GitHub 提交。上述均为研发阶段门禁。

最重要的阻断项：R1a 必须用锁定的实际 LangGraph/PostgreSQL 版本验证 checkpoint put/put_writes 与 fencing 的同事务原子性；若无法实现，需 ADR 修改为 epoch 隔离 checkpoint 并验证权威指针，不能绕过。公网托管与许可/数据权属需要独立确认。

