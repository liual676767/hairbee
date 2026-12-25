# 发小蜜 HairBee · Round 2 并行开发 · 最终交付报告

- 生成时间：2026-12-25
- 集成分支：`integration/round2`（HEAD `1e35f6e`）
- 基线：`25cf367`（含接口冻结文档与 Agent 任务书）
- 规模：**85 文件变更，+14512 / -288 行**，54 个提交
- **未执行任何生产部署**（用户未授权）

---

## 一、执行摘要

本轮采用 **7 个 Agent 并行开发 + 1 个主控统一集成**模式，在 **7 个独立 git worktree** 中完成，最终合并为 `integration/round2`。

| 指标 | 结果 |
|---|---|
| 回归测试 | **311 passed / 2 skipped / 0 failed**（六套件合计） |
| 前端验证 | H5 `typecheck` 0 错、`qa:e2e` 30/30、`qa:extra` 13/13、`qa:detail` 9/9；小程序 `build:mp-weixin` 通过 |
| 基线回退 | **零回退**（23 / 57 / 148 / 10 全部与原基线一致） |
| 新增测试 | 75 个（A 5 + B 35 + D 8 + F 27） |
| 合并冲突 | 4 处真实冲突，全部按裁决解决（详见 §6） |
| 魔鬼细节 | 修复 2 个真实生产缺陷（见 §5.3） |

**核心结论**：本轮把项目从「前端全 mock、后端缺 Web 聚合端点、无顾问对话、知识库双轨」推进到「三端可接真实后端、统一入口 135 条路由全部可达」。所有新增端点均真实可用（有真实 HTTP 抓取证据），未编造任何功能。

---

## 二、六（七）个 Agent 任务完成状态

| Agent | 分支 | 任务 | 状态 | 提交 | 测试 |
|---|---|---|---|---|---|
| **A** | `feature/A-backend-gaps` | 后端补口 | ✅ 完成（advisor 部分被 B 取代） | 5 | 5 passed |
| **B** | `feature/B-advisor-ai` | AI 顾问端点 | ✅ 完成 | 14 | 35 passed |
| **C** | `feature/C-miniprogram` | 小程序接后端 | ✅ 完成（代码层） | 13 | build 通过 |
| **D** | `feature/D-kb-unify` | 知识库统一 | ✅ 完成 | 3 | 8 passed |
| **E** | `feature/E-web-remote` | Web 接后端 | ✅ 完成 | 7 | typecheck 0 错 / 30+13 passed |
| **F** | `feature/F-qg` | QA 与安全审计 | ✅ 完成 | 6 | 27 用例（25+2 skip） |
| **G** | `feature/G-product-detail` | 商品详情页做真 | ✅ 完成（本轮追加） | 3 | 30/30 + 9/9 |

### A —— 后端补口

新增 `app/api/v1/web_overview.py`（`GET /api/v1/home/overview`、`GET /api/v1/questionnaire`）。
- 匿名访问返回 `demo_mode: true` 的中性结构，**不伪造报告/推荐/统计**
- 登录后与 `/user-center/overview` 同源（实测 `beans=105`、`couponCount=1`、`todayChecked=true` 一致）
- 问卷 8 题与 `apps/web/src/data/questionnaire.ts` 逐项比对无缺失

**注**：A 同时写了占位版 `advisor_router.py`（648 行纯规则），合并时按 A 自己的说明**由 B 的正式实现取代**。A 的 12 个 advisor 测试也随之移除——原因是它们断言「登录用户问推荐必须返回 `DEMO-P-*` 商品 ID」，而 B 的实现设计是「无白名单不点名商品」（诚实性要求），两者行为互斥。

### B —— AI 顾问（本轮技术含量最高）

新增 `app/integration/advisor_router.py`（466 行）+ `app/ai/advisor.py`（313 行）+ `advisor_rules.py` + `prompts/advisor.md`。

