# PolyMind 百策 · 交互式网页演示原型

版本：v0.1.0-prototype；状态：PROTOTYPE，非 R1a 工程门禁通过、非正式 v0.1.0 发布。

## 启动
直接使用 Chrome/Edge 打开 `index.html`。无第三方库、无 API Key、无网络依赖。如浏览器限制 `file://` 本地存储，可以在该目录运行 `python -m http.server 8000 --bind 127.0.0.1` 并访问 `http://127.0.0.1:8000/`。原型中的 CSP 禁止网络连接；网页仅由本地静态资源提供。浏览器可能限制下载或 localStorage，具体行为取决于浏览器安全策略。

## 演示路径
1. 初始打开为 AI 学习规划 App 示例，处于 PAUSED。检查左侧议题与右侧动态 Panel。
2. 在人类干预区选择执行专家，输入问题并发送。命令为待生效；点击继续，在模拟批次边界查看 Context 更新和模拟回应。
3. 点击暂停、追加 TXT/MD 文件、调整评价标准（整数权重合计100），再继续。PDF/DOCX 仅提供元数据。
4. 切换方案版本、事件流；在运行追踪页面检查模拟 Checkpoint。
5. 运行结束后打开报告，对比候选、硬约束、评分区间和未决事项，下载 Markdown / JSON。
6. 故障注入：超时后恢复；专家缺席确认；预算耗尽部分报告。新建讨论选择 5000 Token 可演示真实浏览器预算门。
7. 在模型设置中添加模拟连接并模拟探测；新建讨论选择每角色绑定，local_only 不允许云端连接。
8. 重置演示数据清除浏览器存储中的任务、命令和自建模拟模型。

## 实现边界
- 单 HTML 文件，原生 HTML/CSS/JS；面向演示，不是生产前端技术栈。使用本地模拟事件和状态，不含 LangGraph、FastAPI、真实 SSE、PostgreSQL、真实 LLM 或网络工具。
- 预置案例使用合成文本及评分；自定义任务使用通用脚本，所有评分未知，不生成真实分析结论。评分实现仅为演示规则，不能替代 R0 DecisionEngine 契约测试。
- 初始观点屏障、动态 Panel、暂停恢复、命令状态、版本、故障、预算、报告均是浏览器模拟。模拟故障不执行真实 Worker 接管、专家缺席真实调度或费用对账。事件为 UI 演示字段子集，不符合所有生产 Schema 的严格合同。
- localStorage 保存任务标题、描述、约束、用户干预、文件元数据与模拟连接地址等。不要输入真实密钥或敏感数据。用户上传 TXT/MD 的前8KB预览仅存当前页面内存，刷新后丢失；不会网络发送。PDF/DOCX 不解析。历史数据可删除，生产级账号隔离、物理清理、权限和出域防护未实现。
- 暂停、恢复与浏览器刷新只是前端模拟；浏览器关闭不继续执行。切换正在运行的会话时自动暂停，属于原型简化行为。
- 只实现 PRD P0 主要业务体验，P1 自定义 Agent/关系图/分享和真正联网研究未实现。Evaluation Harness 展示实验规划，结果 NOT_RUN。

## 验证
`tests/browser_smoke.py` 使用 Python Playwright + Chromium，测试环境禁止真实页面 URL 导航，因此通过 set_content 注入同一 HTML，并替换 storage 为内存桩；它不验证实际 file:// 启动或浏览器真实 localStorage 跨刷新行为。该脚本仅验证浏览器交互，不是生产集成测试。已执行 Node 语法检查和 Chromium 交互冒烟，详见 TEST_REPORT.md。

## 下一开发阶段
1. R1a：按 R0 契约建立 monorepo、Pydantic、数据库迁移、真实 PG fenced checkpointer spike、CI。
2. R1b：Fake LLM 后端和最小垂直切片；React + TypeScript 迁移原型交互，使用真实 API 取代浏览器状态。
3. R2–R3：审议引擎、DecisionEngine、真实事件流和 HITL 恢复；R4 模型/隐私/部署；R5 评测、发布。

保留设计基线，后端接口不得直接从本演示数据结构反向定义。GitHub 发布前仍需核查项目权属与许可证，当前未提交任何远程仓库。
