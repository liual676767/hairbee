# Agent B 交付报告 —— AI 顾问对话端点（真实 LLM + 规则降级）

- 分支：`feature/B-advisor-ai`（worktree `D:\hairbee-wt\B`，基线 `25cf367`）
- 契约依据：`docs/round2/INTERFACE_FREEZE.md` §2.2-1、`docs/round2/AGENT_B_BRIEF.md`
- 结论：契约两个端点全部实现；真实模型链路用本地 OpenAI 兼容桩验证（不连外网）；
  规则降级、限流、会话历史、可选 Bearer、SPA 挂载顺序均有测试覆盖。
  `tests/ai` 基线 **57 passed 不回退**；新增 `tests/round2` **35 passed**。

---

## 1. 交付物与提交清单

### 1.1 变更文件（均为新增，未修改任何共享文件）

| 文件 | 行数 | 说明 |
|---|---:|---|
| `services/api/app/ai/advisor_rules.py` | 607 | 规则降级引擎（移植前端 11+ 类意图分类） |
| `services/api/app/ai/advisor.py` | 313 | 生成逻辑：真实网关优先、结构化校验、白名单收敛、失败降级 |
| `services/api/app/ai/prompts/advisor.md` | 35 | AdvisorAgent v1.0.0 系统提示词（域约束 + 输出 schema） |
| `services/api/app/integration/advisor_router.py` | 466 | 两个端点、限流、会话历史、可选 Bearer、`register(app)` |
| `services/api/tests/round2/__init__.py` | 1 | 测试包标记 |
| `services/api/tests/round2/test_advisor.py` | 619 | 35 个用例（含参数化） |

未触碰：`app/main.py`、`app/api/v1/**`、`pytest.ini`、`requirements*`、`docs/UNIFIED_API.md`、
`docs/REMAINING_TASKS.md`、既有 `tests/**`、`apps/**`。本分支代码改动均为**纯新增**（6 个新文件，无删改行）；
另加本报告 `docs/round2/B_REPORT.md`。

### 1.2 Commit 列表（`git log --oneline 25cf367..HEAD`）

```
037ed06 docs(b): 补充顾问路由模块说明（每日配额、消息增补字段与挂载顺序）
1fc090c docs(b): 补充顾问 Redis 桥的复用说明
0bb9f24 feat(b): 预算意图按价格从轻到重挑选白名单商品（补充规则路径白名单用例）
e2272b3 feat(b): 顾问输出容忍无害多余键（记录告警，不再浪费一次修复重试）
4be7b62 fix(b): register 只在根级 SPA catch-all 前插入，避免子路径挂载被误判
a24c1b2 test(b): 补充真实第一阶段令牌桥接用例（不 monkeypatch，验证 users 表身份解析）
e28057b feat(b): 顾问真实调用每日配额护栏（单会话 200 次/24h，超限降级规则回复）
e7b1fd8 feat(b): advisor 请求体容忍前端额外字段（契约只约束 text）
d688d33 feat(b): 顾问端点复用第一阶段 client_ip，并保证 SPA catch-all 之后的挂载顺序鲁棒性
8a5ceae test(b): 新增 tests/round2/test_advisor.py（30 用例：空文本/限流/stub 真实链路/降级/历史/Bearer）
8ef84ea feat(b): 实现 /api/v1/advisor/messages 端点（可选 Bearer、限流 10/min/IP、Redis 会话历史、register 挂载点）
f47e66f feat(b): 顾问真实模型链路（AdvisorAgent 提示词/结构化输出校验/白名单收敛/失败降级）
63014a2 feat(b): 新增顾问规则降级引擎（移植前端 11 类意图分类，回复强制 disclaimer 标记）
```

---

## 2. 实现说明

### 2.1 分层

