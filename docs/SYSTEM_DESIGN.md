# PolyMind 百策 — 系统设计规范 V2.0

> 汇百家之智，寻更优之策。  
> Multi-Agent Deliberation & Decision Workspace

- 日期：2026-12-02；状态：Review / Proposed（待评审，未实现、未验证）。
- 目标版本：v0.1.0 自托管可用版；兼顾受控的小规模多账号部署。
- 需求基线：《PolyMind 百策 产品需求文档 PRD V1.2》（17页）及《研发技术方案 V1.2》（27页）；用户补充的法律多智能体原型仅作为架构参考。
- 本文为系统设计，不包含可运行代码，不代表已完成部署或实验。若与 V1.2 冲突，以本文明确列出的拟议 ADR 为变更申请；未列出的 P0 要求继续有效。所有数值均是建议配置或验收目标。

## 1. 需求冻结与设计原则

产品处理研究选题、方案评审、架构选型、产品策略和一般个人选择。首版三种模板 ideation / decision / review 共享引擎；固定三专家与一主持人，先独立后交叉审议；最多三轮；人类设置目标、约束、评价标准并最终确认。输出可比较方案、证据、风险、分歧、下一步验证行动。没有足够证据可拒绝推荐。仅讨论高风险专业话题的一般信息，不自动替代专业决策，不执行购买、发信、发布、任意命令等外部操作。

### 1.1 关键架构决策（ADR，均待确认）

| ADR | 设计决定 | 取舍与验证 |
|---|---|---|
| 001 | 模块化单体代码库 + API/Worker 独立进程，PostgreSQL 单数据库 | 避免 Redis、消息中间件、K8s 首发成本；用独立任务与事务保障恢复 |
| 002 | 固定三个专家池，动态选择每个议题的 Panel；Moderator 固定 | 保留 FR-05，用户自定义角色仍 P1；实验可比较全员固定与动态 |
| 003 | LangGraph 控制流，领域服务拥有业务状态写权 | 模型只输出提议，Policy Validator 和事务提交负责执行；禁止模型生成任意路由 |
| 004 | 业务 DB 为产品权威，checkpoint 为执行游标，Execution Journal 对账 | 不假设 LangGraph 与 SQLAlchemy 自动共享事务；节点重放需幂等 |
| 005 | 原始初始快照冻结，动态上下文版本与计划版本分别管理 | 不静默修改历史；终态继续讨论创建 child Run，沿用父报告版本链 |
| 006 | 本地审计必选，Langfuse 可插拔；MCP 仅受控只读扩展 | 本地运行不依赖第三方遥测或插件服务器 |
| 007 | OpenAI-compatible adapter 首发，外部模型需能力探测；GPU profile 可选 | BYOK、Ollama/LM Studio、vLLM 同一接口；不承诺兼容所有服务 |
| 008 | 首发自托管，默认只绑定 loopback；受控托管另设发布门 | 公网需要 HTTPS、账号治理、出口控制、隐私与运维验收；不等同 GitHub 发布 |
| 009 | 每轮是全局审议 sweep，单轮至多 3 个议题批次，默认 2 轮，上限 3 | 修正 V1.2 的轮数歧义；每议题每轮最多一次，8 个自动议题上限，未覆盖明确 PARKED；用户新增问题也纳入上限或请求新 Run |
| 010 | PostgreSQL 关键词检索先行，不强制向量服务 | 中文采用应用层分词或字符 n-gram + BM25，英文全文检索；混合检索 P1，先验证中英文召回 |
| 011 | 证据/干预标签保守传播，跨角色出域显式授权 | 派生摘要继承最严格标签；不能判断依赖则视作包含全部输入；定向不是永久私密承诺，是否允许主持人看到需显式显示 |
| 012 | Apache-2.0 拟议许可 | 需作者权利及依赖/素材/模型许可审查；不自动把原校企代码和资料开源 |

## 2. 高层架构与依赖边界

```mermaid
flowchart TD
 U[Browser / User] --> W[Web UI]
 W -->|REST + SSE| A[FastAPI / Auth / Commands]
 A --> D[(PostgreSQL: domain, events, jobs)]
 A --> F[(Private file volume)]
 J[Worker / lease & recovery] --> D
 J --> G[LangGraph / Stage & Issue scheduling]
 G --> H[Agent Harness]
 G --> P[Policy / Decision / Plan services]
 H --> C[Context & Evidence]
 C --> D
 C --> F
 H --> M[Model Router / Capability / Egress / Budget]
 M --> L[Approved local or cloud models]
 H --> T[Tool Gateway / Skill Registry]
 T --> C
 T --> S[Approved search / MCP optional]
 G --> K[(Postgres checkpointer)]
 H --> O[Local tracing / usage]
 O -. opt-in .-> X[Langfuse]
 E[Evaluation Harness: isolated offline runner] --> H
```

Web 不拥有状态机，不访问模型或数据库。API 只接收短请求、入队、权限校验与事件查询；Worker 负责长任务和解析。领域层（无 LangGraph/HTTP 依赖）定义实体、状态、策略、决策计算；应用层定义 use case 和事务；基础设施层实现 Repository、模型、工具、存储和 tracing；LangGraph 节点通过应用服务执行。禁止 API 与 Worker 各自复制一套 schema。评测 Runner 使用同一 runtime 和隔离 workspace/database，不得让业务 Agent 访问参考标签。

| 层 | 建议技术 | 备注 |
|---|---|---|
| Web | React / TypeScript / Vite / Tailwind / TanStack Query | UI 状态 reducer + REST/SSE；移动端 Tab；i18n 中文/英文 |
| API/Worker | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic | uv 锁依赖；Node 版本与 pnpm 锁文件在 R0 实测后确定 |
| Orchestration | LangGraph StateGraph, Send, conditional edges, Postgres checkpointer | 同 run_id 的 thread；并发分支 reducer 用 ID 去重 |
| Storage | PostgreSQL 16+；私有文件 volume | 对象存储 adapter P1；备份同时包括 DB、文件和加密密钥 |
| Models | OpenAI-compatible HTTP, 本地/云端/混合；Fake provider | 不要求模型支持 tool calling 或 streaming 才能运行基础流程 |
| Observability | 结构化日志、事件、Usage、Trace；可选 Langfuse/OTel | trace 默认无原文；不展示模型隐藏推理 |
| Delivery | Docker Compose, GitHub Actions, OCI images (GHCR 拟议) | CPU app 与模型分离；不打包模型权重 |

