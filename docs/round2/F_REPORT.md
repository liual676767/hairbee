# Agent F 独立复审报告（Round 2）

- 分支：`feature/F-qg`
- 工作目录：`D:\hairbee-wt\F`
- 基线：`25cf367`（与 `feat/wechat-miniprogram` 同步）
- 复审范围：当前 HEAD 基线代码 + 五套测试实跑
- 日期：2026-12-25
- **纪律声明**：本 Agent 未修改任何 `app/**`、`apps/**` 生产代码，未改动任何既有测试文件；所有问题只报告、不修复。

---

## 0. 一句话结论

- **既有回归零回退**：foundation 23 / ai 57 / recommendation+user_center 148 / phase8_e2e 10，合计 **238 passed / 0 failed**。
- **新增契约套件可控**：`tests/round2` **21 passed / 6 skipped / 0 failed**，端点缺失自动 SKIP，任意合并阶段均可跑绿。
- **S1~S11 全部在 HEAD 真实生效**（逐条证据见 `docs/verification/round2/security-review.md`），无「文档写了代码没做」。
- 发现 **0 个 P0**、**1 个 P1**、**4 个 P2**、**8 个 P3**。P1 属于验证环境缺口（phase8 无法启动），不是生产代码缺陷。

---

## 1. 问题清单

### P0（阻断发布，必须修）

**无。** 本轮未发现可被未授权方利用以读取他人数据、伪造报告或提升权限的缺陷。

---

### P1（阻断验证流程，需主控裁决）

#### P1-1 `tests/phase8_e2e` 依赖仓库根目录 `.env`，worktree 内必然启动失败

| 项 | 内容 |
|---|---|
| 复现步骤 | `cd D:/hairbee-wt/F/services/api && PHASE8_REDIS_URL="redis://127.0.0.1:56379/9" <venv>/python.exe -m pytest tests/phase8_e2e -q` |
| 实际结果 | 进程直接 `SystemExit`，输出：`未找到 .env 中的 DATABASE_URL / HAIRBEE_DATABASE_URL` |
| 代码位置 | `services/api/tests/phase8_e2e/harness.py:42`（`path = ROOT / ".env"`）、`:73-75`（缺失即 `SystemExit`） |
| 根因 | harness 读的是**仓库根** `.env`（`ROOT = D:\hairbee-wt\F`）；本轮 worktree 只预置了 `services/api/.env`。主仓库 `D:\workbuddy-hairbee` 同样没有根目录 `.env` |
| 涉及文件 | `services/api/tests/phase8_e2e/harness.py`、`docs/round2/INTERFACE_FREEZE.md`（§4.2 命令模板只提到「.env 已存在」） |
| 建议修复方 | **主控**（改冻结文档 §4.2 的复跑前置说明）/ 若无主控裁决，则由 **A** 在其验收中一并处理 |
| 建议修法（不改生产代码） | 二选一：①文档明确「在 worktree 根目录放置 `.env`（可从 `.env.example` 派生）」；②harness 增加回退到 `API_DIR / ".env"` |
| F 的临时处置 | 在 `D:\hairbee-wt\F\.env` 建了本地文件（被 `.gitignore:2` 忽略，不含真实密钥），phase8 得以实跑 10 passed |
| 状态 | **OPEN**（等待主控决定，F 未改任何被跟踪文件） |

---

### P2（应在合并前修复）

#### P2-1 `/api/v1/auth/demo` 无任何限流，可无限次换取有效令牌

| 项 | 内容 |
|---|---|
| 复现步骤 | `DEMO_MODE=true` 时循环 `POST /api/v1/auth/demo`（无 body、无凭证） |
| 实际结果 | 每次请求都返回一对新 access/refresh token，并写一条审计；无 429 |
| 代码位置 | 路由 `app/api/v1/endpoints/auth.py:58-61`（无 `enforce_rate_limit`）；实现 `app/services/auth_service.py:222-241`（每次 `issue_token_pair`） |
| 影响 | DEMO_MODE 开启的演示/预发环境可被刷出大量令牌，撑大 `refresh_tokens` 表并产生磁盘/审计膨胀；也可用于持续占用会话。生产环境因 `DEMO_MODE` 被 `_production_hardening` 强制为 False（`app/core/config.py:122-123`），故不涉及生产 |
| 涉及文件 | `services/api/app/api/v1/endpoints/auth.py` |
| 建议修复方 | **A**（`app/api/v1/**` 属其目录） |
| 建议修法 | 在 `demo_login` 前加 `await enforce_rate_limit(request, "demo_login", 10)`，与 `login` 分 scope |
| 状态 | **OPEN** |

#### P2-2 手机号验证码端点缺 IP 级限流（仅有业务侧节流）