```
HTTP 层  app/integration/advisor_router.py
         ├─ AdvisorMessageIn（text 可空，显式校验 → 400）
         ├─ _optional_identity：可选 Bearer → 第一阶段 auth_bridge 解析 user_id，失败按匿名
         ├─ 限流：Redis 固定窗口，键 {prefix}:rl:advisor:{ip}，10 次/60s
         ├─ 会话：Redis JSON 列表，advisor:user:{uid} TTL 24h / advisor:anon:{sid|ip} TTL 30min
         └─ register(app)：include_router + 插到 SPA catch-all 之前（幂等）
生成层  app/ai/advisor.py
         ├─ build_reply(text, history, gateway, available_products, user_id) —— 纯函数语义
         ├─ build_model_messages：系统提示词 + 最近 8 轮历史 + JSON 白名单输入
         ├─ AdvisorOutput（Pydantic v2）：text 20–2000、productIds≤3、ingredientIds≤5、suggestions≤3
         └─ finalise_model_output：商品/成分/链接白名单收敛（输出侧强约束，不靠提示词自觉）
规则层  app/ai/advisor_rules.py
         ├─ classify_intent：与 apps/web/src/domain/advisor.ts 相同的判定顺序
         └─ build_rule_reply：20 个意图分支（19 类意图 + default），正文末尾追加 RULE_NOTICE，disclaimer=True
```

`build_reply` 不读写 Redis、不查库（任务书要求），路由层负责会话与配额；生成层只关心「这一轮说什么」。

### 2.2 POST 处理时序

1. 解析 body（`extra="ignore"`）；`text` 去空白后为空 → 400（双形态信封，`details.reason=empty_text`）；
   超 1000 字 → 400（`reason=too_long`）。
2. `_client_ip`（复用第一阶段 `app/core/rate_limit.py#client_ip`，尊重 `TRUSTED_PROXY_HOPS`）
   → 固定窗口计数；超限 → 429（`Retry-After` 头 + `details.retry_after`）。
3. 读会话历史（最近 20 条）。
4. 若网关可用 → 单会话每日配额计数；超 200 次/24h 则本轮 `gateway=None`（降级，不 5xx）。
5. `build_reply`：真实调用成功 → 返回模型正文（无 disclaimer）；任何异常 → 规则回复（带 disclaimer）。
6. 用户消息与助手消息一并写回历史（截断到最近 20 条），返回 `{"reply": ChatMessage}`。

### 2.3 规则引擎

- 意图顺序严格照抄前端 `buildAdvisorReply`：成分 → 打卡 → 推荐理由 → 出油 → 头屑 → 敏感 → 染烫受损 →
  细软塌 → 历史趋势 → 见效周期 → 阶段 → 计划 → 用法 → 对比 → 预算 → 报告 → 洗头时段 → 频率 → 问候 → 兜底。
  保真带来的已知细节：「预算 90 以内怎么选」会先命中「怎么选」而归入 `usage`，测试里用纯预算句式断言。
- 成分速查 15 项（`INGREDIENTS`），与 Web 端 `apps/web/src/data/ingredients.ts` 的公开条目同 ID。
- 商品只从调用方传入的 `available_products` 里挑（`pick_products`），白名单为空 → `productIds=[]`，
  绝不编造商品；预算意图额外做 `max_price=90` + 价格升序。
- 所有规则回复：正文末尾追加
  `（本次为内置规则建议，未调用在线大模型；模型接入后可以得到更贴合你情况的回答。）`，且 `disclaimer: true`。

### 2.4 真实模型链路

- 网关来自 `app.state.runtime.gateway`（第三阶段装配）；未启用 AI 模块时 `runtime` 不存在 → 直接规则路径。
- 可用性探测 `gateway.is_available("text")`：未配置 `DEEPSEEK_API_KEY` 时**一次调用都不发**，
  测试断言 `ai_calls` 为空（禁止伪造调用记录）。
- 调用 `gateway.complete_text_json(messages, AdvisorOutput.model_validate, CallContext(agent="AdvisorAgent", step="advisor_reply"))`，
  复用网关既有的 JSON 解析 + 修复重试（`validation_max_retries`，测试配置为 1 → 最多 2 次请求）。
- 模型日志：成功/失败/非法输出均由 AIGateway 落 `ai_calls`（`analysis_id` 为空），
  model 取配置的真实值（`deepseek-flash`），没有任何硬编码假 model_id。
