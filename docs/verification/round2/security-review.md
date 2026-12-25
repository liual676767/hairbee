# Round 2 安全复审（Agent F · 独立验证）

- 复审对象：`D:\hairbee-wt\F`（分支 `feature/F-qg`，基线 commit `25cf367`，与 `feat/wechat-miniprogram` 同步）
- 复审方式：静态代码审查 + 在独立库 `hairbee_f_round2_test` 上用 `TestClient` 实跑行为验证
- 复审日期：2026-12-25
- 只读纪律：本轮**未修改任何 `app/**`、`apps/**` 生产代码**，也未改动任何既有测试文件；发现的问题只记录，交由对应 Agent 修复

---

## 0. 关于 `docs/phase11/04-修复记录.md`（前置说明）

任务书要求逐项复核 `docs/phase11/04-修复记录.md` 的 S1~S11。该文件在当前 worktree **不存在**，在主仓库 `D:\workbuddy-hairbee` 也不存在（`git log --all --name-only` 从未入库过该路径；仅 `services/api/migrations/phase11_indexes.sql` 含 phase11 字样）。

处置：
1. 不伪造该文档内容；
2. 改用**代码中真实存在的「第十一阶段」标注**重建 S1~S11 清单（`grep -rn "第十一阶段" services/api/app` 得到 40 处标注，归并为 11 个安全/健壮性主题）；
3. 每条给出「HEAD 是否真实生效」的独立结论与证据行号；凡无法与原始 S 编号一一对应的，明确标注为「F 重建编号」。

> 本节本身就是一条流程问题，已登记为 `F_REPORT.md` 的 **P3-1**：任务书引用的输入文件缺失，需要主控补齐或确认废弃。

---

## 1. S1~S11 逐项复核（以代码中真实标注为准）