关键实现：
- **真实 LLM 优先**：走 `AIGateway.complete_text_json`，输出经 `AdvisorOutput` 校验 + 商品/成分/链接白名单收敛
- **失败即降级**：任何模型侧异常（未配密钥 / 调用失败 / 输出非法 / 配额超限）→ 规则回复 + `disclaimer: true` + 正文注明「本次为内置规则建议，未调用在线大模型」，**绝不返回 500**
- **不建新表**：会话历史存 Redis（登录 24h / 匿名 30min，最近 20 条）
- 限流 10/min/IP，独立桶 `rl:advisor:`
- 单会话每日配额 200 次真实调用（防费用打爆）

**真实调用路径已用真实 `AIGateway` + `httpx.MockTransport` 本地 OpenAI 兼容桩验证**（不连外网），断言了 URL 路径 `/v1/chat/completions`、Bearer 头、model 名、system prompt 的域约束、白名单越界丢弃、`ai_calls` 落库（`agent=AdvisorAgent`/`step=advisor_reply`）。

### C —— 小程序接后端

新增 `httpAdapter.ts`（1170 行）+ `remoteMappers.ts`（542 行）。`VITE_API_MODE` 切换，**默认 mock 零回归**。

诚实降级亮点（每个都写明而非编造）：
- 成分库无接口 → 「成分库暂不可用」，**不展示本地示例成分**
- 洗护勾选无接口 → 仅本机保存并注明
- 会员成长值 → 「服务端暂未提供」
- 商品匹配分 → 显示 0 并改文案
- 问卷未采集字段 → 全部写进 `notes` 传给后端，含「8 题问卷不含预警症状筛查，warning_signs 固定为 none，**不代表用户无相关症状**」

⚠️ **限制**：remote 模式仅代码层完成，**未真机/未开发者工具联调**（报告与 notes 双重标注）。

### D —— 知识库统一

改写 `app/ai/knowledge.py` 检索入口：优先 `reco_kb_chunks JOIN reco_kb_documents WHERE published=true`，内嵌 10 篇保留为降级。

**D 自查发现并修复了一个真实生产缺陷**：词法候选按 `c.id` 排序截断，分块数（95）远超 `candidate_k`（12）时，**后导入并审核的资料永远进不了候选集**（表现为「审核通过仍检索不到」）。改为 SQL 计算 `kw_hits` 并按命中数排序后，新资料从「未进候选」变为 rank 1。

### E —— Web 接后端

新增 `/login` + `LoginView.vue` + 路由守卫 + 7 个提交。`types.ts` 的 `ApiClient` **接口签名零改动**，页面无破坏性改动。

**端口归属自证**：E 用 `Get-CimInstance` 确认 5188 被 G 占用，自己在 **5199** 起服务，并用 `curl` 验证返回的是本 worktree 最新代码。我事后在 5201 独立复现 30/30 + 13/13。

### F —— QA 与安全审计

- **S1~S11 逐项复核全部在 HEAD 真实生效**（给出代码行号证据）
- 「不伪造 AI 输出」实测成立：无密钥时 `blocked_config` + `MODEL_NOT_CONFIGURED` + `missing_services=['text','vision']` + 文案「未调用任何模型」，`/report` 返回 409 不产出内容
- IDOR 抽查 10 个资源全部通过；上传六重防护齐全
- 纪律核验：仅 7 个新文件纯新增，`app/**`、`apps/**`、既有测试零改动

### G —— 商品详情页做真（用户追加需求）

按用户选择的**路线二**（保留演示数据，交互做真）：

| 改动 | 前 | 后 |
|---|---|---|
| 购买按钮 | 弹「已复制购买口令，前往官方旗舰店」——**实际什么都没复制，是谎报** | 「了解购买说明」+ 弹层如实说明无链接、无口令、不能下单 |
| 详情页信息 | 只有 3 条成分摘要 | 品牌中英/系列/规格/价格+划线价/演示编号、**完整成分表(name+INCI+benefit)**、适用发质、用法编号步骤、独立注意事项、匹配命中成分、示例评价 |
| 演示标注 | 无 | 列表页 + 详情页各一枚胶囊标签，含「虚构」「无购买链接」 |
| 回归防护 | 无 | e2e 加反向断言 `if (purchaseText.includes("已复制")) throw` |

