# R1 candidate verification — 2026-12-03

Local environment: Python 3.13.5, FastAPI 0.128.2, Pydantic 2.13.5, SQLAlchemy 2.0.50, SQLite. No PostgreSQL server/client driver, Docker or LangGraph installed; container DNS could not resolve github.com. No remote desktop connected. No true model calls. Results are functional preview tests only.

Actual command: `python -m pytest -q tests/test_r1.py --disable-warnings`

```
.......                                                                  [100%]
7 passed in 2.69s
```

Actual SQLite Alembic `upgrade head` succeeded; `current` printed `r1_0001 (head)`. Python `compileall` passed. The seventh test launches an independent Python worker subprocess sharing the persistent DB; API runs via FastAPI TestClient, not deployed HTTP/browser. Other six cover strict request/weight/CSRF, create→upload→parse→run→staging→barrier→fixture report/Markdown→cross-user denial→revocation, crash after business commit/reclaim/stale epoch, call limit partial, TXT/PDF/DOCX/OCR/corrupt parser behavior, logout. No user files were used in tests.

| Release gate | State |
| --- | --- |
| SQLite preview, seven tests | PASS |
| PostgreSQL real integration | NOT_RUN |
| LangGraph fenced put/put_writes | NOT_IMPLEMENTED / NOT_RUN |
| Full 68 contracts / original 17 fixture parity / TS | NOT_COMPLETE |
| Python 3.12 / full dependency lock / Compose clean launch | NOT_RUN |
| Browser E2E / real HTTP UI | NOT_RUN |
| Degraded 2/3 HITL, active revoke | NOT_IMPLEMENTED |
| CI | Workflow provided; verify GitHub checks separately |

R1a GATE_BLOCKED. R1b PREVIEW_TESTED only, not VERIFIED. No merge/release authorized from these results.