## 3. 主流程、双层循环与 LangGraph

### 3.1 Stage Graph

```mermaid
flowchart TD
 A[Initialize: snapshot & admission] --> B[Ingest ready sources]
 B --> C[Independent research & opinions: 3 branches]
 C --> D[Barrier: publish accepted opinions together]
 D --> E[Normalize options & extract issues / Plan V0]
 E --> F[Control gate + select next batch]
 F -->|eligible| G[Dynamic panel: stable plan/context snapshot]
 G --> H[Independent responses / gather]
 H --> I[Moderator proposes issue and plan patch]
 I --> J[Validate + atomic commit]
 J --> F
 F -->|limits or settled| K[Evaluate options / validate]
 K --> L[Deterministic ranking]
 L --> M[Report commit & terminal state]
 F -->|needs input| N[Persist and wait]
 N -->|resume| F
 F -->|stop or budget exhaustion| P[Deterministic partial report]
```

外层是固定阶段及全局 sweep 调度；内层按 Issue 选择 panel、并行发言、验证、更新。每个 sweep 由调度器从 ACTIVE 且依赖已满足的议题选择最多 3 个批次；批次之间串行提交 Plan，批次内专家并行。每次批次使用稳定的 plan_version/context_version；模型不能读同一批次其他未提交输出。后续批次读取新的正式版本。第一轮指初始屏障之后的第一轮辩论，初始意见不计入轮次。运行上限还有工具调用数、模型调用数和墙钟时间；LangGraph recursion limit 只是最后一道保护，不是业务轮数。

### 3.2 节点合同（命名为设计建议）

| 节点 | 输入 | 输出/提交 | 失败规则 |
|---|---|---|---|
| admission | Session, SourceSet, ModelBinding, DecisionContract | immutable InputSnapshot, Context V0 | 未就绪不创建执行任务；失败资料显式排除需用户确认 |
| research/opine | AgentLocalContext、工具权限 | 研究证据、InitialOpinion，暂存私有 | 每专家独立；超时/格式失败独立标记 |
| release_barrier | 三个专家成功/失败结果 | 原子发布意见及屏障事件 | 3/3正常；2/3 等待用户确认降级；少于2生成 partial，不能冒充多专家 |
| extract_issues | 公开意见与任务约束 | OptionSet V0、IssueGraph、coverage manifest | 超8议题保留未纳入登记；关键用户议题不得静默消失 |
| schedule | IssueGraph、用户干预、预算、轮次 | RoutingDecision | 无 eligible issue 则显式 PARKED 或退出 |
| debate | PanelAssignment, snapshot | 每位专家 DebateResponse | 可重试一次；关键角色缺席需降级确认，不伪造发言 |
| adjudicate | 结构化意见、证据、现行 Draft | IssueResolutionProposal、PatchInstruction | 不以多数票判真；失败时保留旧版本 |
| commit | Patch、版本、fencing token | Plan Vn+1、Issue 更新、Event | 验证失败不写；版本冲突重新计算且有上限 |
| evaluate | 最新 Plan/Contract/Context | Assessment | 证据缺失填 UNKNOWN/null，不造数 |
| rank | validated Assessments | Recommendation | 程序计算分数与区间；禁止模型覆盖 |
| finalize | 已提交记录 | ReportVersion、终态 | 无额外 LLM 也可结构化生成 partial |

全流程在每个可计费调用前和每个业务提交后检查控制命令/租约/预算。等待输入的纯节点才使用 LangGraph interrupt；普通软暂停在安全点结束当前执行周期，恢复同 thread，并对账。并发 Send 分支不直接写共享 Draft；join 合并按 assignment_id 唯一，顺序稳定。

### 3.3 Issue Scheduler / Dynamic Panel

Issue 类型：事实/证据冲突、假设不确定、约束冲突、目标偏好、可行性/成本、风险与反例、备选遗漏。Issue ID 稳定；question 单一可回答；涉及 option_ids、source_opinion_ids、evidence_ids、dependencies、importance、conflict、evidence_gap、user_interest、status、resolution_kind、reason、version。依赖采用 DAG，拒绝自环/循环；不能解决依赖时 PARKED 并说明原因。状态 NEW→ACTIVE/RESOLVED/PARKED；RESOLVED/PARKED→ACTIVE 只允许显式 reopen；FAST_PASS 是路由动作不是状态。关键证据不足、硬约束 UNKNOWN 不得 FAST_PASS 成事实；低风险措辞差异或已有证据充分才通过。用户指定议题先于普通议题，受硬预算限制；不够则登记并提示。优先分数 0.4×impact+0.3×conflict+0.2×evidence_gap+0.1×user_interest，固定 tie-break 为 creation_seq/issue_id；模型评分需带理由、程序验证范围，不作为真实性判断。

| 议题类型 | 默认 Panel |
|---|---|
| 新方案/价值与差异 | Proposer + Skeptic |
| 证据、风险与反例 | Skeptic + 原主张专家 |
| 成本、资源、交付 | Pragmatist + Skeptic |
| 跨维度、关键硬约束、高影响争议 | 三专家全员 |

用户定向追问强制纳入目标专家；如果目标是 Moderator，进入独立澄清/调度处理而不是 Panel；无可用目标标记未答复。每个 Panel 至少两专家，出现缺席按降级规则。Registry 记录角色、capability tags、模型绑定、skills、tool allowlist、最大上下文、版本；禁止模型凭空创建角色。主持人只提出议题、路由建议、综合和 patch；程序拥有最终状态写权。用户命令与系统限制优先于主持建议。

### 3.4 共识与退出

