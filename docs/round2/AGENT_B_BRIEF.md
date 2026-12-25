# Agent B 任务书 —— AI 顾问对话端点（真实 LLM + 规则降级）

## 分支与所有权
- 分支：`feature/B-advisor-ai`（从 HEAD 31d74eb 切出，已存在）
- **只许改**：`services/api/app/integration/advisor_router.py`（你来主笔）、`services/api/app/ai/**`（如需新增 prompt/解析器，不改 gateway 核心语义）、`services/api/tests/round2/**`（新文件）
- **禁止碰**：`app/main.py`、`app/api/v1/**`、`apps/**`、既有测试文件

## 环境
- venv: `services/api/.venv/Scripts/python.exe`
- AI 测试 env：`TEST_DATABASE_URL=postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_test TEST_REDIS_URL=redis://127.0.0.1:6380/15 pytest tests/ai -q`（基线 57 passed，不得回退）
- 本机未配 DEEPSEEK_API_KEY → 你的降级路径是默认验证路径。真实网关路径用 stub：`tests/ai/stub_provider_server.py`（OpenAI 兼容本地测试桩，参考 `scripts/integration_smoke.py` 用法）来写单测。
- 测试库环境变量同上；新测试放 `tests/round2/test_advisor.py`，自建 conftest 勿污染其他套件。

## 任务（冻结契约 §2.2-1）
1. 新建 `services/api/app/integration/advisor_router.py`：
   - `APIRouter(prefix="/api/v1/advisor")`，两个端点：
     - `GET /api/v1/advisor/messages`：Bearer 可选。返回 `{"messages":[]. "suggestions":[...]}`。匿名/无历史 → 空 messages + 4 条默认建议（"为什么给我推荐这款？"/"头皮出油快怎么办？"/"洗头频率要调整吗？"/"帮我安排这周的洗护"）。登录且有历史则返回最近 20 条。
     - `POST /api/v1/advisor/messages` body `{"text": str}`：空文本→400；限流 10/min/IP（Redis 固定窗口，参考 `app/core/rate_limit.py` 現有实现，独立桶，key 前缀 `rl:advisor:`）→429；成功→`{"reply":{...}}`。
   - ChatMessage 形状：`{"role":"user|assistant","text":str,"productIds":[str]?,"ingredientIds":[str]?,"suggestions":[str]?,"disclaimer":bool?,"link":{"label","to"}?}`，对齐 `apps/web/src/services/types.ts#ChatMessage`（只读参考）。
   - 会话历史持久化：**不建新表**。匿名会话用 Redis key `advisor:anon:{ip或uuid}` TTL 30min（POST 请求头可带 `X-Advisor-Session`（uuid，前端生成））；登录用户 key `advisor:user:{user_id}` TTL 24h。历史存 JSON list（最近 20 条）。
2. **真实 LLM 路径**：`app/ai/gateway.py` AIGateway 已注入 app.state（看 main.py how `_runtime`/`app.state.settings` 挂载，AI 模块启用时）。调用文本模型，系统提示词约束：只谈头发/头皮/洗护；商品只允许引用商品库已有 ID（给你 productIds 白名单来自 `reco_products` 查询结果——**但你不查库**，改由调用方传入可选 `available_products` 列表，默认空）。输出要求 JSON：`{"text":..., "productIds":[], "ingredientIds":[], "disclaimer":false}`；用 `parse_json_text`（app/ai/gateway.py 已有）解析，解析失败自动重试一次，再失败→降级。
3. **规则降级路径**（无 key / 调用失败 / 解析失败）：从 `apps/web/src/domain/advisor.ts`（只读参考）移植关键意图分类（出油/头屑/敏感/染烫/频率/预算/为什么推荐/21天计划等7-11类），返回带 `disclaimer:true` 的规则回复。
4. **诚实性**：未配 key 时 `GET /ai/status` 已会如实报告；你的 reply 在降级时必须带 `disclaimer:true`，绝不让规则回复冒充 LLM。
5. 提供 `def register(app)`，把 router include 进去（prefix 挂 /api/v1）——**你自己不改 main.py**，主控合并时统一挂。为了可单测，请把逻辑写成纯函数（`build_reply(text, history, gateway=None) -> dict`）。

## 交付物
- 分支 `feature/B-advisor-ai` 上 commits：`feat(b): ...`
- 实现文件 `app/integration/advisor_router.py` + `tests/round2/test_advisor.py`（≥6 用例：空文本400、限流429、stub-provider真实路径（注入fake gateway or monkeypatch，用 stub_provider_server 太重可 mock AIGateway）、规则降级路径、历史轮次、disclaimer 标记）
- `docs/round2/B_REPORT.md`：实现说明、验证命令与输出、开放问题

## 你不该做的
- 不装新依赖（redis、fastapi、httpx 都有）
- 不改既有 tests/，不跑 phase8_e2e（F 专属）
- 不把规则回复伪装成模型输出、不硬编码假的 model_id
