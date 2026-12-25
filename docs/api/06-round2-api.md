# 发小蜜 Round 2「Web remote 聚合端点 + 顾问规则降级」API 说明

- **统一前缀**：`/api/v1`
- **实现文件**：
  - `services/api/app/api/v1/web_overview.py`（首页聚合与问卷，经 `app/api/v1/router.py` 挂载）
  - `services/api/app/api/v1/questionnaire_data.py`（八题问卷后端权威副本）
  - `services/api/app/integration/advisor_router.py`（顾问规则降级版，提供 `register(app)`）
- **冻结依据**：`docs/round2/INTERFACE_FREEZE.md` §2.2-1、§2.2-2、§2.4、§2.5
- **在线文档**：服务启动后访问 `/docs`（Swagger UI）或 `/openapi.json`；三组新端点均已出现在 OpenAPI 中
- **编码**：UTF-8，JSON；日期字段按 `Asia/Shanghai` 计算（与个人中心一致），时间戳为 ISO-8601 UTC
- **错误信封**：沿用统一双形态（见 §5）

> 本文所有 JSON 均为**本机真实抓取**（uvicorn 监听 `127.0.0.1:8021`，数据库 `hairbee_a_test`，Redis DB 3，
> 演示商品数据集 `round2-a-products-v1` 已发布）。长数组仅做「中间省略」标注，未改写任何字段值。

---

## 1. 端点总览

| 方法 | 地址 | 认证 | 说明 |
|---|---|---|---|
| GET | `/api/v1/home/overview` | **可选** Bearer | 首页聚合：用户、最新报告摘要、打卡、蜜豆/券/收藏/报告数、Top 3 推荐 |
| GET | `/api/v1/questionnaire` | 否 | 八题发质问卷（对齐 Web `DiagnosisQuestion[]`） |
| GET | `/api/v1/advisor/messages` | 可选 Bearer | 顾问会话历史（匿名可用；登录后读取最新报告做个性化开场） |
| POST | `/api/v1/advisor/messages` | 可选 Bearer | 发送消息，返回规则引擎回复；空文本 400，超限 429 |

登录探测请直接复用第一阶段 `GET /api/v1/auth/me`（已存在，本轮未重复实现）。

---

## 2. `GET /api/v1/home/overview`

### 2.1 请求

```http
GET /api/v1/home/overview HTTP/1.1
Host: 127.0.0.1:8021
# 可选：Authorization: Bearer <access_token>
```

无查询参数、无请求体。

### 2.2 响应字段（对齐 `apps/web/src/types/index.ts#HomeOverview`）

| 字段 | 类型 | 说明 |
|---|---|---|
| `demo_mode` | bool | `true` = 匿名中性结构；`false` = 登录用户真实数据 |
| `user` | object | `{handle, uid, phone, member, joinedAt}`，`phone` 为脱敏号 |
| `latestReport` | object \| null | 个人中心**报告投影**摘要，无报告时为 `null` |
| `checkin` | object | 对齐 Web `CheckinStatus`：`today/todayChecked/streak/displayDay/cycleDay/cycleLength/progressPercent/nextReward/totalCheckins/completedCycles/milestones[3]/week[7]` |
| `beans` | int | 蜜豆余额（`uc_*` 实时统计） |
| `couponCount` | int | 可用优惠券数 |
| `favoriteCount` | int | 收藏数 |
| `reportCount` | int | 报告数 |
| `recommendations` | array | Top 3，元素 `{product, fitScore, reasons[], matchedIngredients[]}`；无画像/无数据集时为 `[]` |
| `recommendations_note` | string | 推荐为空或降级时的原因说明（诚实性标注） |
| `membership` | string | 会员等级名（匿名时为「未登录」） |
| `server_date` | string | 服务器业务日期 `YYYY-MM-DD` |
| `notes` | string[] | 数据来源与限制说明 |
| `sources` | object | 每个聚合字段的数据来源标注 |

`latestReport` 为投影摘要时额外带：`analysisId`、`score`、`reportDate`、`metrics`、
`isProjection: true`、`profile: null`、`profileNote`。
**`profile` 恒为 `null`**：`uc_reports` 投影表不含发质倾向档案，后端不编造。

### 2.3 匿名响应（真实抓取，HTTP 200）