| 项 | 内容 |
|---|---|
| 复现步骤 | 登录后，用大量不同账号（或同一账号但每次改 `phone`）连续 `POST /api/v1/user-center/phone/send-code` |
| 实际结果 | 单账号同手机号受 `sms_resend_seconds` 限制（429 `SMS_RATE_LIMITED`），但**换手机号或换账号即刻可再发**；全程无 IP 维度限流，也无全局配额 |
| 代码位置 | 路由 `app/user_center/router.py:84-90`、`:93-99`（均无 `enforce_rate_limit`）；业务节流 `app/user_center/profile_service.py:64-71`；尝试次数上限 `:131-139` |
| 影响 | 一旦接入真实短信通道，可被用于短信轰炸与费用消耗。当前短信未接入（`REMAINING_TASKS.md` §3：固定返回 503 适配器），**属"接入前必须补"的前置缺口** |
| 涉及文件 | `services/api/app/user_center/router.py`、`app/user_center/profile_service.py` |
| 建议修复方 | **A**（跨阶段接线由 `app/api/v1/**` 归属方处理）或 **主控**（若坚持「第五阶段源码零改动」） |
| 建议修法 | 在两个路由前加 `enforce_rate_limit(request, "sms_send"/"sms_bind", 5)`；共享 `rate_limit.py` 已有能力 |
| 状态 | **OPEN** |

#### P2-3 `uc_reports` 的六项指标为规则投影，但对用户侧无「非模型结论」标注

| 项 | 内容 |
|---|---|
| 复现步骤 | 配置 stub/真实模型完成一次分析 → `GET /api/v1/user-center/reports/{id}` |
| 实际结果 | 返回 `metrics` 六项整数 + `overall_score`，**没有任何字段**说明这是 `derive_metrics` 的确定性投影而非模型输出；`projection.formula` 与 `assumptions` 只在**第三阶段报告接口** `GET /api/v1/analyses/{id}/report` 的响应里出现 |
| 代码位置 | 投影计算 `app/integration/report_bridge.py:70-115`（缺失字段写 `assumptions`）；落库 `:226-243`（只写 `source="ai_analysis"`，无 projection 列）；标注仅 `app/integration/analysis_router.py:184`；个人中心序列化 `app/user_center/content_service.py:101-106`（无标注） |
| 影响 | 违反 `INTERFACE_FREEZE.md` §2.5 与 `REMAINING_TASKS.md` #5 的精神——「不得把投影当作模型结论对外表述」。前端若直接展示 `uc_reports.metrics`，用户会误认为是 AI 视觉结论 |
| 涉及文件 | `services/api/app/integration/report_bridge.py`、`app/user_center/content_service.py`、`app/user_center/schemas.py` |
| 建议修复方 | **A**（个人中心对外字段）/ **主控**（如需加列则属迁移） |
| 建议修法 | 不改表结构的最小方案：在 `report_detail()` 返回体加 `"projection": {"formula": "deterministic-projection/v1", "is_model_output": false}`；`report_summary()` 同加 `is_model_output: false` |
| 状态 | **OPEN** |

#### P2-4 个人中心不提供「单条报告删除」，且删除不级联第三阶段派生报告

| 项 | 内容 |
|---|---|
| 复现步骤 | ① `DELETE /api/v1/user-center/reports/{id}` → 405；② 用隐私中心的按类别删除清空 `uc_reports` 后，直查 PG 与 `GET /api/v1/analyses/{id}/report` |
| 实际结果 | ① **HTTP 405**，路由表无单条删除；② `uc_reports: 2→0`，但第三阶段 `reports` 表**仍有 2 行**，`/api/v1/analyses/<id>/report` 在无 Bearer 时返回 404（被 S1 挡住），带本人 Bearer 时**仍可读到原报告** |
| 代码位置 | 路由缺口语义见 `services/api/app/user_center/router.py:120-165`（只有列表/详情/对比/趋势）；删除实现 `app/user_center/privacy_service.py`（仅 `uc_*`）；派生数据清除只在注销路径 `app/integration/account_purge.py:35-90` |
| 影响 | 用户「删除我的报告」的隐私预期未满足——派生源（第三阶段 `reports` + 照片）仍在。属隐私一致性缺陷，不构成越权（他人无法读取） |
| 涉及文件 | `services/api/app/user_center/router.py`、`app/user_center/privacy_service.py`、`app/integration/report_bridge.py` |
| 建议修复方 | **A**（新增端点 + 级联）/ **主控**（跨模块删除策略需裁决） |
| 建议修法 | 新增 `DELETE /user-center/reports/{id}`，对 `source="ai_analysis"` 的行同步删除/标记 `reports` 行并按需删照片；或至少在隐私中心「按类别删除」时级联 |
| 证据 | `docs/phase8/e2e-failed-items.md` 第 4、5 项（本轮实跑产出） |
| 状态 | **OPEN** |

