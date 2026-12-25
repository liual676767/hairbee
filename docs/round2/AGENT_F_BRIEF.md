# Agent F 任务书 —— 质量保证与安全审计（独立验证）

## 分支与所有权
- 分支：`feature/F-qg`（已存在，直接 checkout）
- **只许写**：`services/api/tests/round2/**`（新文件）、`docs/verification/round2/**`、`docs/round2/F_REPORT.md`、`docs/round2/PROGRESS.md`
- **禁止改**：`app/**`、`apps/**` 的任何生产代码；既有测试文件零改动

## 背景
仓库已完成六阶段集成（HEAD 31d74eb），测试基线：
- `pytest tests/foundation -q` → 23 passed
- `TEST_DATABASE_URL=postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_test TEST_REDIS_URL=redis://127.0.0.1:6380/15 pytest tests/ai -q` → 57 passed
- 同 env `pytest tests/recommendation tests/test_user_center.py -q` → 148 passed
- PG `127.0.0.1:55432`（hairbee/hairbee_dev）、Redis `56379`/`6380` 均已启动
- Python：`services/api/.venv/Scripts/python.exe`

## 任务（独立验证清单，全部只读审计 + 新增测试）

### 1. 契约守护测试（写 `tests/round2/test_contracts.py`）
用 TestClient + 独立测试库 `hairbee_round2_test`（自建 conftest.py，create/drop 自理）：
- 错误信封双形态：访问不存在路由/未授权访问，断言同时含 `code/message` 与 `error.code/message`
- `/api/v1/analyses*` 未带 Bearer → 401（S1 修复回归）
- `/api/v1/recommendations` 未登录 → 401（S3 回归）
- `/api/v1/auth/me` 桥接端点形状
- 注意：A/B/D 的新端点（advisor、home/overview、questionnaire、kb 统一）在他们的分支合并前不存在——测试写成**端口存在才断言，否则输出 SKIP**（用 try import / 路由探测），保证你的套件在任何合并阶段都能跑绿。

### 2. 安全复审（输出 `docs/verification/round2/security-review.md`）
针对当前 HEAD 代码静态审查，逐项给结论（PASS/FAIL/PENDING + 证据）：
- S1~S11（见 `docs/phase11/04-修复记录.md`）修复是否真实在 HEAD 生效（抽查 app/integration/ai_access.py、app/core/rate_limit.py、app/main.py:129/229/283/293/389）
- 上传接口：文件类型/大小限制、路径穿越（app/ai 或 app/services/storage.py）
- 限流键与绕过面（X-Forwarded-For 处理）
- 日志泄露（密钥/照片 base64 是否可能进日志）
- 未配置密钥时是否任何路径会伪造 AI 输出（重点查 app/ai/knowledge.py 的降级与 app/integration/report_bridge.py 的 derive_metrics 是否如实标注）
- 越权抽查：user-center reports/favorites/{id} 是否校验归属

### 3. 运行验证（输出 `docs/verification/round2/test-runs.md`）
- 实跑四套测试（foundation/ai/reco+uc/phase8_e2e）并记录命令与结果；phase8_e2e 需 `services/api/.env`（已存在）+ PG/Redis；若失败逐条记录原文，**不要修**，只报告
- `docs/verification/round2/PROGRESS.md` 维护：各 Agent 分支名、交付状态（未开始/进行中/完成）、你的验证结论

### 4. 独立复审结论（输出 `docs/round2/F_REPORT.md`）
按问题清单格式：编号 / 严重等级(P0-P3) / 复现步骤或代码位置 / 涉及文件 / 建议修复方(A~E) / 状态。**不改任何 Agent 的代码**，只报告。

## 验收
- `tests/round2/` 下你的测试独立可控（自带 conftest，独立库，有 SKIP 机制），在任何时点跑都不 fail（只能 pass 或 skip）
- 三份报告文件齐全：security-review.md、test-runs.md、F_REPORT.md