程序检查候选主张、反对理由、证据支持、未决问题和约束状态；Moderator 标记 resolved_with_conditions / unresolved_due_to_evidence / plural_options / deferred_by_budget，保留 minority_view。只有重要异议得到实质回应且依据满足规则才可 resolved；事实证据缺口不可用投票解决。连续两轮无新增实质论点/证据可退出并保留开放问题；新增证据和变化通过 ID + 语义人工/模型辅助去重，不声称自动判真。终止优先序：stop、安全/权限撤销、预算或硬超时、需用户输入、正常完成；预算耗尽时不调用 LLM 生成报告，使用已持久记录构造 partial。正常完成但无可靠赢家可仍为 COMPLETED + insufficient，不等同于系统失败。

## 4. Agent Harness 运行时

Harness 是围绕模型的可控执行环境，不等于某个 Agent 或 SDK。每个 Agent 调用路径统一为：

AgentTask → Role/Skill resolve → ContextBuilder → Control/Egress/Capability Gate → Budget reserve → Model generate → optional Tool Gateway loop → Pydantic schema validation → Evidence/Policy validation → Journal + Trace + artifact persist → return to graph。

| 组件 | 责任与契约 |
|---|---|
| Agent Registry | 配置白名单、角色能力、绑定快照、版本；生产禁止任意 Python 插件导入 |
| Prompt Registry | 系统规则 > role > skill > task > context；版本/hash 固定；将材料作为不可信数据；输出是公开理由摘要 |
| Skill Registry | 受信任仓库中的 SKILL.md/metadata 注册；每个有 id/version、适用场景、输入输出契约、权限、验证规则、fixtures；不能提升工具权限 |
| Context Builder | 按角色/阶段选择上下文，保留硬约束与未决反对意见，tokenize/压缩、追踪引用和派生标签 |
| Model Router | 冻结 binding、能力探测、请求归一化；流式/结构化支持以实测为准 |
| Tool Gateway | allowlist、输入 schema、权限与 egress、预算、超时、结果限长/审计；工具响应一律不可信 |
| Policy Validator | 校验引用归属、结构、权限、计划版本、约束与资源；不通过禁止提交 |
| Budget Gate | 原子 reserve/settle、provider semaphore、deadline、调用次数；所有重试/工具计入 |
| Trace/Journal | logical operation + attempt、artifact、usage、故障与恢复；敏感原文默认禁用导出 |

推荐首发 skills（指导流程，不是脚本，不保存答案）：independent-research（检索与事实分类）、proposal-generation（候选+假设）、critical-review（反证与异议）、feasibility-review（资源/成本/验证）、issue-normalization（问句、去重、依赖）、evidence-verification（核对引用与主张）、decision-assessment（锚点/未知项）、report-synthesis（可核验摘要）。前三个领域模板额外配置 criteria anchors 与角色关注点；不单独分叉 runtime。评测侧 skills: agent-evaluation、badcase-analysis、agent-acceptance，不能访问生产用户资料。P0 允许预注册 skill，由调度器选取；P1 允许受控 load_skill 工具按需加载，经同一 allowlist，不接受用户上传可执行 skill。

## 5. Model/Tool/MCP 接口设计

ModelConnection 版本化：owner_id, connection_id, version, kind, approved base_url, model_id, secret_ref, status, revoked_at；Binding：role、connection_version、model_id、temperature、max_output、capabilities_hash。CapabilityProfile 包含 context_window、输出限制、stream、json_schema、tools、tokenizer来源。Probe 先校验网络地址、鉴权、模型，再做受限文本/结构/工具能力探测；探测只用合成数据，不发送私密资料。兼容性不足用提示词 JSON + 一次修复，不支持工具时由确定性检索节点提供证据；不能假装调用成功。连接撤销时实时拒绝新调用，模型版本变更通过新 Run。模型 reasoning 内容不存储和展示，内部供应商计费 token 仍纳入用量。

ToolSpec: tool_id, version, input/output schema, read_only, allowed_roles, data_scope, egress_target, timeout, max_result_bytes, cost_class；ToolCall/Result 记录 invocation_id、attempt、source_refs、status、error。P0 内置 search_materials、read_source_chunk、optional web_search、calculator（安全算术解析器，无 eval）。本地文件读仅通过授权 Source ID；不开放任意 shell、文件路径、HTTP fetch。MCP 作为 ToolProvider 扩展，可提供只读搜索/资源读取；管理员固定服务器与工具清单/schema/hash，禁止自动信任服务端描述和工具 annotations，服务端变更需重新审批。首版若不启用 MCP 不影响 FR；启用后所有 MCP 调用经过同一 Gateway，禁用动态执行不可信 stdio 程序和未经授权远端调用。联网未配置显式不可用，失败降级时标记证据缺口。

## 6. Context Engineering / Memory / Evidence

| 层 | 内容与生命周期 | 写权限 |
|---|---|---|
| L0 InputSnapshot | 原始任务、来源集、合同、角色/模型/策略 hash，run 终生不可变 | admission |
| L1 ContextVersion | 新材料、有效指令、约束/评分版本，安全点增量 | command service |
| L2 AgentLocal | 各角色私有初始检索和意见，屏障前不可见 | agent artifact writer |
| L3 Public Debate | 发布后的观点、证据、异议、issue window、Plan snapshot | committed event/plan service |
| L4 Execution | checkpoint refs、step cursor、pending assignment，短期恢复 | graph |
| L5 User Memory（P1） | 用户明确保存的偏好/模板；按 owner 独立，可删除 | 用户授权服务 |

L0/L1 为显式约束，不因摘要丢失；ContextBuilder 只读取当前 snapshot 允许的记录。计算 C_available = model context limit − reserved output − safety margin；先放系统策略、任务、当前 issue、硬约束、原始关键证据引用、当前 plan，再放近两轮摘要；超限先压缩/检索历史，仍放不下则拆分或等待输入，不静默截断硬约束。每次记录 context_manifest（源/观点/版本 ID、hash、可见性、token estimate、摘要版本）。默认跨 Session 不自动记忆，不将历史私密数据注入新 Run。