| 编号 | 主题（F 重建） | 关键位置 | 结论 | 证据 |
|---|---|---|---|---|
| S1 | 统一入口下 AI 分析接口强制 Bearer + 归属校验（防匿名旁路读照片/报告/日志） | `app/integration/ai_access.py:115-164`、`app/api/router.py:41-45`、`app/main.py:285` | **PASS** | 守卫作为 `APIRouter(dependencies=[...])` 挂在 AI 路由上（`app/api/router.py:45`）；`ai_require_auth` 仅在 `foundation + ai` 同时启用时置 True（`app/main.py:285`）；未带凭证 → `ServiceError("AUTH_REQUIRED", ..., 401)`（`ai_access.py:127`）；归属校验 `_owned_or_404`（`ai_access.py:52-61`、`:164`）。**实跑**：`GET /api/v1/analyses/<uuid>` 无 Bearer → 401；伪造 Bearer → 401；跨用户读取 → 404（见 §6 与 `tests/round2/test_contracts.py::test_s1_*`） |
| S2 | 报告类资源经 `report_id` 反查 `analysis_id` 再校验归属，避免只保护 analyses 而漏掉 reports | `app/integration/ai_access.py:98-112`、`:154-160` | **PASS** | `_analysis_id_of_report` 查 `Report.analysis_id`（`:108`），查不到/异常一律 `NotFoundError`（`:110-112`、`:157-160`）；归属查询异常 fail-closed（`:59-61`） |
| S3 | 统一入口下推荐/反馈接口强制登录，且 `user_key` 绑定登录用户，防冒名读写 | `app/recommendation/api.py:39-67`、`app/main.py:295` | **PASS** | `reco_require_identity` 在 `foundation + recommendation` 时置 True（`main.py:295`）；`_actor_key` 无凭证 → 401（`api.py:54-55`），`claimed not in ("anonymous", uid)` → 403（`api.py:65-66`）。**实跑**：`POST /api/v1/recommendations` 无登录 → 401；登录后 `user_key=someone-else` → 403 |
| S4 | 商品反馈接口（phase10）同样纳入统一认证 | `app/api/phase10.py:32-46`、`:315`、`:359` | **PASS** | `_feedback_actor` 在 `ai_require_auth` 为真且无凭证时 401（`phase10.py:36-42`）。**注意**：`_actor_key`/`_feedback_actor` 均在 **handler 体内**执行，pydantic 校验早于鉴权 → 非法体先得到 422（登记为 P3-2） |
| S5 | `client_ip` 不再无条件信任 `X-Forwarded-For` 第一段（限流绕过面） | `app/core/rate_limit.py:16-30`、`app/core/config.py:70` | **PASS** | 默认 `TRUSTED_PROXY_HOPS=0`（`config.py:70`），此时**完全不读** XFF，只用 `request.client.host`（`rate_limit.py:22,23-30`）；配置 >0 时从右向左取第 `len-hops` 段（`:28-29`）。**残余风险**：`hops=0` 时若真实部署在反向代理后，所有请求共享代理 IP → 变为「全站共享一个桶」，属可用性而非绕过问题（P3-3） |
| S6 | 登录/注册/管理员登录限流存在且 key 含 scope（防跨接口共享桶） | `app/core/rate_limit.py:33-61`、`app/api/v1/endpoints/{auth.py:27,34,53, admin.py:30}` | **PASS** | key = `hairbee:rl:{scope}:{ip}`（`rate_limit.py:37`）；固定窗口 incr+expire（`:42-46`）；超限 429 + `Retry-After`（`:50-57`）；组件故障降级放行并告警（`:60-61`）。**实跑**：`tests/foundation` 23 passed 内含 `test_login_rate_limit_returns_429`（`tests/foundation/test_security.py:9-17`）。**缺口**：`/api/v1/auth/demo`（`auth.py:58-61`）未调用 `enforce_rate_limit` → P2-1；`/user-center/phone/send-code`、`/phone/bind` 无 IP 级限流（仅有业务侧重发间隔与验证码尝试次数）→ P2-2 |
| S7 | 生产环境启动校验：弱 SECRET_KEY / DEBUG / DEMO_MODE / 默认管理员口令 / CORS 通配符一律拒绝启动 | `app/core/config.py:104-135` | **PASS** | `_production_hardening` 在 `APP_ENV=production` 时收集并抛错：密钥长度 <32 或含 `change-me`（`:110-119`）、`DEBUG=True`（`:120-121`）、`DEMO_MODE=True`（`:122-123`）、`AUTO_BOOTSTRAP_ADMIN=True`（`:124-125`）、默认管理员/演示口令（`:126-129`）、`CORS_ORIGINS` 为空或 `*`（`:130-132`） |
| S8 | 生产环境不写演示数据、不自动创建管理员 | `app/services/seed_service.py:108`、`:136-142`、`:208` | **PASS** | `if not AUTO_BOOTSTRAP_ADMIN or is_production: return`（`:108`）；`if is_production: raise RuntimeError("正式环境禁止创建演示账号…")`（`:136-138`）；演示数据仅在 `DEMO_MODE and not is_production` 时写入（`:208`） |
| S9 | CORS：`Access-Control-Allow-Origin: *` 不得与 credentials 同用 | `app/main.py:389-399` | **PASS** | `_allow_credentials = "*" not in cors_origins`（`main.py:391`），通配符时关闭凭据（`:395`） |
| S10 | 生产环境关闭 `/docs`、`/redoc`、`/openapi.json` | `app/main.py:129-152` | **PASS** | `_docs_enabled = not settings.is_production`（`main.py:130-134`），三个 URL 按开关置 `None`（`:150-152`） |
| S11 | 敏感个人信息授权撤回后停止处理照片；跨模块账号注销清除 AI 数据 | `app/integration/ai_access.py:64-95`、`:148-150`、`app/integration/account_purge.py:35-90` | **PASS**（含 1 处设计取舍） | 撤回后非 GET/HEAD/OPTIONS 且路径以 `/api/v1/analyses` 开头 → 403 `SENSITIVE_CONSENT_REVOKED`（`ai_access.py:89-95`、`:149-150`）；注销清除 `AnalysisLink`/`Analysis`/照片文件/`RefreshToken`（`account_purge.py:48-82`）。**取舍**：`sensitive_consent_revoked` 在表不可用/查询异常时**放行**并记日志（`ai_access.py:83-86`），属「可用性优先」的历史契约兼容，登记为 P3-4 |