```json
{
  "demo_mode": true,
  "user": {"handle": "访客", "uid": "", "phone": "", "member": "未登录", "joinedAt": ""},
  "latestReport": null,
  "checkin": {
    "today": "2026-12-25",
    "todayChecked": false,
    "streak": 0,
    "displayDay": 1,
    "cycleDay": 0,
    "cycleLength": 21,
    "progressPercent": 5,
    "nextReward": 5,
    "totalCheckins": 0,
    "completedCycles": 0,
    "milestones": [
      {"day": 7, "title": "屏障观察建议", "desc": "解锁头皮屏障 7 天观察清单", "reward": 20, "unlocked": false, "isNext": false},
      {"day": 14, "title": "成分复盘", "desc": "解锁一次成分耐受复盘模板", "reward": 40, "unlocked": false, "isNext": false},
      {"day": 21, "title": "趋势证书", "desc": "生成 21 天发质趋势证书", "reward": 80, "unlocked": false, "isNext": false}
    ],
    "week": [
      {"date": "2026-12-19", "weekday": "六", "checked": false, "isToday": false, "isFuture": false},
      {"date": "2026-12-20", "weekday": "日", "checked": false, "isToday": false, "isFuture": false},
      {"date": "2026-12-21", "weekday": "一", "checked": false, "isToday": false, "isFuture": false},
      {"date": "2026-12-22", "weekday": "二", "checked": false, "isToday": false, "isFuture": false},
      {"date": "2026-12-23", "weekday": "三", "checked": false, "isToday": false, "isFuture": false},
      {"date": "2026-12-24", "weekday": "四", "checked": false, "isToday": false, "isFuture": false},
      {"date": "2026-12-25", "weekday": "五", "checked": false, "isToday": true, "isFuture": false}
    ]
  },
  "beans": 0,
  "couponCount": 0,
  "favoriteCount": 0,
  "reportCount": 0,
  "recommendations": [],
  "recommendations_note": "未登录，不返回个性化推荐；登录并补充发质资料后按真实商品库计算。",
  "membership": "未登录",
  "server_date": "2026-12-25",
  "notes": ["当前为中性演示结构：未登录状态下不返回任何报告或推荐，也不伪造蜜豆/打卡数据。"],
  "sources": {
    "user": "anonymous", "stats": "anonymous", "checkin": "anonymous",
    "latestReport": "anonymous", "recommendations": "anonymous"
  }
}
```

响应头含 `x-request-id: <32 位十六进制>`。

### 2.4 登录响应（真实抓取，已打卡 1 天 + 已填发质资料）

```json
{
  "demo_mode": false,
  "user": {"handle": "验收用户", "uid": "HXMHF3BKLG", "phone": "", "member": "免费用户", "joinedAt": "2026-12-25"},
  "checkin": {
    "today": "2026-12-25", "todayChecked": true, "streak": 1, "displayDay": 1, "cycleDay": 1,
    "cycleLength": 21, "progressPercent": 5, "nextReward": 5, "totalCheckins": 1,
    "completedCycles": 0,
    "milestones": [
      {"day": 7, "title": "屏障观察建议", "desc": "解锁头皮屏障 7 天观察清单", "reward": 20, "unlocked": false, "isNext": false},
      {"day": 14, "title": "成分复盘", "desc": "解锁一次成分耐受复盘模板", "reward": 40, "unlocked": false, "isNext": false},
      {"day": 21, "title": "趋势证书", "desc": "生成 21 天发质趋势证书", "reward": 80, "unlocked": false, "isNext": false}
    ],
    "week": ["… 7 项，省略；2026-12-25 为 {checked:true, isToday:true} …"]
  },
  "beans": 105,
  "couponCount": 1,
  "favoriteCount": 0,
  "reportCount": 0,
  "recommendations_note": "按第四阶段已发布商品库实时计算；匹配度=加权得分×100。",
  "membership": "免费用户",
  "server_date": "2026-12-25",
  "notes": ["统计数字来自 uc_* 业务表实时查询；推荐来自 reco_products 当前已发布版本。"],
  "sources": {
    "user": "uc_users（经第一阶段 JWT 桥接）",
    "stats": "GET /api/v1/user-center/overview 同源统计（overview_service）",
    "checkin": "uc_checkins / uc_streak_reward_claims",
    "latestReport": "uc_reports 投影摘要",
    "recommendations": "reco_products（当前已发布版本，审核通过）"
  }
}
```

