# PolyMind 百策

> 汇百家之智，寻更优之策。  
> Multi-Agent Deliberation & Decision Workspace

面向复杂任务分析与多方案决策场景，构建支持用户实时干预、动态专家协作及全链路可观测的 Multi-Agent 决策系统。

**Development status / 开发状态：R0 契约冻结 + R0.5 交互原型（v0.1.0-prototype）。** 正式后端尚未实现；本仓库不代表生产级 v0.1.0 已发布。

## Quick start / 快速体验

原型使用原生 HTML、CSS 和 JavaScript，无需 API Key 或外部模型服务。

1. 克隆仓库：`git clone https://github.com/Lisbeth-Lin/PolyMind.git`
2. 使用 Chrome / Edge 打开 `PolyMind/prototype/index.html`。
3. 若浏览器限制本地文件存储，可进入 `PolyMind/prototype` 执行 `python -m http.server 8000 --bind 127.0.0.1`，访问 http://127.0.0.1:8000/ 。

[原型源码](prototype/index.html) · [演示操作指南](prototype/README.md) · [原型测试报告](prototype/TEST_REPORT.md)

演示包含任务创建、模拟独立研究与选择性辩论、动态专家组、暂停恢复、定向干预、资料追加、方案评价、报告导出及模拟故障恢复。原型使用合成数据和浏览器状态；请勿输入真实 API Key 或敏感信息。自定义任务并不产生真实模型分析结果。


### Online demo / 在线体验

GitHub Pages (static prototype): https://lisbeth-lin.github.io/PolyMind/ — available after Pages deployment succeeds.

The root page is now the V3.0 Editorial product website, with direct links to the interactive workspace, architecture case study and evaluation plan. The canonical workspace remains `prototype/index.html`. To enable hosting, select **Settings → Pages → Deploy from a branch → main → / (root) → Save**. The demo is entirely browser-side and does not call live models.

## Website / 网站结构

- [Product homepage](https://lisbeth-lin.github.io/PolyMind/)
- [Interactive workspace](https://lisbeth-lin.github.io/PolyMind/prototype/index.html)
- [Engineering case study](https://lisbeth-lin.github.io/PolyMind/architecture/)
- [Evaluation plan](https://lisbeth-lin.github.io/PolyMind/evaluation/)

V3.0 uses a paper-and-ink design system, local CSS/JS, a six-step interactive workflow illustration, product-view switching, compact issue rows, document-style deliberation and collapsible Inspector tabs. Existing demo runtime is preserved. The architecture and evaluation pages clearly distinguish planned backend work from the simulated frontend.

## Architecture / 目标架构

- **Multi-Agent Orchestration**：LangGraph、Agent Registry、议题调度、动态 Panel、双层 Loop、稳定 Plan Snapshot。
- **Agent Harness**：Tool Gateway、Model Router、Skill Registry、Pydantic 输入输出契约、预算与权限管理。
- **Context & Durable Execution**：PostgreSQL 分层记忆、议题级 Context Builder、Checkpoint、Execution Journal、幂等业务提交。
- **Human-in-the-Loop**：REST/SSE、版本化命令、安全点暂停与恢复、用户定向干预。
- **Decision Engine**：硬约束过滤、多维评分与不确定性区间，保留未决分歧。
- **Evaluation & Deployment**：Evaluation Harness、可选 Langfuse/MCP/vLLM、Docker Compose、CI/CD。

以上为冻结设计中的目标架构，而非当前原型已实现的后端功能。

## Design & contracts / 研发文档

| Document | Purpose |
| --- | --- |
| [System Design V2.0](docs/SYSTEM_DESIGN.md) | 总体架构与研发规范 |
| [R0 Contract Baseline](docs/r0/CONTRACT_BASELINE.md) | GraphState、Agent、Run 状态机、事件、恢复与数据权限 |
| [JSON Schema Registry](docs/r0/schemas/contracts.schema.json) | 68 项机器可读数据结构 |
| [Requirements Traceability](docs/r0/matrices/requirements_traceability.csv) | 34 项需求及验收追踪 |
| [R0 Validation](docs/r0/VALIDATION.md) | 静态检查结果及未运行的工程测试 |
| [R1 Implementation Brief](docs/r0/development/R1_IMPLEMENTATION_BRIEF.md) | 下一阶段开发任务书 |

## Roadmap / 开发路线

- [x] R0 — 系统契约冻结及静态检查
- [x] R0.5 — 交互式网页演示原型
- [ ] R1a — 正式工程初始化、数据库、契约与恢复可行性验证
- [ ] R1b — 前后端最小闭环
- [ ] R2 — 多 Agent 核心引擎与决策模块
- [ ] R3 — 可靠运行、SSE 与 HITL
- [ ] R4 — 真实模型接入、安全与部署
- [ ] R5 — Golden Set、对照实验、自动化测试与正式发布

真实模型评测、生产级故障恢复、数据权限、出域控制与部署性能均待实现和验证。当前未发布实测质量提升或 Token 节省指标。

## License

See [LICENSE](LICENSE).