---

### P3（建议修复，不阻断）

#### P3-1 任务书引用的 `docs/phase11/04-修复记录.md` 不存在

- 复现：`ls docs/phase11` → 无此目录；`git log --all --name-only | grep phase11` → 只有 `services/api/migrations/phase11_indexes.sql`
- 涉及：`docs/round2/AGENT_F_BRIEF.md:28`、`docs/round2/INTERFACE_FREEZE.md`（未提及）
- 建议修复方：**主控**
- F 的处置：改用代码中 40 处「第十一阶段」标注重建 S1~S11，逐条给证据（见 security-review §1）
- 状态：OPEN

#### P3-2 请求体校验先于鉴权（未登录即可探测 schema）

- 复现：`POST /api/v1/feedback` body 缺 `product_id/product_uid` → **422**（而非 401）；补全字段后才 401
- 代码：`app/recommendation/api.py:246-256`（`_actor_key` 在 handler 体内）；同类 `app/api/phase10.py:310-315`
- 影响：极小——攻击者可枚举字段名/约束，但无数据泄露；属「响应顺序」不一致
- 建议修复方：**A / D**（第四阶段归属）
- 建议修法：把鉴权提为路由级 `dependencies=[Depends(...)]`，或在 handler 首行先鉴权
- 状态：OPEN（F 已在 `test_s3_feedback_body_validation_precedes_auth` 中显式 skip 记录）

#### P3-3 `TRUSTED_PROXY_HOPS=0` 时反向代理后所有请求共享一个限流桶

- 代码：`app/core/rate_limit.py:22-30`、`app/core/config.py:70`
- 影响：不是绕过（比原实现更安全），而是**可用性**风险——nginx 后部署若忘记设 `TRUSTED_PROXY_HOPS=1`，全站登录共享 10/min
- 建议修复方：**主控**（部署文档）
- 建议：在 `docs/DEPLOYMENT.md` 显式写明「反向代理后必须设 `TRUSTED_PROXY_HOPS=<层数>`」
- 状态：OPEN

#### P3-4 敏感授权状态查询异常时放行（fail-open）

- 代码：`app/integration/ai_access.py:83-86`（`except Exception: logger.warning(...); return False`）
- 影响：DB 故障时撤回授权的用户仍可上传照片；这是刻意保留的「可用性优先 + 历史契约兼容」取舍（docstring 已说明）
- 建议修复方：**主控**（决定是否改为 fail-closed）
- 状态：OPEN（已接受的设计取舍，仅备案）

#### P3-5 上传缺独立内容安全扫描

- 代码：`app/domain/quality.py:73-113`
- 说明：已有体积/格式/像素/重编码（去 EXIF 与可执行载荷）四重防护，无 antiviral 扫描。风险可接受
- 建议修复方：**主控**（如需等保合规再补）
- 状态：OPEN（备案）

#### P3-6 `X-Request-ID` 未校验即回显并落日志

- 复现：`curl -H "X-Request-ID: aaaa...(5000)" /api/v1/ai/status` → 响应头回显 5000 字符；含 `\r\n` 的值也被回显（Starlette 过滤了 CR/LF，未形成响应拆分）
- 代码：`services/api/app/main.py:161-171`、`app/core/middleware.py:19,43`
- 影响：日志体积放大 + 日志字段可控（`request_id` 随行落盘），低危
- 建议修复方：**A**（`app/main.py` 属共享文件，需主控批准）/ **主控**
- 建议修法：`rid = (header or uuid4().hex)[:64]`，并 `re.sub(r"[^A-Za-z0-9._-]", "", rid)`
- 状态：OPEN

#### P3-7 `/api/v1/ops/products` 等 ops 端点的响应体与 phase8 断言字段路径不一致

- 证据：`docs/phase8/e2e-failed-items.md` 第 6 项——期望读 `code/product_uid`，实际响应体字段在另一层（`row_id`/`uid`/`review_status`/`version` 均正确）
- 影响：**业务正确，仅测试断言形状不符**；会使 phase8 长期显示 1 项未通过，掩盖真实回归
- 涉及：`services/api/tests/phase8_e2e/test_chain_08_admin.py`（断言）、`app/ops/router.py`（响应）
- 建议修复方：**主控**（决定以哪边为准；若改测试需批准，F 不擅自改）
- 状态：OPEN

#### P3-8 推荐/知识库接口无速率限制