推荐元素真实样例（完整字段；`reasons` 为第四阶段 `why_recommended` 原文）：

```json
{
  "product": {
    "id": "DEMO-P-001",
    "productUid": "DEMO-P-001",
    "name": "岚序 净澈控油蓬松洗发水",
    "shortName": "岚序 净澈控油蓬松",
    "brand": "岚序（虚构演示品牌）",
    "brandEn": "LANXU",
    "series": "洗发水",
    "price": 59.0,
    "capacity": "300ml",
    "descriptor": "温和清洁头皮多余油脂，帮助发根立起、洗后蓬松。",
    "tags": ["oil_control", "volume_balance"],
    "ingredients": [
      {"name": "水杨酸", "benefit": "去屑角质调理、控油", "inci": "水杨酸"},
      {"name": "锌PCA", "benefit": "控油、调理", "inci": "吡咯烷酮羧酸锌"},
      {"name": "泛醇（维生素原B5）", "benefit": "保湿、修护", "inci": "泛醇"}
    ],
    "caution": "避免接触眼睛，如不慎入眼请用大量清水冲洗；仅限外用，请置于儿童不易触及处。",
    "qualityScore": 0,
    "commercial": false,
    "visual": {"palette": "blush", "shape": "pump"},
    "usage": ["湿润头发后，取适量于掌心加水揉搓起泡，用指腹按摩头皮约 1 分钟后彻底冲净", "如有需要可重复一次。"],
    "reviews": [],
    "dataSource": "reco_products（当前已发布版本）",
    "isDemo": true,
    "qualityScoreNote": "后端商品库没有质量评分字段，本字段固定 0，前端不得据此排序。"
  },
  "fitScore": 88,
  "reasons": [
    "【功效匹配】功效标签命中你的护理目标：控油、蓬松丰盈；核心成分佐证：水杨酸、锌PCA 的功能标注与目标方向一致",
    "【头皮与发质】产品适用头皮包含你的头皮类型「偏油性」；产品适用发质包含你的发质「细软直发」",
    "【成分偏好】未设置偏好成分或无添加偏好，成分偏好取中性值 0.6",
    "【安全与预算】产品刺激风险：低刺激风险；未设置预算，预算匹配取中性值 0.6",
    "【混合检索】同时被向量召回（第 3 名，余弦相似度 0.2720）与词法召回（第 1 名，命中 6 个关键词）命中；向量为本地哈希向量（非语义模型），仅反映字面重合，用于离线演示与测试",
    "【综合排序】加权得分 0.8782（功效匹配 1.0000×0.2800 + 头皮适配 0.8925×0.1800 + 安全与温和 0.8775×0.1200 + 发质适配 0.9125×0.1000 等 9 个维度求和），多样性重排后位列第 1 名"
  ],
  "matchedIngredients": [
    {"name": "水杨酸", "benefit": "去屑角质调理、控油", "inci": "水杨酸"},
    {"name": "锌PCA", "benefit": "控油、调理", "inci": "吡咯烷酮羧酸锌"},
    {"name": "泛醇（维生素原B5）", "benefit": "保湿、修护", "inci": "泛醇"}
  ]
}
```

### 2.5 最新报告摘要（真实抓取，写入 1 条 `uc_reports` 投影后）

```json
{
  "id": "4c77b301-feab-40be-b84a-9feda1161f84",
  "title": "八题诊断报告（Round2 A 验收）",
  "source": "ai_analysis",
  "report_date": "2026-12-25",
  "overall_score": 76,
  "summary": "头皮偏油、发根易塌，建议温和控油并观察屏障状态。",
  "metric_items": [
    {"key": "moisture", "label": "水润度", "value": 78},
    {"key": "elasticity", "label": "强韧度", "value": 74},
    {"key": "density", "label": "丰盈度", "value": 71},
    {"key": "scalp_health", "label": "头皮健康", "value": 75},
    {"key": "shine", "label": "光泽度", "value": 80},
    {"key": "frizz_control", "label": "防毛躁", "value": 69}
  ],
  "created_at": "2026-12-25T06:02:21.311658Z",
  "analysisId": "analysis-round2-a-demo",
  "score": 76,
  "reportDate": "2026-12-25",
  "metrics": {"moisture": 78, "elasticity": 74, "density": 71, "scalp_health": 75, "shine": 80, "frizz_control": 69},
  "isProjection": true,
  "profile": null,
  "profileNote": "个人中心报告为投影摘要，不含发质倾向档案；完整报告请按 analysisId 读取。"
}
```