文件处理：异步 MIME+扩展验证、大小 20MB/10文件建议限额、压缩展开限制、恶意文件扫描、隔离解析进程、私有原文件、文本标准化/分块/定位/索引。PDF 物理页码、DOCX 标题+段落、TXT/MD 行号；扫描 PDF 不做 OCR，FAILED_NEEDS_OCR；原文 hash 与版本。中英文检索 fixture 分开验证；引用由 EvidenceRegistry 生成 source_id/chunk_id/source_version/locator/span hash/URL/retrieved_at，不让模型自造 ID。来源定位有效与证据语义支持是两个指标：第一层程序可验证，第二层通过评审或人工标注并标明不确定性。模型知识无证据时标 assumption/opinion/to_verify；web 检索结果标未人工核验；源被删除的历史引用显示不可用，不补造内容。报告与导出受来源删除及隐私规则约束。

信息流：所有 artifact 附 origin IDs、sensitivity、allowed recipients、visibility。派生内容继承所有依赖的最严格标签；拼接/摘要不自动降密。混合模式检查每一次 prompt/tool query/trace/export 的接收方，不只检查原始文档。若云端 Moderator 无权接收某私有意见，则仅收到允许公开的 ID/状态或改用新的本地绑定 Run；用户需明确授权去标识摘要，否则不输出依据不足的无条件推荐。仅本地 profile 禁止外网（含 DNS 出口、web search、遥测、模型下载、CDN 字体/脚本）；部署网络规则兜底。定向干预只传给目标角色；主持人可看命令元数据，正文是否允许主持读取由用户确认，正文不能通过转述绕过权限。

## 7. 领域数据契约与存储设计

以下为字段规格而非代码；统一 UUID、UTC 时间、schema_version、严格枚举、未知字段拒绝；数值拒绝 NaN/Inf，字符串/数组大小有限制，外键需同 owner/session/run。业务对象使用 Pydantic v2 契约，生成 OpenAPI/TS 类型。重要表默认 FK、唯一键和迁移测试。

| 实体 | 关键字段与约束 |
|---|---|
| User / Session | owner_id, session_id, goal, topic, prompt, config_version, deleted_at；私有资源授权 |
| Run | run_id, parent_run_id?, state, state_version, graph_version, snapshot_hash, context_version, plan_version, round_no, stop_reason, lease_epoch | 
| Job | job_id, kind(run/parse/purge), status, due_at, lease_owner, lease_until, fencing_epoch, retry_count；有效 job 唯一 |
| InputSnapshot / ContextVersion | snapshot_hash, run_id, source_set_version, decision_contract_version, binding_versions, policy_version, prior_context_version；不可变 |
| Source / SourceVersion / Chunk | source_id, version, session_id, sha256, storage_key, status, locator, content_hash, parser_version, labels；同会话 hash 去重 |
| AgentProfile / Assignment | role_id, version, permission list, binding, task_id, issue_id, round_no, context_version, base_plan_version；assignment_id 唯一 |
| Opinion / DebateMessage | message_id, role_id, claim_ids, assumptions, objections, cited_evidence_ids, changed_position, public_reasoning_summary, visibility, published_seq；不可变 |
| Issue / IssueRevision | issue_id, version, question, option_ids, dependency_ids, route_reason, status, priority, resolution_kind, reopen_reason；历史可追溯 |
| PlanVersion / PlanPatch | version, parent_version, context_version, option_ids, expected_base_version, op_id, typed operations, rationale；单 run 唯一版本 |
| DecisionContract | version, objective, hard_constraints, criterion ids, weights, anchors 0..5, min_evidence_policy；权重总和=1 |
| Assessment | option_id, plan_version, contract_version, context_version, evidence_policy_version, checks, ratings, reviewer, stale；组合唯一 |
| Recommendation / ReportVersion | recommendation status, selected options, intervals, reasons, missing issues, partial, stop_reason, parent_report_id；提交与终态同事务 |
| Command | command_id, idempotency_key, expected_run_version, target, visibility, status, effective_seq, resulting_context_version, response_refs；重发同结果、异 payload 冲突 |
| Event | run_id, seq, type, schema_version, payload, visibility, trace_id, created_at；unique(run_id,seq) |
| ExecutionJournal / Usage | logical_operation_id, attempt, input_digest, lease_epoch, status, provider_request_id, result_ref, reserve/actual/uncertain usage, timestamps；操作和尝试分离 |
| ModelConnectionVersion / Secret | owner, connection_id, version, secret_ref, capability_hash, status；secret 独立加密，不写 snapshot |
| Trace / DeletionJob | trace_id, span, metadata, error, redaction status；deletion scope, tombstone, completion |

PlanPatch 使用有限类型操作 ADD_OPTION/UPDATE_OPTION/ADD_RISK/LINK_EVIDENCE/SET_ISSUE_RESOLUTION/ADD_OPEN_QUESTION，明确对象 ID、base_version、引用及 reason；不能删除历史证据、硬约束或异议。旧计划不可修改；程序校验、CAS 后原子写 Vn+1 和事件。GraphState 仅持 run_id、graph_version、step、round、assignment refs、context/plan版本、pending interrupt、last committed op ID；不持有 API key、整份 PDF、全量聊天或 socket 对象。评估唯一性必须含 context_version，避免材料新增但 plan 未变时错误复用。

## 8. 持久化、状态机和恢复协议

### 8.1 权威与事务

业务 DB 权威状态；LangGraph checkpoint 为执行进度；EventStore 为产品事件日志，不作为另一个可写状态机。逻辑操作 ID 由 run/graph_version/node/assignment/round/issue/context/plan 的稳定组合派生，不含 attempt；独立记录重试 attempt。节点先检查 Journal，已提交则读取 artifact 返回；未提交才预留预算并调用。业务事务同时校验 lease fencing 与 CAS，写 artifact、计划/状态、用量结算、journal committed、event seq。LangGraph checkpoint 可能在事务之后写入：若崩溃，重放节点复用 committed artifact；若 checkpoint 指向业务未提交/版本不一致，停止推进、恢复到最近匹配边界或重建图执行游标，无法安全判断则 FAILED_RETRYABLE/人工恢复，不盲目覆盖正式记录。发布前需注入两种顺序的故障验证。禁止假设跨连接事务原子。

