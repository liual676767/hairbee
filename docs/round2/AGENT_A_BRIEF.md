# Agent A 任务书 —— 后端补口（web 聚合端点 + 桥接加固）

## 分支与所有权
- 分支：`feature/A-backend-gaps`（从 HEAD 31d74eb 切出，已存在，直接 checkout）
- **只许改**：`services/api/app/api/v1/**`、`services/api/app/integration/advisor_router.py`（仅当 B 未实现时的降级占位）、`docs/api/**`、`services/api/tests/round2/**`（你自己的新测试文件）
- **禁止碰**：`app/main.py`、`app/ai/**`、`app/ops/**`、`apps/**`、既有测试文件

## 环境（已就绪）
- Python：`services/api/.venv/Scripts/python.exe`
- PG：`127.0.0.1:55432`（hairbee / hairbee_dev，dev 库 `hairbee`，测试库已有）
- Redis：`6379无`；用 `56379`（第一/五阶段）和 `6380`（第三阶段）
- 测试环境变量：
  - foundation: 免 env（conftest 默认指向 hairbee_foundation_test）
  - ai / recommendation / user_center：`TEST_DATABASE_URL=postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_test` + `TEST_REDIS_URL=redis://127.0.0.1:6380/15`
- 跑测试须在 `services/api/` 目录下执行。

## 任务（按冻结文档 §6 Agent A）
1. **新增 `app/api/v1/web_overview.py`**，实现两个端点并挂到 `app/api/v1/router.py`：
   - `GET /api/v1/home/overview`：Bearer 可选。已登录时聚合：`uc_users` 档案（经 auth_bridge）、`user-center/overview` 统计（蜜豆 balance、优惠券数、收藏数、报告数）、今日打卡状态（uc_checkins）、最近 1 条已投影报告摘要、Top 3 推荐（复用第四阶段 RecommendationsService，登录用户 user_key=user id；无画像时返回空数组）。未登录时返回 HTTP 200 + `{"demo_mode": true, ...中性演示结构}`（对齐 mockAdapter 的字段结构，但明确不伪造报告）。
   - 返回字段必须精确对齐 `apps/web/src/types/index.ts` 的 `HomeOverview`：`user{handle,uid,phone,member,joinedAt}`, `latestReport`, `checkin`, `beans`, `couponCount`, `favoriteCount`, `reportCount`, `recommendations[]`。
   - `GET /api/v1/questionnaire`：返回 8 题，结构对齐 `DiagnosisQuestion`（id/label/options[{value,label,hint?,effects}]）。题目内容参考 `apps/web/src/data/questionnaire.ts`（只读参考，把题目数据放到后端 `app/api/v1/web_overview.py` 内常量或独立 `questions.py`）。注意：不要 import 前端代码，手写对齐的数据。
2. **登录探测端点**（如果 `auth/me` 已存在则复用，勿重复）：确保 `GET /api/v1/auth/me` 可用于前端 remote 模式判断登录态。
3. **advisor 降级占位**：检查 `app/integration/advisor_router.py` 是否存在。若不存在，按冻结契约 §2.2-1 建文件并实现规则降级版（关键词匹配：油性/干性/头屑/敏感/染烫/频率/预算/推荐理由 → 返回对应文案 + 商品ID列表 + disclaimer:true），并暴露 `register(app)` 函数供主控挂载；**不改 main.py**。此文件若已被 B 完成，跳过。
4. **新测试**：`services/api/tests/round2/test_web_overview.py`——用 fastapi TestClient + 独立测试库（参考 tests/foundation/conftest.py 风格，自建 conftest.py 于 tests/round2/ 下，库用 `hairbee_round2_test`，自己 create/drop，勿动其他测试库）。覆盖：未登录 overview 的演示结构、登录后 overview 字段、questionnaire 8 题。

## 交付物
- 提交到分支 `feature/A-backend-gaps`（commit 格式：`feat(a): ...`）
- `docs/round2/A_REPORT.md`：改动清单、启动统一入口后 curl 验证输出、遗留问题
- 验证：`pytest tests/foundation -q` 仍 23 passed + 新 tests/round2/test_web_overview.py 全绿

## 冻结契约速记
- 错误信封：错误响应统一 `{"code":40xxx,"message":...,"data":null,"request_id":...}` + 平行 `error:{...}`（app/integration/envelope.py 已全局处理，你不需重复实现，但自定义 raise 语义须用 `app/errors.py` 既有异常类）
- 新路由挂 `/api/v1` 前缀，加进 `app/api/v1/router.py`
- 禁止 DROP/TRUNCATE/ALTER 破坏性语句；新表一律不用（本轮不建新表）
- Bearer 解析复用 `app/integration/auth_bridge.make_unified_require_auth()` 或直接取 `request.state.user`（看 main.py 里 foundation 部分怎么注入），不要重写 JWT 逻辑