- 白名单收敛在输出侧：`productIds` 只保留 `available_products` 内 ID；`ingredientIds` 只保留 15 个已知成分；
  `link.to` 只允许 `/checkin`、`/history`、`/products`、`/ingredients`、`/report`。越界项丢弃并记 warning。
- 未知键（如模型多返回 `disclaimer`/`model`）按 `extra="ignore"` 丢弃 + 告警，不为无害增量浪费一次修复重试。

### 2.5 会话历史

| 身份 | Redis 键（相对，实际带 `{prefix}:`） | TTL |
|---|---|---|
| 合法 Bearer | `advisor:user:{user_id}` | 24h |
| 匿名 + `X-Advisor-Session`（8–64 位 `[A-Za-z0-9_-]`） | `advisor:anon:{session_id}` | 30min |
| 匿名无头 / 头不合法 | `advisor:anon:ip:{ip}` | 30min |

- 值为 JSON 列表，写入时截断到最近 20 条；读写均包在 `asyncio.wait_for(run_in_threadpool(...), 1.5s)`。
- Redis 不可用：历史读写失败只丢历史（告警），限流与配额 fail-open，对话本身不受影响。

### 2.6 `register(app)` 与 SPA 顺序

`app/main.py` 末尾按 `_mount_spa` 注册 `GET /{full_path:path}`。若主控在 `create_app()` 之后调用
`register(app)`，朴素 `include_router` 会让 catch-all 先匹配，GET 端点被 SPA 遮蔽。处理方式：

1. `include_router(router)` 拿到新增路由；
2. 找**根级** catch-all（只认 `/{full_path:path}`、`/{path:path}`，不把 `/user-center/{full_path:path}` 当插入点）；
3. 把顾问路由整体插到它之前；没有 catch-all 时追加到末尾；
4. 设 `app.state._advisor_router_mounted` 并做多路幂等检查
   （FastAPI 0.168.4 的 `include_router` 会包成 `_IncludedRouter`，路由对象没有 `.path`，因此幂等检查同时匹配
   `state` 标记、具体 path、`original_router is router`）。

因此主控**无需关心挂载时机**，`register(app)` 放在 `create_app()` 返回之后即可。

---

## 3. 契约对齐（§2.2-1 逐项）

| 契约项 | 实现 | 证据 |
|---|---|---|
| `GET /api/v1/advisor/messages` → `{messages, suggestions}` | 返回最近 20 条 + 4 条默认建议 | `test_get_messages_returns_default_suggestions_for_anonymous` |
| 默认建议文案 4 条固定 | `ADVISOR_SUGGESTIONS` 与前端 `advisorSuggestions` 完全一致 | 同上 + `test_rule_intent_classification` 前置断言 |
| `POST` body `{"text": str}` → `{"reply": {…}}` | 实现 | `test_real_llm_path_through_gateway_and_stub` |
| 空文本 → 400 | 400 + 双形态信封（`code=42200` / `error.code=VALIDATION_ERROR`） | 4 组参数化用例（`""`、纯空白、缺字段、`null`） |
| 限流 10/min/IP → 429 | Redis 固定窗口，独立桶 `rl:advisor:{ip}` | `test_post_rate_limited_after_ten_requests_per_minute`（第 11 次 429，`Retry-After` 1–60） |
| ChatMessage 形状：`role/text/productIds?/ingredientIds?/suggestions?/disclaimer?/link?` | 全部输出；assistant 才带可选字段 | 各用例均断言字段形态 |
| 会话历史：不建新表，Redis JSON list 最近 20 条 | `advisor:user:*` TTL 24h、`advisor:anon:*` TTL 30min、`X-Advisor-Session` | `test_history_rounds_are_persisted_and_capped_at_twenty`（11 轮 → 20 条，TTL 1700–1800s）、`test_valid_bearer_binds_history_to_user`（TTL 24h） |
| 匿名可用 + 可选 Bearer | 无凭证/坏凭证均按匿名，不 401 | `test_invalid_bearer_is_treated_as_anonymous`、`test_valid_bearer_uses_real_foundation_token_and_users_table` |
| 真实 LLM 优先，系统提示词限定洗护域 | `prompts/advisor.md` v1.0.0 | stub 断言 system prompt 含「只谈头发」，`model=deepseek-flash`，`Bearer test-text-key` |
| 解析失败自动重试一次，再失败降级 | 网关 `validation_max_retries=1` → 2 次请求后降级 | `test_invalid_model_output_retries_once_then_degrades`（修复提示含「未通过结构化校验」，`ai_calls` 两条 `invalid_output`） |
| 规则降级带 `disclaimer: true`，不冒充模型 | 20 个意图分支全部追加 `RULE_NOTICE` + `disclaimer=true` | `test_rule_reply_never_pretends_to_be_model_output`、`test_unconfigured_model_uses_rule_reply_without_fake_calls` |
| 绝不用固定文本冒充 AI、不硬编码假 model_id | 未配置时 `ai_calls` 为空；真实调用 model 来自配置 | 同上 + `test_real_llm_path…` 断言 `ai_calls[-1]["model"] == "deepseek-flash"` |
| `def register(app)` 挂载点，不改 main.py | 提供且幂等 | `test_register_beats_spa_catchall_when_mounted_after_it` |
| 每次真实调用记 `ai_calls` | `agent=AdvisorAgent`、`step=advisor_reply`、`modality=text`、无 `analysis_id` | `test_real_llm_path…` 断言 |