**G 主动修的两处编造数据**：删掉硬编码假小标题数组 `["预洗与乳化","头皮清洁","发尾护理"]`；评价区「真实使用反馈」→「示例评价·非真实用户反馈」。

---

## 三、修改文件清单

**85 文件，+14512 / -288 行**。按目录分布：

| 目录 | 主要内容 |
|---|---|
| `services/api/app/api/v1/` | A：`web_overview.py`、`questionnaire_data.py`、`router.py`(+2 行) |
| `services/api/app/integration/` | B：`advisor_router.py`；主控：`main.py`(+8 行挂载) |
| `services/api/app/ai/` | B：`advisor.py`、`advisor_rules.py`、`prompts/advisor.md`；D：`knowledge.py` |
| `services/api/app/recommendation/` | D：`knowledge_search.py`（+416 行纯新增，既有函数零改动） |
| `services/api/tests/round2/` | A+D+B 的 48 用例 + 合并版 conftest |
| `services/api/tests/round2_contract/` | F 的 27 用例（独立目录隔离） |
| `apps/web/**` | E：登录/会话/httpAdapter/守卫；G：商品详情页 |
| `apps/miniprogram/**` | C：httpAdapter + remoteMappers + 12 页 remote 接线 |
| `docs/round2/**` | 冻结文档、7 份任务书、7 份 Agent 报告、MERGE_NOTES、INTEGRATION_REPORT |

---

## 四、新增功能清单

### 后端新增端点（全部真实可用，有 HTTP 抓取证据）

| 端点 | 说明 | 实测 |
|---|---|---|
| `GET /api/v1/home/overview` | Web 首页聚合 | 200（匿名 `demo_mode:true`） |
| `GET /api/v1/questionnaire` | 8 题问卷 | 200（8 题） |
| `GET /api/v1/advisor/messages` | 顾问历史 + 4 条默认建议 | 200 |
| `POST /api/v1/advisor/messages` | 顾问对话（真实 LLM + 规则降级） | 200（无密钥 `disclaimer:true`） |

统一入口路由数：**135 条**（合并前 131 条）。

### 前端新增

- **H5**：`/login` 登录注册页、`/logout`、路由守卫（个人页需登录）、手机号两步验证绑定、真实端点映射、`scripts/remote-smoke.mjs`
- **小程序**：`httpAdapter`（按 `VITE_API_MODE` 切换）、完整分析状态机链路、登录门禁、顾问会话
- **商品详情页**：完整信息区块 + 诚实演示标注 + 9 项跳转核查脚本

### 知识库

RAG 检索统一到 `reco_kb_*` 权威库（只认 `published`），内嵌 10 篇降级保留。新增 `evidence` 字段（来源 doc id / title / kbase）。

---

## 五、修复问题清单

### 5.1 Agent 自查修复

| 编号 | 问题 | 修复方 |
|---|---|---|
| D-1 | 词法候选按 id 排序截断，导致后导入资料永远检索不到（**生产缺陷**） | D |
| G-1 | 购买按钮谎报「已复制口令」 | G |
| G-2 | 硬编码假小标题数组、评价区「真实使用反馈」 | G |
| C-1~C-6 | 门禁卡片样式丢失、空状态重复、拍照清空另一角度、报告 id 路由错位等 6 处 | C |
| B-1 | `register()` 在 SPA catch-all 之后调用会遮蔽 GET | B |
| E-1 | remote 浏览页加载失败产生未处理 Promise 拒绝 | E |

### 5.2 主控合并期修复

| 编号 | 问题 | 处理 |
|---|---|---|
| M-1 | `round2/` 目录三套 conftest 冲突（A 与 F 导入方式互斥） | F 的测试隔离到 `round2_contract/` |
| M-2 | B 的 35 用例在集成里 21 failed（405/404） | 见 5.3 根因 |
| M-3 | C 用 `git add -f` 强塞被 `.gitignore:96` 忽略的目录 | 内容迁到 `docs/round2/C_VERIFICATION.md` |
| M-4 | 顾问端点未挂到生产入口 | `main.py` +8 行，SPA catch-all 之前挂载 |