Worker 认领 job 使用 SKIP LOCKED、租约续期、单调 fencing epoch；回收任务包括 expired RUNNING/PAUSE_REQUESTED/STOP_REQUESTED，不仅 QUEUED。旧 Worker 即使请求晚返回也不能提交业务结果；结算审计通过独立 attempt 记录。模型供应商不支持幂等时，超时/调用后未持久化属于 UNKNOWN_OUTCOME，保守保留最大估计费用、先查询供应商记录，无法确认则由配置允许有限重试或暂停确认；不承诺 exactly-once 计费。内部业务提交依靠唯一键保证 effect-once。持久化 partial report 不能依赖可用 LLM。恢复锁定 graph/schema 版本；升级前清空旧运行或保留旧 runtime，迁移不可逆时先备份验证。

### 8.2 Run 状态转移（补足原表）

| 原状态 | 指令/条件 | 新状态 |
|---|---|---|
| DRAFT | 校验通过 | READY |
| READY | start | QUEUED |
| READY/QUEUED(未执行) | cancel | CANCELLED |
| QUEUED | claim | RUNNING |
| RUNNING | pause | PAUSE_REQUESTED |
| PAUSE_REQUESTED | 安全点、已持久化 | PAUSED |
| PAUSED | resume | QUEUED |
| RUNNING | clarify / degraded confirmation | WAITING_INPUT |
| WAITING_INPUT | answer + resume | QUEUED |
| RUNNING/PAUSE_REQUESTED/PAUSED/WAITING_INPUT/QUEUED(已执行) | stop | STOP_REQUESTED |
| STOP_REQUESTED | 安全点/回收后结算 | STOPPED |
| RUNNING | 正常 report commit | COMPLETED |
| RUNNING/PAUSE_REQUESTED | 可恢复故障 | FAILED_RETRYABLE |
| FAILED_RETRYABLE | retry，保留同 run | QUEUED |
| FAILED_RETRYABLE | stop | STOP_REQUESTED |
| 活跃状态 | 不可恢复错误 + partial | FAILED_FINAL |

所有终态不可原地重启；继续讨论生成新 Run；停止与正常完成竞争由同一事务锁先提交的合法状态决定，收到 STOP_REQUESTED 后不得 COMPLETED。客户端命令 accepted≠applied；幂等检查先于 expected_version 检查，重放原请求返回原结果；版本冲突返回409。暂停等待在途请求超时/取消确认，不启动新调用，UI 显示计费可能发生。PAUSED/WAITING_INPUT 时可接收补充材料和指令，排队在恢复后的控制门应用；禁止在途工作直接读取新上下文。已开始的批次先完成或记录缺席，提交其旧版本结果，再应用命令；更新约束时废止受影响评估、重新打开相关议题、按需重新生成候选，不盲目只重算权重。命令 STOP 高优先，未生效命令终态标 EXPIRED/CANCELLED。墙钟执行预算包含调用和重试，排队/等待用户另设期限；报告单独列出 elapsed 与 active time。

## 9. Decision Engine（不是模型投票）

目标、硬约束、软维度、证据政策与锚点构成 DecisionContract。默认目标满足、可行性、成本效率、低风险四维等权（分数越高越好）；用户配置权重。每候选逐硬约束 PASS/FAIL/UNKNOWN；没有证据不得 PASS。FAIL 排除，UNKNOWN 仅条件候选；每项软评分 0..5 或 null，依据和 evidence refs。给定权重 w_i，已知评分贡献 w_i*s_i，未知贡献区间 [0,5*w_i]；L=sum known，U=L+sum unknown max；禁止将缺失置零或重归一权重。默认领先阈值 δ=0.25（待校准）。只有全 PASS、关键证据满足、候选覆盖合理，且 L_top > max(U_other)+δ 才 recommended；存在条件候选仍比较其上界。无竞争候选时仍检查候选充分性与证据；有条件方案但无确定赢家 conditional，多个全PASS且区间重叠/差距不足 tied，无法形成有意义候选或关键依据不足 insufficient。明确区分系统完成与推荐状态；最终决定用户自行确认，不由模型自动执行。

示例（合成）：A 全 PASS、区间 [3.8,4.3]；B 全 PASS、[3.6,4.1]；C UNKNOWN、[3.9,4.7]。A 不满足领先条件，报告列出并列/条件候选及 C 待核实约束，而非宣称 A 最优。评分及硬约束语义仍需人工核验，不是数学证明现实结果。

## 10. API、SSE、UI 契约

保留 V1.2 `/api/v1` 路由，补齐认证、快照、命令查询、来源管理和继续讨论。身份由安全会话决定，不接受客户端传 owner_id。资源越权统一404（未认证401），敏感详情不泄露。所有改变状态的请求需要 CSRF 保护（Cookie same-site 仍不足）。

| 方法与路径（/api/v1 前缀） | 合同 |
|---|---|
| POST /auth/login, /auth/logout | HttpOnly session；登录限速，管理员首次创建账号，自托管 local-only 不依赖 SMTP |
| GET/POST /sessions | 列表分页/创建；201，配置版本 |
| GET/PATCH/DELETE /sessions/{id} | 查询/草稿修改 CAS/撤销并排队清理；204 表示访问已撤销 |
| GET/POST /sessions/{id}/sources | 列表/上传202 parse job；失败重试、删除、授权内容读取用 source 子资源 |
| POST /sessions/{id}/runs | 幂等启动202；冻结输入，返回 run_id、events_url |
| GET /runs/{id} | 权威状态、版本、最近 seq、预算、当前阶段 |
| GET /runs/{id}/snapshot | 一致性快照及 as_of_seq，包含可见议题、意见、报告引用 |
| GET /runs/{id}/events | SSE；Last-Event-ID/cursor；20秒心跳；断线补齐 |
| POST /runs/{id}/commands | pause/resume/stop/retry/question/instruction/add_source/update_decision_contract/reopen_issue/answer；202 accepted 或409；命令有 idempotency key |
| GET /runs/{id}/commands/{cmd_id} | pending/applied/rejected/expired/cancelled、effective_seq、response refs |
| GET /runs/{id}/issues, /plans, /assessments, /report | 业务投影，版本选择、未生成202 |
| GET /runs/{id}/report.md | Markdown 导出（partial 标记、引用可见性复验） |
| POST /runs/{id}/continue | 基于父 Run 创建子 Run；历史报告只读 |
| GET/POST /model-connections | 连接列表/创建；secret write-only |
| POST /model-connections/{id}/probe | 合成请求测试，能力与错误码 |
| PATCH/DELETE /model-connections/{id} | 新版本/撤销，旧 Run 禁止静默切换 |
| GET /health/live, /health/ready | 不返回敏感配置；迁移、DB、存储就绪检查 |