### 3.1 契约之外的增补（不破坏契约，供主控确认）

| 增补 | 位置 | 理由 |
|---|---|---|
| 请求体可选 `available_products`（≤12 条） | POST body | 任务书明确「商品白名单由调用方传入，后端不查库」；不传时行为与契约完全一致 |
| 每条消息附 `id` / `createdAt` | 响应 | Web 端 `ChatMessage` 类型这两个字段必填，服务端补齐后前端无需合成；只读调用方无感 |
| 请求头 `X-Advisor-Session` | 匿名会话 | 任务书指定；不传时按 IP 兜底 |
| 单会话每日真实调用配额 200 次/24h | 内部 | 「预算超限降级」的落地方式：超限后继续对话，只是改为规则回复，不返回 5xx |
| 未知请求体字段容忍 | `extra="ignore"` | 契约只约束 `text`；前端/小程序附带的上下文字段不应把整轮对话打成 422 |

---

## 4. 测试

### 4.1 命令与真实输出

工作目录：`D:\hairbee-wt\B\services\api`，解释器：`D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe`。

**A. AI 回归基线（不得回退，要求 57）**

```bash
TEST_DATABASE_URL="postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_b_test" \
TEST_REDIS_URL="redis://127.0.0.1:56379/4" \
"D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe" -m pytest tests/ai -q
```

真实输出：

```
57 passed, 1 warning in 53.67s
warning: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
```

**B. 本轮新增测试**

```bash
TEST_DATABASE_URL="postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_b_test" \
TEST_REDIS_URL="redis://127.0.0.1:56379/4" \
"D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe" -m pytest tests/round2 -q
```

真实输出：

```
35 passed, 1 warning in 6.79s
```

> 注意：`tests/ai` 与 `tests/round2` 必须**分两次** pytest 调用（两个目录下有同名 `conftest`，同进程收集会 ImportError；
> `test_advisor.py` 已刻意做成不依赖 conftest 的自包含模块，但仍不要合并到一次调用）。

### 4.2 用例清单（35 条 = 19 个用例函数，其中 2 个参数化展开为 4 + 14 条）