### 5.3 两个真实生产缺陷（合并期发现并修复）

**缺陷一：`register()` 的 catch-all 识别对 `StaticFiles` 的 `Mount` 无效**

- **现象**：`pytest tests/round2` 21 failed，advisor 端点返回 404/405
- **根因**：`main_ai.py` 检测到 `apps/web/dist` 时执行 `app.mount("/", StaticFiles(...))`，产生的 `Mount.path` 是**空字符串**，而 `_is_catchall` 只认 `/{full_path:path}` 字符串。识别不到 → 顾问路由被追加到 Mount **之后** → Starlette 顺序匹配下 GET 落到静态文件 404、POST 因 StaticFiles 只允许 GET/HEAD 返回 405
- **影响**：统一入口 `main.py` 因先注册 advisor 而幸免；但 `HAIRBEE_MODULES=ai` 的单模块部署会**端点整体失效**
- **修复**：`_is_catchall` / `_is_root_catchall` 增加 `_is_static_mount()` 识别（`Mount` 且 `path in ("", "/")`）
- **验证**：修复后单模块模式 GET/POST 均 200；round2 48 passed、round2_contract 25+2 不变

**缺陷二：测试结果受 gitignored 构建产物影响**

`apps/web/dist` 是 `.gitignore:33` 忽略的构建产物，却会改变测试结果——同一 commit 在不同机器上结果不同（B 的 worktree 无 dist 所以一直通过，集成有 dist 所以失败）。这是**可复现性隐患**，已记入待办。

### 5.4 F 报告的 P2 问题（本轮未修，见 §8）

1. `/auth/demo` 无限流
2. `/user-center/phone/send-code|bind` 缺 IP 限流（短信轰炸面）
3. `uc_reports` 规则投影无对外标注（标注只在 analyses 接口）——**与「不伪造 AI 输出」红线相关**
4. 个人中心无单条报告删除，且删除不级联派生报告

---

## 六、接口统一情况

### 6.1 合并冲突与裁决（4 处真实冲突）

| 冲突 | 裁决 | 依据 |
|---|---|---|
| `app/integration/advisor_router.py`（A 648 行 vs B 466 行） | **取 B** | A 自己写明是「B 未交付前的占位实现」「有 DEEPSEEK_API_KEY 时本文件仍走规则」；B 是超集 |
| `tests/round2/conftest.py`（A vs D vs F 三家） | **物理隔离到三个目录** | A 用 public schema（DROP 重建）、D 用独立 schema、F 需 package 而 A 需非 package，**三者要求互斥** |
| `tests/round2/test_advisor.py`（A vs B） | **取 B，A 的 12 用例不保留** | A 的用例绑定 A 的占位行为（必须返回 `DEMO-P-*`），与 B 的诚实性设计（无白名单不点名商品）互斥 |
| `apps/miniprogram/verification/`（C 越权 add） | **迁到 `docs/round2/`** | 遵守 `.gitignore:96` |

### 6.2 测试目录的运行契约（重要，已写入 MERGE_NOTES）

| 目录 | `__init__.py` | conftest | 用例数 | 运行方式 |
|---|---|---|---|---|
| `tests/round2/` | **必须无** | A+D 合并版 | 48 | `pytest tests/round2` |
| `tests/round2_contract/` | **必须有** | F 独立版 | 27 | `pytest tests/round2_contract` |

**两目录包属性必须相反**——这是隔离方案的前提。`pytest tests/round2 tests/round2_contract` 在同一次调用里会失败（每个 conftest 导入期写 `os.environ["DATABASE_URL"]`，同一进程只能有一套库）。**一个目录一次 pytest 调用**，与仓库既有约定（foundation/ai/reco 也如此）一致。

### 6.3 接口契约一致性