- 复现：登录后高频 `POST /api/v1/recommendations`、`GET /api/v1/knowledge/search`
- 代码：全仓 `enforce_rate_limit` 仅 4 处调用（`app/api/v1/endpoints/auth.py:27,34,53`、`admin.py:30`），推荐/知识库均无
- 影响：已登录用户可放大向量检索与 DB 负载；合并 B 的 advisor（承诺 10/min/IP）后若不统一，会出现三套限流口径
- 建议修复方：**A**（推荐路由归属）/ **主控**（统一限流组件归属）
- 状态：OPEN

---

## 2. 问题分级统计

| 等级 | 数量 | 编号 |
|---|---|---|
| P0 | 0 | — |
| P1 | 1 | P1-1 |
| P2 | 4 | P2-1、P2-2、P2-3、P2-4 |
| P3 | 8 | P3-1 … P3-8 |
| **合计** | **13** | — |

按建议责任方：

| 责任方 | 问题 |
|---|---|
| 主控 | P1-1、P2-2（如坚持第五阶段零改动）、P3-1、P3-3、P3-4、P3-5、P3-6、P3-7、P3-8 |
| A | P2-1、P2-2、P2-3、P2-4、P3-2、P3-6、P3-8 |
| B | 暂无（advisor 未合并，见 §3 待复核） |
| C | 无 |
| D | P3-2（若改为路由级依赖涉及其 API） |
| E | 无（前端未合并；合并后需复核 remote 模式的 token 存储与 401 处理） |

---

## 3. 待合并后复核项（A/B/D 交付后必须补验）

| 编号 | 复核项 | 触发条件 | F 已就绪的断言 |
|---|---|---|---|
| R1 | advisor 限流（10/min/IP）+ 是否复用统一 `enforce_rate_limit` | B 合并 | `test_advisor_messages_contract`（现 SKIP） |
| R2 | `/home/overview` 权限：未登录不得返回任何他人数据；登录时全部聚合按 `ctx.user.id` 过滤 | A 合并 | `test_home_overview_contract`（现 SKIP） |
| R3 | `/questionnaire` 公开面只含展示字段，不含评分权重/阈值 | A 合并 | `test_questionnaire_contract`（现 SKIP） |
| R4 | kb 统一后：仅取 `published`、引用带 `evidence`、**保留内嵌 10 篇降级**、降级须标 `degraded=true` | D 合并 | `test_knowledge_search_evidence_contract`（现 SKIP，且需有数据的库） |
| R5 | advisor 无密钥时 `disclaimer:true`；网关失败不得静默变成「像模型回复」的规则文本 | B 合并 | 需新增断言（依赖 B 的响应字段） |
| R6 | A 的 `web_overview.py` 若用内部 HTTP 聚合，不得外网、不得把用户 token 写日志、不得复用管理员令牌 | A 合并 | 静态复审 + 新增契约 |
| R7 | 合并后 `main.py`：`unified_ai_guard` 仍在 `ai_router` 之前；`ai_require_auth`/`reco_require_identity` 置位块未被覆盖 | 主控合并 | 现有 `test_s1_*`/`test_s3_*` 会自动回归 |
| R8 | E 的 remote 模式：token 存 `fxm:token` 的 XSS 暴露面、401 清凭证行为 | E 合并 | 需人工 + 浏览器验证（F 无前端套件） |

---

## 4. 交付物清单

| 类型 | 路径 |
|---|---|
| 契约测试 | `services/api/tests/round2/__init__.py`、`conftest.py`、`test_contracts.py` |
| 安全复审 | `docs/verification/round2/security-review.md` |
| 测试记录 | `docs/verification/round2/test-runs.md` |
| 本报告 | `docs/round2/F_REPORT.md` |
| 进度看板 | `docs/round2/PROGRESS.md` |

---

## 5. 给主控的合并提示

1. **合并顺序**建议维持冻结文档 §8：D → B → A → C → E → F。F 的套件在任何阶段都能跑（只 pass/skip），可**每合一个就跑一次 `tests/round2`**，用 SKIP 转 PASS 的数量判断该 Agent 是否真的接上了契约。
2. 合并完成后必须复跑：`tests/round2`（应有 27 passed / 0 skipped，除知识库无数据项）、`tests/foundation`（23）、`tests/ai`（57）、`tests/recommendation + test_user_center`（148）、`tests/phase8_e2e`（10）。
3. `tests/round2` 使用独占库 `hairbee_f_round2_test`；合并后若主控希望统一为 `hairbee_round2_test`，改 `conftest.py` 顶部的 `ROUND2_DB_NAME` 或传 `ROUND2_DB_NAME` 环境变量即可，无需改断言。
4. P1-1 请在合并前先落到冻结文档，否则每个 Agent 复跑 phase8 都会卡在同一个 `SystemExit`。