### 2.6 边界行为

| 场景 | 行为 |
|---|---|
| 无 `Authorization` 头 | 200 + `demo_mode: true` 中性结构（报告/推荐为空，统计为 0） |
| `Authorization: Bearer <无效令牌>` | **401**，错误码 `40100 / TOKEN_INVALID`（前端据此清理本地令牌，不静默降级） |
| 登录 + 未填发质资料 | 200，`recommendations: []`，`recommendations_note` = 「个人资料未填写发质/头皮类型，暂不生成个性化推荐（不伪造数据）。」 |
| 登录 + 推荐数据未发布 | 200，`recommendations: []`，`recommendations_note` 说明推荐引擎不可用 |
| 部署未启用个人中心模块 + 带令牌 | **503 / SERVICE_UNAVAILABLE**（无法校验身份，明确失败而非假装成功） |
| 部署未启用个人中心模块 + 匿名 | 200 + `demo_mode: true`，`notes` 追加「个人中心模块未启用…」 |

### 2.7 数值口径

- `beans/couponCount/favoriteCount/reportCount/checkin.*` 与 `GET /api/v1/user-center/overview`
  同源（`overview_service.overview_payload`），已由测试逐字段比对（`test_logged_in_overview_matches_user_center_stats`）。
- 打卡算法复刻前端 `computeCheckinStatus`（周期 21 天、里程碑 7/14/21），
  但**奖励数值取后端真实档位** `STREAK_REWARDS = {3:10, 7:20, 14:40, 21:80}` 与 `CHECKIN_BASE_POINTS = 5`，
  与前端 mock 的 20/30/100 不同——这是真实后端配置，前端接入 remote 后应以后端为准。
- `progressPercent = round(displayDay / 21 * 100)`，`completedCycles = streak // 21`。

---

## 3. `GET /api/v1/questionnaire`

### 3.1 请求

```http
GET /api/v1/questionnaire HTTP/1.1
Host: 127.0.0.1:8021
```

无认证、无参数。

### 3.2 响应（真实抓取，HTTP 200）

顶层结构：

```json
{
  "total": 8,
  "version": "web-diagnosis-8q-v1",
  "source": "发小蜜八题发质问卷（后端权威副本，手写对齐 apps/web DiagnosisQuestion）",
  "profileOrder": ["oil_control", "sensitive_care", "anti_dandruff", "repair_damaged", "volume_balance"],
  "questions": ["… 8 项 …"]
}
```

单题结构（第 1 题原文）：

```json
{
  "id": "scalpOil",
  "label": "洗完头多久开始明显出油？",
  "eyebrow": "头皮状态",
  "title": "洗完头多久开始明显出油？",
  "description": "按最近一个月的日常状态选择，不必参考加班或旅行等特殊日子。",
  "options": [
    {"value": "under_12h", "label": "不到半天", "hint": "午后发根已经成缕", "effects": {"oil_control": 3, "volume_balance": 1}},
    {"value": "one_day", "label": "约 1 天", "hint": "第二天早上就需要洗头", "effects": {"oil_control": 2}},
    {"value": "two_days", "label": "约 2 天", "hint": "第二天下午开始变油", "effects": {"oil_control": 1, "volume_balance": 1}},
    {"value": "three_days", "label": "3 天或更久", "hint": "头皮和头发都比较干", "effects": {"sensitive_care": 1, "repair_damaged": 1}}
  ]
}
```

题目 id 顺序：`scalpOil → comfort → dandruff → treatment → washFrequency → climate → stress → budget`。
每题 4 个选项，`effects` 的键只允许 `profileOrder` 中五个倾向，权重 1–3；
`budget` 题 `effects` 全为空对象（预算不影响发质判定）。

### 3.3 与前端的对齐方式

- 题目文案、`value`、`hint`、`effects` 与 `apps/web/src/data/questionnaire.ts` **逐字符串人工对齐**，
  并额外提供 `label = title` 以满足冻结契约的单行读取方式。
- 后端**不 import 前端代码**；副本位于 `app/api/v1/questionnaire_data.py`，改题需同时改前后端（由主控协调）。
- 内容不含任何商品、价格、销量字段（测试用 `¥ / 价格： / 销量 / 已售` 作为黑名单断言）。

