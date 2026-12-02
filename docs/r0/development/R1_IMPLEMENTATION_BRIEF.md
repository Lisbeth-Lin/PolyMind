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