### 1.1 phase11 描述的健壮性修复（非安全，仅确认未回退）

| 主题 | 位置 | 结论 |
|---|---|---|
| 运行锁 TTL 180s + 30s 心跳续期 | `app/engine.py:43-45`、`:99-107` | PASS（常量与调度入口取锁均在） |
| 启动恢复单实例选举 + 跳过被持有锁的任务 | `app/engine.py:519-527` | PASS |
| 数据库连接/语句超时（避免半死拖垮） | `app/db.py:30-33`、`app/core/database.py`、`app/user_center/db.py` | PASS |
| 健康探针有界超时（DB 5s / Redis 2s） | `app/main.py:229-246` | PASS |
| Redis 连接/读写超时 + 探针 1.5s 硬上限 | `app/core/redis_client.py`、`app/core/rate_limit.py:49` | PASS |
| 网关预算在每次 HTTP 尝试前检查 | `app/ai/gateway.py:558-559` | PASS |
| 失败尝试也计入调用次数（只对真实用量计费） | `app/ai/gateway.py:431-436` | PASS |
| 共享 `AsyncClient` 并发首调只创建一次 | `app/ai/gateway.py:405-411` | PASS |
| 模型默认版本重启后回灌 | `app/registry.py:60-67` | PASS |
| OPC 12 项完整度下推 SQL / 管理台 count 合并 | `app/ops/insights.py`、`app/services/admin_service.py` | PASS（性能项，无安全影响） |
| 验证码库存原子扣减 | `app/user_center/auth_service.py` | PASS |

---

## 2. 上传安全