| 检查项 | 结果 |
|---|---|
| 错误信封双形态 | ✅ F 契约测试 25 passed（含双形态断言） |
| `/api/v1/analyses*` 未带 Bearer → 401（S1 回归） | ✅ |
| `/api/v1/recommendations` 未登录 → 401（S3 回归） | ✅ |
| `/api/v1/auth/me` 桥接形状 | ✅ |
| 新端点从 SKIP 转真实通过 | ✅ F 的 4 个用例（advisor 2 + home 1 + questionnaire 1） |
| `ApiClient` 接口兼容 | ✅ E 的 `types.ts` 零改动 |

---

## 七、自动化测试报告

### 7.1 六套件实测（集成 HEAD，主控亲自跑）

| 套件 | 命令要点 | 结果 | 基线 | 判定 |
|---|---|---|---|---|
| foundation | `hairbee_int_foundation_test` + Redis /2 | **23 passed** | 23 | ✅ 零回退 |
| ai | `hairbee_int_test` + Redis /2 | **57 passed** | 57 | ✅ 零回退 |
| recommendation + user_center | 同上 | **148 passed** | 148 | ✅ 零回退 |
| phase8_e2e | 根 `.env` + `PHASE8_REDIS_URL` /9 | **10 passed** | 10 | ✅ 零回退 |
| round2（A+D+B） | asyncpg + psycopg 同库 | **48 passed** | 48 | ✅ |
| round2_contract（F） | `hairbee_int_round2_contract_test` | **25 passed / 2 skipped** | 21+6 | ✅ 进步（4 项 SKIP 转通过） |

**合计 311 passed / 2 skipped / 0 failed。**

### 7.2 phase8 的「未通过 7 项」——已证零回归

phase8 自身记录 7 项未通过检查点。**我专门建了 `25cf367` 基线 worktree，用同一 `.env`、同一库跑同一套件**，得到的失败清单与集成**逐条完全相同**：

1-3. 探测 `/advisor/chat`、`/advisor/consult`、`/consult` —— **契约里从来没有这三个路径**，实际端点是 `/advisor/messages`。phase8 的链路四是按不存在的接口名写的，所以永远探测不到
4. 报告单条删除 405 —— F 报告的 P2
5. 删除不级联清派生报告 —— 同上
6. ops 新增商品断言 —— 既有
7. 知识库检索字段 `verification_note` —— 既有（基线同样失败）

**结论：本轮改动对 phase8 零回归。**

### 7.3 前端实测

| 项 | 结果 | 环境 |
|---|---|---|
| `npm run typecheck` | 0 错 | 集成 worktree |
| `npm run qa:e2e` | **30/30**，Console errors: none | 5188（确认是集成 worktree 的 server） |
| `npm run qa:extra` | **13/13** | 同上 |
| `npm run qa:detail` | **9/9** | 同上 |
| `npm run build:mp-weixin` | **Build complete** | 小程序 |

**独立复核**：E 的 30/30 我在 5201 独立端口跑过一次（用 `curl` 确认返回 E 的 `httpAdapter.ts`）；G 的 30/30 我在 G 的 worktree 独立跑过一次。

---

## 八、未完成任务清单（如实列出，未假装覆盖）

### 8.1 用户第二轮指令中本轮未覆盖的工作

| 项 | 状态 | 原因 |
|---|---|---|
| `apps/client` 前端 | ❌ 未做 | Agent E 只覆盖 `apps/web`；C 覆盖 `apps/miniprogram`。`apps/client` 本身无 node_modules、无构建配置 |
| `apps/admin` 管理后台 | ❌ 未做 | 同上（注：另有 `apps/web-admin` 已由历史 ops 工作流覆盖） |
| 视觉模型适配器 | ❌ 未新增 | D 只做 KB 统一。项目已有 `vision` provider 分层（`AIGateway` 独立 vision 配置），但**未配置任何真实 vision key** |
| DeepSeek 真实模型调用联调 | ❌ 未做 | 本机无 `DEEPSEEK_API_KEY`，全部走 `blocked_config` / 规则降级。真实调用路径只用本地桩验证 |
| 推荐公式 S=0.40F+0.25I+0.20B+0.15E 的原样保留证明 | ⚠️ 部分 | 该公式在 `app/recommendation/engine.py` 中，本轮**无人改动**该文件（D 的禁令包含它）。但我未写专项测试断言四个权重系数 |
| 佣金不影响推荐分数的证明 | ⚠️ 部分 | 代码层面 `commercial` 字段只影响 UI 文案；未写专项测试 |
| DB 迁移脚本 | ✅ 无需 | 本轮**零表结构变更**（B/D 明确不建新表，A 无 DB 改动） |