---

## 4. `/api/v1/advisor/messages`（规则降级版）

> 冻结契约 §2.2-1 的实现。**本实现不调用任何模型**：回复由关键词规则 + 真实商品库数据生成，
> 每条 assistant 消息带 `disclaimer: true` 与 `engine: "rule_engine"`，`meta.model_ready` 如实反映
> `DEEPSEEK_API_KEY` 是否存在。Agent B 若交付真实网关实现，由主控决定替换本文件。

### 4.1 `GET` 请求与响应

```http
GET /api/v1/advisor/messages HTTP/1.1
Host: 127.0.0.1:8021
Authorization: Bearer <access_token>   # 可选
```

匿名（真实抓取，HTTP 200）：

```json
{
  "messages": [
    {
      "role": "assistant",
      "text": "嗨，我是小蜜。\n我可以按你的实际发质资料解释洗护思路，也可以直接说明推荐依据。\n想从哪聊起？",
      "productIds": [],
      "ingredientIds": [],
      "suggestions": ["为什么给我推荐这款？", "头皮出油快怎么办？", "洗头频率要调整吗？", "帮我安排这周的洗护"],
      "disclaimer": true,
      "engine": "rule_engine"
    }
  ],
  "suggestions": ["为什么给我推荐这款？", "头皮出油快怎么办？", "洗头频率要调整吗？", "帮我安排这周的洗护"],
  "meta": {
    "implementation": "agent-a-rule-fallback/v1",
    "engine": "rule_engine",
    "model_ready": false,
    "model_note": "未配置模型密钥，按冻结契约走规则降级并标记 disclaimer。",
    "auth": "user",
    "rate_limit": "10/min/IP"
  }
}
```

登录且已有报告时，首条开场白会引用真实报告（`test_advisor_logged_in_reads_latest_report` 覆盖）：

```text
嗨，我是小蜜。
我看过你最新的报告：「顾问用回归报告」，综合状态 81 分。今天想从哪聊起？
```

### 4.2 `POST` 请求

```http
POST /api/v1/advisor/messages HTTP/1.1
Content-Type: application/json

{"text": "头皮出油快怎么办？"}
```

`text` 必填非空（去空白后），最长 500 字符；`extra="forbid"`。

规则分支（关键词 → 领域）：推荐/为什么/哪款/适合我（走真实推荐引擎）、出油/控油、头屑/痒、
敏感/屏障、染烫/受损、洗头频率、预算/价格、成分、打卡，未命中走通用说明。

真实回复（HTTP 200）：

```json
{
  "reply": {
    "role": "assistant",
    "text": "出油快不等于要洗得更狠，过度清洁反而容易让头皮紧绷。\n\n我会这样调：\n① 洗头频率先稳定在每 1–2 天一次，水温接近体温；\n② 洗发水只重点清洁头皮，发尾带过，护发素避开发根；\n③ 白天少摸头发，枕套 3–4 天换一次。\n\n商品库里控油向的可选项有：《初禾 控油净爽洗发水》（36.0 元）、《澄溪 轻盈蓬松洗发水》（45.0 元）、《沐野 清爽控油洗发水》（55.0 元）。先连续用 2 周观察出油节奏变化。",
    "productIds": ["DEMO-P-024", "DEMO-P-014", "DEMO-P-009"],
    "ingredientIds": [],
    "suggestions": ["这款怎么用？", "需要每天洗头吗？", "有更平价的吗？"],
    "disclaimer": true,
    "link": {"label": "查看控油商品", "to": "/products"},
    "engine": "rule_engine",
    "implementation": "agent-a-rule-fallback/v1"
  }
}
```

推荐类问题（`为什么给我推荐这款？`，登录 + 已填资料）走真实推荐引擎，真实抓取：

```json
{
  "reply": {
    "role": "assistant",
    "text": "按商品库实时计算，匹配度前三名是：\n1. 《岚序 净澈控油蓬松洗发水》 88%\n   · 【功效匹配】…\n2. 《云栖 丰盈蓬松头皮精华液》 87%\n   · 【功效匹配】…\n3. 《澄溪 轻盈蓬松洗发水》 87%\n   · 【功效匹配】…\n排序依据是匹配度，不是广告出价。",
    "productIds": ["DEMO-P-001", "DEMO-P-017", "DEMO-P-014"],
    "ingredientIds": [],
    "suggestions": ["榜首这款怎么用？", "有更平价的吗？", "需要每天洗头吗？"],
    "disclaimer": true,
    "link": {"label": "查看商品推荐", "to": "/products"},
    "engine": "rule_engine",
    "implementation": "agent-a-rule-fallback/v1"
  }
}
```

