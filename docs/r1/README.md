# R1 candidate — 本地后端预览

状态：`R1a GATE_BLOCKED` / `R1b PREVIEW_TESTED`。基线 main `d54b0d70a6022f8aba8dc446e013604ac5a11d47`，不替换 V3 官网、静态工作台或 R0 合同。根据冻结的 `docs/r0/development/R1_IMPLEMENTATION_BRIEF.md`，R1a 未通过不可宣布正式进入 R1b。本候选仅为独立预览分支，不推进正式发布状态。

## 快速运行（SQLite 预览，需 Python 环境）

在仓库根目录运行。此模式使用持久 SQLite，而非生产 PostgreSQL；不需要模型 API key。

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements-r1-preview.txt
alembic -c infra/alembic-r1.ini upgrade head
python -m services.api.bootstrap demo@example.invalid
```

按提示自行输入至少12字符的本地密码，不会写入源码。在两个终端（同一个仓库目录、同一环境变量）分别运行：

```bash
python -m uvicorn services.api.main:app --host 127.0.0.1 --port 8000
python -m services.worker.main
```

访问 `http://127.0.0.1:8000/r1`，用刚创建的账号登录，创建讨论，上传 TXT/MD/PDF/DOCX，刷新直到 READY，启动 fixture，等待三专家发布与报告，下载 Markdown。OpenAPI: `http://127.0.0.1:8000/docs`。不要把此候选部署到公开网络。

## PostgreSQL 候选（未在当前执行环境运行）

Docker Compose 使用 PostgreSQL 16、API 与独立 Worker；复制 `infra/r1.env.example` 为本地未跟踪的 `.env`，填写自选数据库密码及 URL（例如 `postgresql+psycopg://polymind:<URL-encoded-password>@db:5432/polymind`）。

```bash
docker compose --env-file .env -f infra/compose.r1.yml up --build -d
docker compose --env-file .env -f infra/compose.r1.yml exec api python -m services.api.bootstrap demo@example.invalid
```

在专用空测试数据库运行 `R1_TEST_DATABASE_URL=postgresql+psycopg://... python -m pytest -q tests/test_r1.py`（测试会创建并删除 R1 表，绝不可指向含用户数据的 DB）。依赖为当前直依赖版本与待验证 psycopg 范围，未生成完整锁；Compose 和 Python 3.12 尚未验证。

## 需求映射与实际边界

| R0/TC | 候选实现 | 证据/限制 |
|---|---|---|
| CT-00/08, TC-01/02 | 严格 Pydantic 输入子集、角色和权重校验、账号/Session CRUD | SQLite API 测试通过；不是全部68项定义的 parity |
| CT-07, TC-15 | SQLAlchemy 事务、Run 行锁、租约 epoch、业务 Journal、候选 checkpoint | 业务游标恢复与 stale 写入 SQLite 通过；不是 LangGraph saver，PG 门禁未过 |
| CT-09, TC-03/14 | 上传/解析、行/页/段定位、hash 去重、owner 隔离 | 合成四格式解析及越权测试通过；活跃任务撤权/删除暂拒绝，未实现完整实时撤权与清理 |
| CT-01/02/03, TC-05/06 | 三固定专家并行 Fake LLM、独立 snapshot、staging barrier | 3/3 正常屏障测试通过；2/3 人工降级、失败和超时场景尚未实现 |
| TC-13/16 | 结构化 fixture 报告/Markdown、调用数最低门 | 不进行议题抽取、评估、真实 Token 计量；完整预算账本待实现 |
| CT-05/06, R1b UI | 独立 `/r1` 薄原生页面 REST 轮询 | 尚未迁移 React/TS；既有 V3 Demo 不受影响；完整页面交互未自动化 |

## ADR / 阻断项

1. R0 权威是 PostgreSQL Domain DB；预览临时使用 SQLite 以实际测试 API 和独立 worker，不能替换正式方案。当前 SQL 表和 checkpoint 是 R1 草案，尚未覆盖全部 Schema、AgentTask/AgentResult、GraphState、OpenAPI/TS 对齐、事件 payload 校验。API 部分读取 envelope 是预览格式。
2. R0 要求真实 PG 事务内 fenced LangGraph `put` 和 `put_writes`。候选 `save_checkpoint` 仅演示业务行锁内 checkpoint；不是 LangGraph adapter。必须锁定 LangGraph/psycopg/PostgresSaver 版本并实测；不满足即采用经审查的 epoch namespace + authoritative pointer ADR。当前不可宣称 durable graph execution。
3. 暂未实现标准 journal attempts、真实模型请求、失败重试、待审批降级、MCP/SSE/HITL。所有 fixture 结果必须标明非真实分析。无正式决策推荐。测试中故障注入是业务提交后中断，未验证真实供应商或实际 PG 并发。
4. 本地候选鉴权仅限 loopback。公开部署前必须补全 CSRF/限速、文件解析隔离、持续权限检查、删除清理与输入安全。不要使用真实敏感材料或密钥。
5. 此分支不得合并或标记 R1a/R1b VERIFIED，直至上述门禁和 R0 样例、真实 PG/Graph、Compose E2E、依赖锁、类型生成及 CI 均得到验证。R2 不在本次范围。