| 组 | 用例 | 关键断言 |
|---|---|---|
| GET | `test_get_messages_returns_default_suggestions_for_anonymous` | 200，`messages=[]`，建议与契约完全一致 |
| 空文本 400 | `test_post_empty_text_returns_400_with_dual_envelope`（4 组） | 400、`code=42200`、`error.code=VALIDATION_ERROR`、`details.field=text` |
| 长度 | `test_post_too_long_text_returns_400` | 1001 字 → 400、`reason=too_long` |
| 宽容 | `test_post_tolerates_extra_body_fields` | `sessionId`/`reportId` 等多余键不报 422 |
| 限流 | `test_post_rate_limited_after_ten_requests_per_minute` | 前 10 次 200，第 11 次 429；`Retry-After`、桶 TTL ≤60 |
| 真实链路 | `test_real_llm_path_through_gateway_and_stub` | 原样返回模型正文；越界商品/成分/链接被丢弃；`ai_calls` 落库；prompt 含域约束 |
| 修复重试 | `test_invalid_model_output_retries_once_then_degrades` | 2 次请求 → 降级；`ai_calls` 两条 `invalid_output` |
| 上游失败 | `test_upstream_failure_degrades_to_rule_reply` | 500 → 规则回复 + 失败调用日志 |
| 未配置 | `test_unconfigured_model_uses_rule_reply_without_fake_calls` | 规则回复；`ai_calls == []`（禁止伪造） |
| 历史 | `test_history_rounds_are_persisted_and_capped_at_twenty` | 11 轮 → 20 条；角色交替；TTL 30min |
| 匿名键 | `test_anonymous_without_session_header_falls_back_to_ip_key` | 无头 → `advisor:anon:ip:{ip}`；非法头被忽略 |
| Bearer 绑定 | `test_valid_bearer_binds_history_to_user` | 换 session 头仍共享 user 历史；匿名读不到 |
| 坏凭证 | `test_invalid_bearer_is_treated_as_anonymous` | 200 且按匿名继续 |
| 真实令牌 | `test_valid_bearer_uses_real_foundation_token_and_users_table` | 真实 JWT + 真实 `users` 表 → user 键 TTL 24h（不 monkeypatch） |
| 意图分类 | `test_rule_intent_classification`（14 组） | 14 类文本 → 预期意图 |
| 诚实性 | `test_rule_reply_never_pretends_to_be_model_output` | 4 类回复均 `disclaimer=true`、含 RULE_NOTICE、无商品 ID |
| 白名单 | `test_rule_reply_only_cites_products_from_caller_whitelist` | 规则路径只引用白名单；预算意图选 ≤90 元商品 |
| 挂载顺序 | `test_register_beats_spa_catchall_when_mounted_after_it` | catch-all 先注册时 GET 仍命中端点；静态资源仍归 SPA |
| 每日配额 | `test_daily_model_quota_exceeded_degrades_to_rule_reply` | 配额=2 时前 2 次真实、第 3 次降级，桩请求数恒为 2 |

隔离：数据库 `hairbee_b_test`（module fixture 内断言库名以 `_test` 结尾才运行），Redis `127.0.0.1:56379/4`，
key 前缀 `hairbee-b-r2`；每个用例前只删本前缀 key 与 `DELETE FROM ai_calls`（表不存在时跳过），不 TRUNCATE 其他表。

### 4.3 手动冒烟（真实响应样例）

用 `create_app(settings)` 装配 AI 模块 + `register(app)`，以 TestClient 跑通（截取实际输出）：

```
GET /api/v1/advisor/messages
200 {"messages": [], "suggestions": ["为什么给我推荐这款？", "头皮出油快怎么办？", "洗头频率要调整吗？", "帮我安排这周的洗护"]}

POST /api/v1/advisor/messages {"text": "   "}
400 {"code": 42200, "message": "和小蜜说点什么吧", "data": null, "request_id": "67289659…",
     "error": {"code": "VALIDATION_ERROR", "message": "和小蜜说点什么吧",
               "details": {"field": "text", "reason": "empty_text"}, "request_id": "67289659…"}}

POST /api/v1/advisor/messages {"text": "头皮出油快怎么办？"}   # 未配置 DEEPSEEK_API_KEY
200 reply.disclaimer=true, productIds=[], ingredientIds=["pca-zinc","amino-acid"]
    text 以「头皮出油快，不等于要洗得更狠…」开头，结尾为 RULE_NOTICE

第 11 次 POST（同一 IP、60s 窗口内）
429 Retry-After: 60
    {"code": 42900, "error": {"code": "RATE_LIMITED", "details": {"retry_after": 60, "limit_per_minute": 10}}}
    # 实际序列：REQ 1/2 → 200；REQ 11/12 → 429，Retry-After=60

GET /api/v1/advisor/messages（同一匿名会话头，11 轮后）
200 messages=20，roles 为 user/assistant 交替
```