| 检查项 | 结论 | 证据 |
|---|---|---|
| 文件体积上限 | PASS | `app/domain/quality.py:77-82`：`len(raw) > settings.max_photo_bytes` → 413 `PHOTO_TOO_LARGE`；默认 10MB（`app/config.py:141`） |
| 声明 Content-Type 白名单 | PASS | `quality.py:83-88`：仅 `image/jpeg|png|webp`（`quality.py:21`），否则 415 `PHOTO_TYPE_UNSUPPORTED` |
| **真实格式**校验（不信任扩展名/头） | PASS | `quality.py:92-95`：`Image.open` 后判断 `probe.format in {"JPEG","PNG","WEBP"}`（`quality.py:20`），否则 422 `PHOTO_DECODE_FAILED` |
| 解压炸弹 / 像素上限 | PASS | `Image.MAX_IMAGE_PIXELS = settings.max_photo_pixels`（`:90`，默认 4000 万，`config.py:143`）；显式 `width*height > max_photo_pixels` 再拒一次（`:97-98`）；捕获 `Image.DecompressionBombError`（`:112`） |
| 重编码去元数据（EXIF/GPS） | PASS | `quality.py:100-109` → `_to_srgb_bytes` 统一 `JPEG quality=92` 重新保存（`:67-70`），落盘 `content_type` 固定 `image/jpeg`（`analysis_service.py:157`） |
| 路径穿越（文件名） | PASS | 落盘路径由服务端生成 `{analysis_id}/{photo_id}.jpg`（`analysis_service.py:137`、`storage.py:24-29`）；原始名仅保留 basename 且截断 180（`analysis_service.py:139`）。**实跑**：上传 `../../../../etc/passwd.jpg` 后 `original_name` 不含 `..`/`/`/`\` |
| 路径穿越（存储层二次防御） | PASS | `storage.py:18-22` `_safe_path` 做 `resolve()` + 父目录包含判断，越界抛 `ValueError` |
| 数量上限 | PASS | `analysis_service.py:126-131`、`:155-159`：`max_photos` 默认 6（`config.py:138`） |
| 上传鉴权 | PASS | 走 `unified_ai_guard`（`app/api/router.py:45`）+ 归属校验；S1 实跑已覆盖 |

**残余**：无独立 antivirus/内容检测，但「解码-重编码」已消除可执行载荷与元数据，风险可接受（P3-5 备案）。

---

## 3. 限流键与绕过面

| 检查项 | 结论 | 说明 |
|---|---|---|
| XFF 头部伪造绕过 | PASS | `TRUSTED_PROXY_HOPS` 默认 0，完全不读 XFF（`rate_limit.py:22-30`、`config.py:70`） |
| 多级代理时取值方向 | PASS | 从右向左数第 `hops` 段（`rate_limit.py:28-29`），避免取到攻击者可控的最左段 |
| 限流键隔离 | PASS | `hairbee:rl:{scope}:{ip}`（`:37`），scope 区分 register/login/admin_login |
| 固定窗口边界 | 可接受 | incr + 首次 expire（`:42-46`）；窗口边界处最多允许 2×limit（标准固定窗口特性），未构成实质绕过 |
| Redis 故障降级 | 可接受（已显式设计） | 1.5s `wait_for` 超时后放行并 `logger.warning`（`:49`、`:60-61`）——可用性优先，符合注释声明 |
| **`/auth/demo` 无限流** | **FAIL（P2）** | `app/api/v1/endpoints/auth.py:58-61` 未调用 `enforce_rate_limit`；`login_demo`（`auth_service.py:222-241`）每次签发一对新令牌并写审计。攻击者可无限次获取有效 demo 令牌（DEMO_MODE 开启时） |
| **手机号验证码端点无 IP 级限流** | **FAIL（P2）** | `/user-center/phone/send-code`（`router.py:84-90`）与 `/phone/bind`（`:93-99`）无 `enforce_rate_limit`；保护仅来自业务侧：重发间隔 `sms_resend_seconds`（`profile_service.py:64-71`）、验证码尝试上限 `sms_max_attempts`（`:131-139`）。同 IP 大量账号轮换仍可轰炸短信通道 |
| **推荐/知识库无速率限制** | **FAIL（P3）** | `/api/v1/recommendations`、`/knowledge/search` 无 `enforce_rate_limit`（`grep` 全仓仅 auth/admin/注册 4 处调用）。已登录用户可高频触发向量检索；合并 A/B 后 advisor（B 承诺 10/min/IP）须并入统一限流组件 |

---

## 4. 日志泄露

| 检查项 | 结论 | 证据 |
|---|---|---|
| 密钥/令牌脱敏 | PASS | `app/core/logging.py:16-18` `_SECRET_RE` 覆盖 `bearer <token>`、`sk-<8+>`、`password|passwd|secret|token|api_key=<value>`；`:45` 应用于全部消息 |
| 手机号/邮箱脱敏 | PASS | `_PHONE_RE` 中间四位打码（`:14,24`）；`_EMAIL_RE` 保留首字符（`:15,47`）。**实跑**：`/api/v1/ai/status` 在 `DEEPSEEK_API_KEY=sk-...` 下响应体不含 `sk-`/密钥片段 |
| 异常栈脱敏 | PASS | `JsonFormatter.format` 对 `formatException` 再跑 `mask_text`（`:64-65`） |
| 访问日志字段 | PASS | 只记 `method/path/status/duration_ms/client_ip`（`middleware.py:29-42`），**不记** query string、请求体、响应体 |
| 照片 base64 入日志 | PASS | 全仓 `logger.*` 无 `photo`/`b64`/`data_url` 参数（`data_url` 仅在 `storage.py:46` 生成响应内容，未落日志） |
| httpx/SQL 明细 | PASS | `logging.getLogger("httpx").setLevel(WARNING)`（`logging.py:90`）；`sqlalchemy.engine` 处理（`:86-89`） |
| **`X-Request-ID` 未校验即回显** | **FAIL（P3）** | `middleware.py:19` 直接取请求头；`main.py:161` 同；长度无上限、内容不校验。**实跑**：`X-Request-ID: a*5000` → 响应头回显 5000 字符；含 `\r\n` 的值也被回显（Starlette 会过滤 CR/LF，未形成响应拆分，但值会进 `request_id` 字段随日志落盘）。建议限长 64 并限定 `[A-Za-z0-9._-]` |

---

## 5. 是否存在路径伪造 AI 输出

| 检查路径 | 结论 | 证据 |
|---|---|---|
| 无模型密钥启动分析 | **PASS（实测）** | 密钥全空时：`POST /start` → 202 且 `state=blocked_config`、`error_code=MODEL_NOT_CONFIGURED`、`missing_services=['text','vision']`、`error_message="AI 模型服务待接入：text、vision；未调用任何模型"`；随后 `GET /report` → 409 `REPORT_NOT_READY`（**未产出任何报告内容**）。实现：`analysis_service.py:302`、`:317-323` |
| 知识检索降级 | PASS | `app/ai/knowledge.py:4-5` 明确「Embedding 未配置或失败时降级为本地关键词检索（mode=lexical_fallback），不伪造语义向量结果」；`RetrievalResult.degraded`/`fallback_reason` 字段（`:122-123`）对外标注 |
| 报告指标投影（第六阶段 `derive_metrics`） | **PASS（带条件）** | 规则推导而非模型输出（`report_bridge.py:70-115`），缺失字段写入 `assumptions`（`:74-100`）；报告接口回传 `projection.formula="deterministic-projection/v1"` + `assumptions`（`analysis_router.py:184`）。**但**：仅「分析报告接口」带标注，`uc_reports` 表本身无 `projection` 列（`report_bridge.py:226-243` 只写 `source="ai_analysis"`），个人中心读到的 `metrics` 没有任何「非模型结论」标识 → **P2-3** |
| AI 顾问（待合并） | PENDING | B 尚未合并；契约要求「未配置密钥时走规则降级并在 reply 中带 `disclaimer:true`」（INTERFACE_FREEZE §2.2-1）。已写契约测试 `test_advisor_messages_contract`，合并后自动生效 |

---

## 6. 越权（IDOR）抽查

| 资源 | 结论 | 证据 |
|---|---|---|
| `GET /user-center/reports/{id}` | PASS | `content_service._owned_report` 同时过滤 `UCReport.id` 与 `UCReport.user_id`（`content_service.py:109-113`），不匹配 → 404 `REPORT_NOT_FOUND` |
| `GET /user-center/reports/compare` | PASS | 两侧均走 `_owned_report`（`content_service.py:145-146`） |
| `GET /user-center/hair-trends` | PASS | `where(UCReport.user_id == user_id)`（`content_service.py:206-212`） |
| `DELETE /user-center/favorites/{id}` | PASS | `where(UCFavorite.id == favorite_id, UCFavorite.user_id == user_id)`（`content_service.py:70-74`）→ 404 |
| `/api/v1/analyses/{id}`（含照片/报告/事件/日志） | PASS（实测） | `unified_ai_guard` → `_owned_or_404`（`ai_access.py:164`、`analysis_router.py:59-70`）。实跑：他人访问 404 |
| `/api/v1/analyses/{id}/photos/{pid}/file` | PASS | 归属由路由级守卫覆盖（同一前缀）；照片查询额外带 `analysis_id`（`app/api/router.py:190-194`） |
| `/api/v1/recommendations/{id}` | PASS | 登录后 `data.user_key != uid` → `RECO_RECOMMENDATION_NOT_FOUND`（`app/recommendation/api.py:145-147`） |
| `/api/v1/ops/*` | PASS | 全部端点 `Depends(get_current_admin)`（`app/ops/router.py:153+`），`get_current_admin` 校验 Bearer/JWT `utype=admin`/账号 active（`app/api/deps.py:52-66`） |
| `/api/v1/admin/recommendation/*` | PASS | 路由级 `Depends(deps.require_admin)`（`app/recommendation/api.py:295-300`），未配 `RECO_ADMIN_TOKEN` 时 fail-closed 503（`deps.py:66-71`） |
| `/api/v1/auth/me` | PASS | 走桥接后的 `require_auth`（`auth_bridge.py:248-250`）；返回 DTO 含 `phone_masked`，无明文手机号/口令散列（实跑断言于 `test_auth_me_bridge_shape`） |
| 报告投影的派生数据删除 | **FAIL（P3）** | phase8 实测：删除 `uc_reports` 后，第三阶段 `reports` 表仍有对应行（`docs/phase8/e2e-failed-items.md` 第 5 项）。注销路径已联动（`account_purge.py`），但「单条报告删除」未级联 |

---

## 7. 待合并后复核项（A/B/D 交付后必须补验）

| 编号 | 复核项 | 关注点 | 状态 |
|---|---|---|---|
| R1 | **advisor 限流** | B 承诺 10/min/IP；须确认使用统一 `enforce_rate_limit`（而非自建计数器），且 `scope` 不与登录共享；匿名与登录用户是否分桶 | PENDING（`test_advisor_messages_contract` 已就绪） |
| R2 | **`/home/overview` 权限** | 契约标「Bearer 可选」。必须确认：未登录时**不返回任何他人数据**；登录时所有聚合数据（报告/打卡/收藏/券/蜜豆）均以 `ctx.user.id` 为过滤条件，不得信任任何请求侧 `user_id` | PENDING（`test_home_overview_contract` 已就绪） |
| R3 | **`/questionnaire` 公开面** | 8 题问卷为静态配置，公开可接受；须确认不含内部权重/阈值等评分参数（仅 `id/eyebrow/title/description/options`） | PENDING（`test_questionnaire_contract` 已就绪） |
| R4 | **kb 统一后的来源标注** | D 改检索路径后：① `reco_kb_*` 仅取 `published`；② 引用输出带 `evidence`（文档 id + 标题）；③ **必须保留**内嵌 10 篇降级分支（INTERFACE_FREEZE §2.3）；④ 降级时须对外标注 `degraded=true`，不得把内嵌内容说成 kb 命中 | PENDING（`test_knowledge_search_evidence_contract` 已就绪） |
| R5 | **advisor 是否伪造模型输出** | 有 `DEEPSEEK_API_KEY` 时须真实调用并记入 `ai_calls`；无密钥时 `disclaimer:true`。须验证「网关失败」不会静默变成一条看似真实模型回复的规则文本 | PENDING |
| R6 | **A 的 `web_overview.py` 内部调用** | 若以「内部 HTTP 调用」方式聚合，须确认不经过外网、不携带用户 token 到日志、不复用管理员令牌 | PENDING |
| R7 | **统一入口挂载顺序** | 主控合并时若 `main.py` 由多点修改，须确认 `unified_ai_guard` 仍在 `ai_router` 之前、`reco_require_identity`/`ai_require_auth` 置位块未被覆盖 | PENDING |

---

## 8. 结论

- **S1~S11（F 重建）全部在 HEAD 真实生效**，无一项属于「文档写了但代码没做」；关键的匿名旁路（S1/S3）已用实跑断言锁定。
- 上传链路（类型/体积/像素/重编码/路径）无实质缺陷。
- 限流存在 2 处 P2 级缺口：`/auth/demo` 完全无限流；手机号验证码端点缺 IP 级限流。
- 日志脱敏机制完整，唯一问题是 `X-Request-ID` 未校验即回显并落日志（P3）。
- 「不伪造 AI 输出」在无密钥路径上**实测成立**；唯一表述风险是 `uc_reports` 中的规则投影缺少对外标注（P2）。
- IDOR 抽查 10 个资源全部通过；唯一越权相关问题是「单条报告删除不级联派生报告」（P3）。

详细问题清单（编号/等级/复现/责任方/状态）见 `docs/round2/F_REPORT.md`。