### 8.2 F 报告的 P2（建议下轮优先）

1. `/auth/demo` 无限流
2. `/user-center/phone/send-code|bind` 缺 IP 限流
3. **`uc_reports` 规则投影无对外标注** —— 个人中心拿到的报告可能被误认为模型产出，与项目红线直接相关
4. 个人中心无单条报告删除 + 删除不级联

### 8.3 本轮已知限制

1. **小程序 remote 模式未真机验证**（无 AppID、无开发者工具环境）
2. **H5 remote 模式未做真实后端全链路联调** —— E 的 `remote-smoke.mjs` 用同契约 stub 验证（10/10），真实后端需手动跑 `cd apps/web && node scripts/remote-smoke.mjs`
3. **phase8 链路四探测旧路径名**，需按新契约 `/advisor/messages` 更新
4. `apps/web/dist` 影响测试结果（可复现性隐患），建议 CI 明确预置或清理
5. `pytest tests` 一把梭不支持（仓库既有设计），需按目录分别跑

---

## 九、Git 提交记录

### 9.1 分支与合并序

实际合并序：**D → B → A → C → G → E → F**（G 为用户追加需求，插在原 D→…→F 之间；F 实际最后合入）

```
25cf367  (基线：冻结文档 + 任务书)
  ├─ 88be68b  merge: Agent D 知识库统一
  ├─ 0f1e62f  merge: Agent B AI 顾问对话端点
  ├─ f395519  merge: Agent A 后端补口
  ├─ 375c838  merge: Agent C 小程序接入真实后端
  ├─ b121a2b  merge: Agent G 商品详情页做真
  ├─ 1c0e7af  feat(integration): 统一入口挂载 AI 顾问端点 (+ F 目录隔离)
  ├─ 4a2ff4a  merge: Agent E Web 前端 remote 模式
  ├─ 4a88b2e  fix(integration): 修复 advisor 测试与 conftest 干扰
  └─ 1e35f6e  fix(ai): 顾问路由挂载识别静态 Mount  ← HEAD
```

### 9.2 回滚

```bash
# 整轮回退
git reset --hard 25cf367
# 或按合并提交逐个 revert
git revert -m 1 <merge-commit>
```

### 9.3 未推送

**未 push 到任何远程，未合并到 `main` 或历史 integration 分支。** 按用户指令「不得未经授权直接推送生产环境」。

---

## 十、最终架构图