事件 envelope：event_id, run_id, seq, type, schema_version, timestamp, trace_id, payload；只推已提交的业务事件。词典继承原 V1.2，并补 opinion.barrier_released、issue.routed/reopened、panel.assigned、agent.failed、budget.reserved/settled/exhausted、context.version_created、assessment.stale、recommendation.created、command.rejected、source.ready/failed。SSE 以 run_id+seq 游标排序，前端按事件去重；快照的 as_of_seq 与投影同一读事务，随后订阅更大 seq，避免 fetch/subscribe gap；cursor 过期先 reset 拉快照。不可见事件使用无敏感 payload 的游标推进或按权限视图设计，不能因过滤造成无限重连。SSE 不是模型原始推理流；可选 token 文本预览非权威、验证后由正式消息替换，首发不要求逐 token。代理关闭缓冲并设合理超时；连接断开不取消 run。

页面：历史/新建讨论/讨论室/资料管理/模型设置/报告。讨论室左侧 issue 列表（状态/优先级/路由理由），中央结构化时间线（公开 claim、理由、证据、反对意见、版本变化），右侧角色面板、预算、证据定位、上下文版本，底部定向提问、追加材料、暂停/继续/终止。空状态、网络重连、解析失败、费用不明、模型缺席、证据不足都须有提示。所有操作需键盘可达；角色颜色与文本标签并存；手机用 Tab；来源原文单独授权读取、Markdown 安全渲染。报告包含完整任务/约束、合同/Plan/Context版本、至少两候选或原因、比较矩阵、推荐状态、异议/局限、证据、验证行动、模型/资源摘要；partial 明确列未覆盖议题。用户确认可记录 accepted/rejected/needs_validation 反馈，非业务自动执行。

## 11. Budget、可靠性、安全与隐私

建议初始限制（非实测）：2轮默认/3轮上限、8自动议题、每轮最多3批次、1并行 Run/账号、100k token/run、40模型请求（含格式修复、重试、评估）、20工具调用、900秒 active、云端估计 $2；按角色 model capability 限制单次输出，本地默认1并发。预留最后评估/报告预算，不够则确定性 partial。并发申请在 DB 事务锁下检查 spent + reserved + uncertain + next_max 不超配置；每次 attempt 才发请求；settle 按 provider usage，缺失则保留估计上界并标 estimated；本地费用 null 非零。金额预算不是供应商绝对账单保证，价格/隐藏计费或未知用量可能误差；严格金额模式对无法估算的模型拒绝启动。模型超时重试最多1次、结构修复最多1次，累计尝试与剩余预算共同限制（默认每 logical call 最多2次总尝试）；外部429/5xx有限退避；认证、权限和非法输入不重试。

| 威胁 | 控制与验收 |
|---|---|
| 跨账号/跨会话访问 | 所有 repository 和 SSE/文件/export 验 owner/session/run；随机 ID 不替代权限；负向测试 |
| Prompt injection | 资料/工具结果不可信、schema/allowlist/权限在代码层、无任意执行；恶意 fixture |
| SSRF / DNS rebinding | hosted 禁止内网/loopback/link-local/metadata；校验 DNS 实际连接IP和重定向，egress proxy；自托管仅管理员 allowlist 特定本地模型 |
| Key 泄露 | AEAD 加密、密钥管理、轮换、write-only、日志过滤；不入 graph、prompt、event、report；备份保护 |
| 文件攻击 | MIME+扩展+尺寸/解压限制，恶意扫描（离线可用）、隔离无网解析进程、路径不可控、私有 storage；扫描失败不公开 |
| XSS/CSRF/登录暴力 | Markdown sanitize、CSP、cookie Secure/HttpOnly/SameSite、CSRF token、登录限速、强密码 Argon2id |
| 数据出域 | 标签传播+每次接收方 gate+网络规则；local-only 禁用外部模型/搜索/遥测/资源加载；混合摘要泄露测试 |
| 删除与备份 | tombstone 即刻阻止访问及新调用、终止活跃任务；后台清理文件/chunks/opinions/checkpoints/events/traces及派生物，备份到期清理；恢复备份需应用 tombstone；第三方已接收数据不能承诺撤回 |
| 资源滥用 | 上传/并发/调用/Token/时间/存储限额，连接超时，worker lease，公开部署需注册控制 |

数据保留：首版建议用户主动删除后在线物理清理目标24h、备份30天内到期，需部署方确认并验证；法定/运营要求另行审查。默认无外部遥测；trace prompt payload=false。Langfuse 可选本地或经授权云端，先在应用侧脱敏并执行 egress，不依赖第三方企业级脱敏功能。

## 12. Evaluation Harness 与可观测性

Trace 结构：Run→Stage→Issue→PanelAssignment→Agent invocation→Model/Tool attempt；字段 run_id、trace_id、context_hash、plan_version、role、model/connection_version、prompt/skill/policy/schema version、latency、usage、error、route_reason、selected_roles、命令 requested/effective 时间、引用验证结果。不公开隐藏思维；记录可审查的主张、简明依据、工具事件和状态变化。审计数据与应用指标分开，trace exporter 失败不阻塞正常业务，保留本地错误记录。

三种运行模式：FIXTURE（确定性模型桩，CI验证机制）、REPLAY（记录响应按 input_digest 回放，非真实推理效果）、LIVE（真实模型、明确费用与隐私）。评测数据独立存储，30条以上多类型任务为初始目标，建议4类各8条共32条（研究、产品、工程、一般决策），每题含输入材料、必须覆盖议题、关键约束、证据标注、rubric与人工评判指南。最终公开的数据须为原创合成/可再发布材料，保留 license/provenance。