统一入口兼容性（不修改 main.py，仅在脚本里手动 `register`）：

| 装配方式 | OpenAPI 路径数 | advisor 路径 | GET/POST |
|---|---:|---|---|
| `create_app(settings, modules=["ai","foundation"])` | 54 | `/api/v1/advisor/messages` | 200 / 200 |
| `create_app()`（全部模块：foundation, ai, recommendation, user_center） | 133 | `/api/v1/advisor/messages` | 200 / 200 |

> 冒烟时 worktree 内前端 `dist` 未构建，`_mount_spa` 直接返回，因此不存在真实 catch-all；
> SPA 遮蔽风险由 `test_register_beats_spa_catchall_when_mounted_after_it` 在测试内自建 catch-all 覆盖。

---

## 5. 关键判断依据（「诚实优先」+ 冻结契约，未再向主控提问）

1. **空文本为什么是 400 而不是 Pydantic 的 422**：契约 §2.2-1 明文「空文本 400」，且限流也是 429 不是 422；
   因此 `text` 声明可空、在处理器内显式判空，并用 `merged_error` 同时给出数值码与字符串码两套字段，
   与统一入口/单模块入口的错误观感一致。
2. **无效 Bearer 为什么不 401**：契约要求匿名可用；token 过期后若 401，用户会连匿名咨询都不可用。
   因此坏凭证降级为匿名并记 info 日志（真实令牌用例证明合法凭证能正确绑定 user 键）。
3. **真实模型不可用/失败/输出非法都返回 200 + 规则回复**：咨询是消费级交互，5xx 会让前端整块不可用；
   降级回复始终 `disclaimer=true` + 正文说明未调用在线大模型，符合「绝不冒充」。
4. **未配置密钥时连一次探测调用都不发**：`gateway.is_available("text")` 先判配置，避免产生无意义的
   失败调用记录；测试以 `ai_calls == []` 守住这条线。
5. **不查商品库**：任务书要求白名单由调用方传入。副作用是「为什么推荐这款」在后端规则路径下不点名商品
   （前端 mock 能读本地报告，后端不能）；规则文案因此避免「你的报告显示…」这类后端无法证实的话。
6. **规则文案移植但去掉前端 mock 专属断言**：意图分类与关键词顺序逐条对齐前端，保证同一句话在 mock/remote
   模式下答案方向一致；但涉及「你的报告分数」「你的历史记录」的说法统一移除或改为引导去对应页面，
   因为后端拿不到这些上下文。
7. **未知字段 `extra="ignore"`、未知输出键丢弃**：契约只约束 `text`；前端/小程序可能附带 `sessionId` 等，
   后端模型可能多返回 `disclaimer`。把无害增量打成 422 或触发一次付费修复重试都不划算；
   安全相关的商品/成分/链接仍由 `finalise_model_output` 强收敛。
8. **每日配额 200 次/24h 按会话计**：网关自带的预算守卫以 `analysis_id` 为维度，顾问调用没有 `analysis_id`，
   因此补一层会话维度配额防止单会话刷爆费用；超限只降级不中断，避免把费用问题变成可用性问题。
9. **预算意图价格升序**：白名单可能按匹配度排序，预算类问题应优先给更便宜的选项；新增 `cheapest_first`
   参数而不改其他意图的默认顺序，测试固定该行为。
10. **`register` 自动处理 SPA 顺序**：主控合并时最容易出错的是「在 `create_app()` 之后挂载 → GET 被 catch-all 吃掉」。
    把顺序逻辑放进 `register`，主控无论何时调用都安全；同时保持幂等，防止重复挂载产生两份路由。

---

## 6. 开放问题（需要主控裁决，不阻塞合并）