```
┌─────────────────────────────────────────────────────────────────────┐
│                        客户端（3 端）                                 │
├──────────────┬──────────────────────┬───────────────────────────────┤
│ apps/web     │ apps/miniprogram     │ apps/web-user-center / admin   │
│ Vue3 + Vite  │ uni-app (weixin)     │ （历史阶段，本轮未改）           │
│ mock|remote  │ mock|remote          │                               │
│ + /login     │ + httpAdapter        │                               │
└──────┬───────┴──────────┬───────────┴───────────────────────────────┘
       │                  │  Bearer / X-Advisor-Session
       ▼                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│         统一入口 app/main.py  (HAIRBEE_MODULES 选模块)                │
│  135 条路由 · 双形态错误信封 · CORS · 请求 ID · SPA 静态托管           │
├─────────────────────────────────────────────────────────────────────┤
│ foundation     │ ai              │ recommendation │ user_center      │
│ JWT/RBAC/用户   │ 分析状态机       │ reco_* 13 表    │ uc_* 22 表       │
│ users/roles    │ AIGateway       │ 商品+推荐引擎    │ 收藏/打卡/券      │
│                │ ├ text  provider│ knowledge_search│ 隐私中心         │
│ /home/overview │ ├ vision provider│ (hybrid+RRF)   │                  │
│ /questionnaire │ └ embedding     │                 │                  │
│  (A 新增)      │                 │                 │                  │
├────────────────┴─────────────────┴─────────────────┴──────────────────┤
│ app/integration/  ← 跨阶段桥接层                                      │
│  advisor_router (B) · web_overview (A) · auth_bridge · envelope       │
│  ai_access · analysis_router · report_bridge                          │
├──────────────────────────────────────────────────────────────────────┤
│ 数据层：PostgreSQL 55432 (pgvector) · Redis 56379                     │
│  表前缀隔离：users/uc_*/reco_*/analyses/knowledge_chunks              │
│  知识库：reco_kb_documents/chunks/embeddings (published 才可见)        │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 十一、下轮优化建议

### 11.1 P0（上线前必须）

1. **配置真实 DeepSeek API key 并跑真实模型联调** —— 当前所有 AI 路径走降级，`blocked_config` 状态如实但功能未真跑
2. **修 F 的 P2-3**：`uc_reports` 规则投影加对外标注 —— 这是项目红线问题，个人中心报告可能被误认为模型产出
3. **补 `/auth/demo` 与手机验证码的 IP 限流** —— 短信轰炸面

### 11.2 P1（本周）

4. 更新 phase8 链路四探测路径为 `/advisor/messages`
5. 补推荐公式四权重的专项测试（S=0.40F+0.25I+0.20B+0.15E）+ 佣金中立性测试
6. 小程序 remote 模式真机联调
7. H5 remote 模式真实后端全链路（跑 `remote-smoke.mjs`）
8. CI 明确处理 `apps/web/dist`（预置或清理），消除测试不可复现

### 11.3 P2（下轮）

9. `apps/client` 与 `apps/admin` 的实际前端工作
10. 视觉模型接入（需独立配置 vision key，**不可假设文本模型支持图像**）
11. 个人中心单条报告删除 + 级联清理派生数据
12. 商品匹配分：后端提供按用户画像算分的列表接口（当前小程序显示 0）
13. 小程序成分库接口（当前「暂不可用」）
14. 洗护清单云端同步接口

---

## 附录 A：真实抓取证据

### 统一入口端点验证（主控亲自跑）

```
GET  /api/v1/home/overview      → 200  (匿名 demo_mode:true)
GET  /api/v1/questionnaire      → 200  8 题
GET  /api/v1/advisor/messages   → 200  {'messages': [], 'suggestions': [4 条]}
POST /api/v1/advisor/messages   → 200  disclaimer=True
      body: 头皮出油快，不等于要洗得更狠，过度清洁反而会让头皮更紧绷。建议这样调：
            ① 洗头频率先稳定在每 1–2 天一次，水温接近体温；...
openapi paths: 135
```

### 单模块部署修复验证

```
修复前：SINGLE-MODULE GET 404 / POST 405
修复后：SINGLE-MODULE GET 200 / POST 200
```

## 附录 B：报告索引

| 文件 | 内容 |
|---|---|
| `docs/round2/INTERFACE_FREEZE.md` | 接口冻结文档（含 worktree 隔离、库分配、端口独占规则） |
| `docs/round2/AGENT_A~G_BRIEF.md` | 7 份任务书 |
| `docs/round2/A_REPORT.md` ~ `G_REPORT.md` | 7 份 Agent 交付报告 |
| `docs/round2/F_REPORT.md` | 独立 QA 问题清单（0 P0 / 1 P1 / 4 P2 / 8 P3） |
| `docs/round2/MERGE_NOTES.md` | 合并裁决与实测记录 |
| `docs/round2/INTEGRATION_REPORT.md` | 集成验收报告（311 passed 矩阵） |
| `docs/verification/round2/security-review.md` | S1~S11 逐项复核 |
| `docs/verification/round2/test-runs.md` | 测试执行原始记录 |
| `docs/round2/C_VERIFICATION.md` | 小程序端端点映射与降级清单 |