（`text` 中 `…` 为原文省略，实际返回为完整的匹配理由行。）

### 4.3 错误与限流

空文本（真实抓取，HTTP 400）：

```json
{
  "code": 40000,
  "message": "消息内容不能为空",
  "data": null,
  "request_id": "8ed1b444062e4ad79de7d0bf6ffcc70c",
  "error": {"code": "EMPTY_MESSAGE", "message": "消息内容不能为空", "details": {}, "request_id": "8ed1b444062e4ad79de7d0bf6ffcc70c"}
}
```

超限（真实抓取，同 IP 第 11 次起，HTTP 429）：

```json
{
  "code": 42900,
  "message": "操作过于频繁，请 60 秒后再试",
  "data": null,
  "request_id": "c7730b5e2feb45a995eb8e0fcb4827b3",
  "error": {"code": "RATE_LIMITED", "message": "操作过于频繁，请 60 秒后再试", "details": {}, "request_id": "c7730b5e2feb45a995eb8e0fcb4827b3"}
}
```

实现不调用 `RateLimitExceeded`，因此 `error.code` 为 `RATE_LIMITED`（与冻结码表 §2.4 一致）。

### 4.4 会话与降级

- 历史存储键：`hairbee:advisor:hist:u:<user_id>`（登录）/ `hairbee:advisor:hist:ip:<host>`（匿名），
  最近 40 条、TTL 24 小时；Redis 不可用时降级为进程内有界字典（单进程有效）。
- 限流键：`hairbee:rl:advisor:<ip>:<window>`（复用 `app.core.rate_limit.enforce_rate_limit`），
  10 次/分钟；Redis 不可用时降级为进程内滑动窗口。
- 无效 Bearer 视为匿名（顾问页对游客开放），不返回 401。
- 商品 ID 来自 `reco_products` 当前已发布版本且审核通过；数据集未就绪时返回 `productIds: []` 并说明，不编造。

---

## 5. 通用错误信封

所有新端点错误响应同时具备两套字段：

```json
{
  "code": 40100,
  "message": "登录凭证无效",
  "data": null,
  "request_id": "<uuid hex>",
  "error": {"code": "TOKEN_INVALID", "message": "登录凭证无效", "details": {}, "request_id": "<uuid hex>"}
}
```

| 状态 | 数值 code | 字符串 code | 触发场景 |
|---|---|---|---|
| 400 | 40000 | `EMPTY_MESSAGE` | 顾问空文本 |
| 401 | 40100 / 40101 / 40102 | `AUTH_REQUIRED` / `TOKEN_EXPIRED` / `TOKEN_INVALID` | overview 带无效 Bearer |
| 422 | 42200 | `VALIDATION_ERROR` | 参数校验失败（如 `text` 超 500 字符） |
| 429 | 42900 | `RATE_LIMITED` | 顾问超过 10 次/分钟 |
| 503 | 50300 | `SERVICE_UNAVAILABLE` | 带令牌但部署未启用个人中心模块 |

响应头统一含 `X-Request-ID`。

---

## 6. 挂载说明（主控合并时执行）

1. `services/api/app/api/v1/router.py` 已由本分支追加 `api_router.include_router(web_overview.router)`，
   合并后 `/api/v1/home/overview` 与 `/api/v1/questionnaire` 自动生效，**无需改 `app/main.py`**。
2. 顾问路由需主控在 `create_app()` 返回前增加两行（本分支不改 `main.py`）：

   ```python
   from app.integration.advisor_router import register as register_advisor
   register_advisor(app)
   ```

   `register(app)` 幂等（`app.state.advisor_router_registered` 标记），
   重复调用不会产生重复路由；必须在 `TestClient`/uvicorn 启动前调用（FastAPI 0.168 的 `include_router` 为惰性包装）。
3. 若主控采用 Agent B 的 advisor 实现，则不要调用本文件的 `register`，二者只保留其一。