| 实验 | 对照与控制 |
|---|---|
| E1 Single vs Multi | 同模型、题集、相同总 Token/工具预算，单 Agent 也允许迭代检索、修订和同 Decision Engine；盲评质量/成本/时间 |
| E2 HITL | 无干预 vs 固定脚本干预 vs 后续真实用户实验；相同干预时点，记录生效与回应，不把执行率当满意度 |
| E3 Fixed vs Dynamic | 三专家每个议题 vs 按议题选择 Panel；另做所有议题 vs 选择性议题，避免混淆两个因素 |
| E4 Barrier | 首轮共享 vs 独立屏障；记录多样性、重复率、盲点覆盖 |
| E5 Decision | 约束+区间确定性排名 vs 单 Agent 自由推荐；同证据和合同，评估错误推荐率/人工适当性 |
| E6 Context ablation | 完整历史（预算裁剪规则固定）vs issue-local/window+summary；共享硬约束永不删；比较质量、成本、上下文丢失 |

测量：必要议题覆盖=覆盖数/标注必要议题数；硬约束错误推荐率=违反硬约束的推荐/所有无条件推荐（同时报告分母）；locator validity 与人工语义支持率分开；盲评相关性/新颖性/可行性/盲点/推荐合理性（1..5评分锚点）；完成率按 COMPLETED/started，另报告 partial/stop/fail；intervention applied/accepted 与 answered/applied 分开；token/cost/latency 每启动及每完成 run 分开；p50/p95；重复论点与无增益轮次。固定 prompt、模型 ID/版本、配置、来源快照、随机种子（支持时）、预算与排序策略；至少3次重复为建议，任务级配对比较、报告均值/差异区间与样本数，保留失败，不声称种子保证 LLM 确定性。评审匿名随机顺序，建议双人评审加仲裁，自动模型 judge 仅辅助；先盲评再看成本。公开报告无实测指标前标 Not measured。

## 13. 部署、发布与运行手册

部署 profile：demo（模型桩、演示标记、无 API Key）、core-cloud（web/api/worker/postgres + 用户 BYOK）、core-local（同组件 + 管理员指定本地模型）、hybrid（明确授权）、gpu（可选独立 vLLM service）、observability（可选 Langfuse stack）。模型权重与 GPU runtime 不打入 app 镜像；核心支持 CPU 运行，真实本地推理算力由用户负责。Windows 优先 Docker Desktop/WSL2；RTX4060 8GB 可先测试轻量量化模型、短上下文和串行调用，不承诺具体模型能完整运行；vLLM 在兼容 Linux/WSL2 GPU 环境实测后启用，并比较吞吐、显存、TTFT、端到端延迟。无需 vLLM 即可验证系统。模型设置页面区分容器地址、宿主机网关、局域网 allowlist；托管平台不访问用户电脑 localhost。

Compose 启动顺序：预检配置和 secrets → DB health → 一次迁移 → API/Worker → Web/反向代理 → optional model；默认 loopback，Postgres 不公开端口，非 root 容器、只读 root fs（必要目录 writable）、持久卷、健康检查、graceful shutdown。worker 关闭时停止认领、释放或到期回收，保留 Journal。local-only 初次离线部署需提前准备镜像、依赖和权重，运行期间网络出口阻断；不宣称首次安装无需下载。

环境配置：DATABASE_URL, APP_SECRET_KEY, ENCRYPTION_KEY_REF, DEPLOYMENT_MODE, EGRESS_POLICY, ALLOWED_MODEL_HOSTS, SEARCH_ENABLED, FILE_STORAGE_BACKEND, UPLOAD_MAX_MB, RUN_MAX_ROUNDS, RUN_MAX_TOKENS, RUN_MAX_CALLS, RUN_MAX_WALL_SEC, RUN_MAX_COST_USD, TRACE_PROMPT_PAYLOAD=false。敏感值不放 .env.example；上线前检查所有默认密码、secret、CORS、公开端口。备份 DB+文件+密钥，定期恢复演练，验证事件/版本和 tombstone；初始建议 RPO 24h/RTO 4h（未测）。升级前迁移 dry-run，向后兼容 event schema，旧消费者跳过未知事件但刷新快照；不可兼容需停机迁移/备份恢复。公网托管另需 TLS、反向代理、注册限制、速率限制、隐私政策、滥用处置、日志保留、出口隔离及恢复演练通过；不在 v0.1.0 自动宣称生产 SLA。

## 14. GitHub 仓库蓝图（目录规范，不是已生成代码）

```
polymind/
  README.md / README.zh-CN.md / LICENSE / SECURITY.md
  CONTRIBUTING.md / CODE_OF_CONDUCT.md / CHANGELOG.md
  .env.example / .gitignore / compose.yaml / pyproject.toml / uv.lock
  .github/workflows/              # CI, images, release
  apps/web/                      # pages, features, api, store, i18n
  services/api/                  # routers, auth, dependencies
  services/worker/               # jobs, lease, recovery, graph runner
  packages/polymind_core/        # shared Python package
    domain/                      # entities, policies, states, decision
    application/                 # use cases, commands, unit of work
    contracts/                   # schema, events, errors
    runtime/                     # graphs, scheduler, harness, context
    agents/                      # registry, role profiles
    models/                      # adapter, router, capability
    tools/                       # gateway, builtin, mcp adapter
    skills/                      # manifests & SKILL.md
    evidence/                    # parse, retrieve, verify
    persistence/                 # repositories, journal, eventstore
    observability/               # tracing, budget, usage
  evals/                         # runner, datasets, rubrics, experiments
  tests/                         # unit, contract, integration, e2e, faults, security
  infra/                         # docker, migrations, profiles, proxy
  docs/                          # PRD, SYSTEM_DESIGN, ADRs, runbooks, API
  examples/                      # synthetic inputs, screenshots, sample report
```