1. **`available_products` 由谁填**：目前缺省为空，规则回复不点名商品。建议主控在 `/products` 或首页接口
   把候选商品以该字段透传（Web 端已有商品数据）；否则「为什么推荐这款」只能给通用方法论。
2. **`suggestions` vs 前端 `chips`**：契约用 `suggestions`（后端已按契约输出），但 Web `ChatMessage`/`AdvisorReply`
   里叫 `chips`。Agent E 接 remote 时需要在 httpAdapter 做一次字段映射（或在类型层兼容两个键），
   本轮不改契约、也不改前端。
3. **历史 TTL 与「跨设备」**：登录用户历史存 Redis 24h，过期即清空，不落库。若产品要求长期可查，
   需要新表（契约明确「不建新表」，本轮不做）。
4. **限流桶按 IP**：契约规定 10/min/IP。同一出口 IP 的多个用户会共享额度；如需按用户维度，需等契约更新。
5. **`ai_calls` 无 `analysis_id` 的顾问记录**：`tests/ai` 与其他统计（成本报表）是否会把这类行纳入聚合，
   由主控确认；本轮只保证记录本身齐全（agent/step/modality/status/model）。
6. **`X-Advisor-Session` 的生成**：本轮由前端生成并传入（8–64 位 `[A-Za-z0-9_-]`）；若 Agent C/E 未生成，
   匿名历史会退化为按 IP 共享（TTL 30min），功能可用但多用户会串历史。

---

## 7. 留给主控的挂载事项

1. 在统一入口 `services/api/app/main.py` 中（`create_app()` 返回前或返回后均可）：

   ```python
   from app.integration.advisor_router import register as register_advisor
   # app = create_app(...) 之后
   register_advisor(app)
   ```

   `register` 幂等；若在 `create_app` 内部调用（SPA catch-all 之前），同样安全，不会重复插入。
   注意：顾问端点依赖 AI 模块的 `runtime.cache` / `runtime.gateway`；只挂 foundation 模块时应跳过
   （否则历史与限流不生效，仍能返回规则回复）。建议挂载条件：`"ai" in app.state.modules`。

2. 若把顾问端点写进 `docs/UNIFIED_API.md`，请以 `docs/round2/INTERFACE_FREEZE.md` §2.2-1 为准；
   本分支未改共享文档。错误码使用冻结表 `42200 VALIDATION_ERROR` / `42900 RATE_LIMITED`。

3. 合并顺序（按冻结 §8）：D → **B** → A → C → E → F。A 若在 `advisor_router.py` 留有占位实现，
   合并 B 时以本分支文件整体替换（本分支为完整实现，包含 `register`）。

4. 合并后建议的验收命令（在 `services/api/` 下，逐套件分别执行；`<test_db>` 换成主控自己的 `_test` 库，
   本分支验证时用冻结 §4.1 分配给 B 的 `hairbee_b_test`）：

   ```bash
   TEST_DATABASE_URL="postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/<test_db>" \
   TEST_REDIS_URL="redis://127.0.0.1:56379/4" python -m pytest tests/ai -q
   TEST_DATABASE_URL="postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/<test_db>" \
   TEST_REDIS_URL="redis://127.0.0.1:56379/4" python -m pytest tests/round2 -q
   ```

   `tests/round2/test_advisor.py` 默认连 `hairbee_b_test`，可用 `TEST_DATABASE_URL` 覆盖；
   它会在首次运行时 `create_all(checkfirst=True)` 补齐第一阶段基础表（幂等，不改迁移文件）。
   若主控的库已跑过 alembic，这一步无副作用。

5. `tests/round2/test_advisor.py` 与 Agent F 的 `tests/round2/` 测试共存无冲突（文件名不同，
   本文件不依赖 conftest，也不定义 `conftest.py`）。

---

## 8. 复现与清理

- 冒烟脚本使用的 Redis key 前缀为 `hairbee-b-demo`，已全部删除；`hairbee_b_test` 中的测试用户与令牌已清理。
- 断言安全：测试模块在建立应用前检查测试库名以 `_test` 结尾；不会触碰共享库 `hairbee`。
