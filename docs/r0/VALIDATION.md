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