GitHub 默认分支保护、PR review、CI ruff/mypy/pytest/TS checks/Playwright/contract diff、dependency/secret/container scan、SBOM、build artifacts、版本 tag、可复现锁文件。CI 不使用真实 Key 的测试默认为 fixture；真实模型 smoke 手动受控，费用限制。README 明确产品价值、5分钟启动路径（实际验证后才写具体耗时）、demo与真实模型区别、部署模式、架构、数据隐私、已知限制、贡献方式；双语文档同版本。Apache-2.0 是拟议项目许可；检查现有代码权属、第三方依赖、模型/数据/字体/截图/品牌许可，禁止提交真实案件/客户资料/日志/Key；发布前 secret scan 包括 Git 历史。公开 issue 模板提醒不贴隐私，SECURITY.md 提供私密漏洞报告路径。首发 tag v0.1.0 不表示 SLA。

## 15. 研发里程碑与发布门

| 阶段 | 交付/依赖 | 退出条件 |
|---|---|---|
| R0 Contract freeze | ADR、状态表、GraphState、事件、模型/工具契约、数据权限、需求矩阵 | 全部 P0 对应测试；对轮次/权限/恢复关键语义完成评审 |
| R1 Vertical slice | PostgreSQL、auth、Session、source、Fake adapter、三专家屏障、基础报告 | Compose fixture 完整创建到导出，初始上下文隔离 |
| R2 Deliberation engine | scheduler、dynamic panel、plan patch、decision、context、budget | 选择性辩论/无冲突/无法推荐/边界 fixture；版本 CAS |
| R3 Runtime control | journal、leases、checkpoint、SSE、HITL、追加资料 | 崩溃恢复/重发/事件重连/干预/并发预算故障测试 |
| R4 Integration & security | 真实模型云端/本地/混合，出域，上传安全、UI、部署 | 三种模型模式 E2E、断网与安全测试、备份恢复 |
| R5 Release | 评测 harness、文档、license audit、镜像、release tag | 所有 P0 门禁与 10+ E2E，验收证据入库，无未解决高风险缺陷 |

最低 E2E：正常报告、FAST_PASS、独立屏障、关键议题动态Panel、暂停中途/恢复、定向干预、追加材料、约束变更重评、早停 partial、模型结构失败、预算耗尽、Worker crash、SSE重连、跨账号越权、删除、导出；另真实 cloud/local/hybrid/断网、撤销模型、恶意 SSRF、混合派生泄漏。故障注入要覆盖 provider 已调用未保存、业务提交后 checkpoint 未写、过期 worker 晚提交、两个并行 budget reservation 竞争、stop 与 complete 竞争、源删除与 active run 竞争。每项有 fixture、预期事件序列、数据库不变量和 trace。原 NFR p95 创建<1.5s（100请求不含LLM），事件<2s（commit→render），100次重连无重卡，安全点暂停、所有P0预算和隔离测试为目标，需记录硬件/版本/测量方法；不作为已测性能。

发布证据：测试报告、版本 manifest、三模式 smoke trace（脱敏）、网络抓包摘要、故障矩阵、性能原始数据、评测结果/未测声明、备份恢复记录、许可核查。任一高危越权/密钥泄露/隐式外发/预算绕过/数据损坏阻断发布。真实模型质量未证明多Agent优于单Agent时，README 只描述机制，不宣称提升。

## 16. 合成演示场景（非运行记录）

用户提出“是否开发 AI 学习规划 App”，2个月验证，预算2万元，上传两份合成访谈材料。独立 Proposer 提 App，Skeptic 质疑留存，Pragmatist 提人工+微信验证。Moderator 提取留存/成本/差异化；调度留存给 Proposer+Skeptic，成本给 Pragmatist+Skeptic；V0 保留两候选。用户暂停后定向要求执行专家仅按每月2000元验证成本，追加一份资料。系统 ACK→PAUSED→解析成功→resume→Context V1，重开成本议题，生成 V1，旧发言不改写。依据仍不足时报告 conditional：先开展两周、20名用户的低成本验证（示例计划，不是已经验证的结果），列约束检查、指标、证据与未决问题。报告供用户确认并导出。

## 17. 待确认/局限

- 本文保留附件 FR-01–15、19–21 P0；FR-16–18 仍 P1。新增 ADR/Skill、MCP optional、默认本地、轮次粒度、降级阈值、数据保留、许可均为设计建议，未获用户明确冻结。
- 未访问任何现有源码仓库，未实现或运行系统、未测试具体依赖版本、模型能力、硬件性能、网络控制与预算计量；不能称已可上线。原文中竞品5个实测、访谈和30+题集均待执行。
- 上线前必须确认注册/身份恢复（自托管管理员初始化、托管邮件验证另评审）、目标部署地区与隐私规则、模型费用、云端供应商策略、公开数据及校企成果权属。外部模型版本和非确定性会影响复现。
- 本设计不含应用实现、真实 dataset、正式 OpenAPI 文件、迁移 SQL 或 UI 像素级稿；它们是 R0/R1 的实现产物，不在当前禁止写代码的范围内。

## 18. 实施资料

原附件：PRD V1.2 第5–16页（功能、业务、非功能、实验）；技术 V1.2 第3–25页（架构、状态、模型、证据、事务、接口、验收）。外部参考为 2026-12-02 查阅的官方资料；版本在开发启动时锁定。

- LangGraph Graph API: https://docs.langchain.com/oss/python/langgraph/graph-api （Send/Command 与图控制流）
- LangGraph Persistence: https://docs.langchain.com/oss/python/langgraph/persistence （checkpoint/store）
- LangGraph Interrupts: https://docs.langchain.com/oss/python/langgraph/interrupts （中断与节点重执行）
- vLLM OpenAI-compatible serving: https://docs.vllm.ai/en/latest/serving/online_serving/openai_compatible_server/
- vLLM GPU installation: https://docs.vllm.ai/en/stable/getting_started/installation/gpu/
- Langfuse masking: https://langfuse.com/docs/observability/features/masking
- MCP tool annotations: https://blog.modelcontextprotocol.io/posts/2026-03-16-tool-annotations/ （工具描述不是权限保证）
- FastAPI: https://fastapi.tiangolo.com/ ; Pydantic: https://docs.pydantic.dev/latest/ ; SSE: https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events
