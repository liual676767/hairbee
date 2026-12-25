# Round 2 六路并行开发 · 统一集成报告

- 生成时间：2026-12-25
- 集成分支：`integration/round2`（HEAD 见执行提交）
- 基线：`25cf367`（含 `docs/round2/INTERFACE_FREEZE.md` 与六份任务书）
- 主目标分支：`feat/wechat-miniprogram`
- 合并方式：每 Agent 一个 `--no-ff` 合并提交，主控在 integration worktree 内统一裁决

> 本报告所有结论均来自本轮**实际执行**的命令输出。未执行或未通过的项目明确标注，不作完成声明。

---

## 1. 合并对象与提交清单

| 序 | Agent | 分支 | 合并提交 | 未合入残留 |
|---|---|---|---|---|
| 1 | D 知识库统一 | `feature/D-kb-unify` | `88be68b` | 0 |
| 2 | B AI 顾问 | `feature/B-advisor-ai` | `0f1e62f` | 0 |
| 3 | A 后端补口 | `feature/A-backend-gaps` | `f395519` | 0 |
| 4 | C 小程序 | `feature/C-miniprogram` | `375c838` | 0 |
| 5 | G 商品详情做真 | `feature/G-product-detail` | `b121a2b` | 0 |
| 6 | E Web remote | `feature/E-web-remote` | `4a2ff4a` | 0 |
| 7 | F 质量审计 | `feature/F-qg` | `1c0e7af`（含挂载） | 0 |

主控补做：
- `1c0e7af`：`app/main.py` 挂载 `app.integration.advisor_router.register`（8 行，SPA catch-all 之前）
- `6bb6936` / `1836311` / `84eee6b`：MERGE_NOTES 记录与数字校准
- 本轮：修复 `apps/web/scripts/remote-smoke.mjs` 的越权 `user_key`

`integration/round2` 相对基线共 **61 个提交**，全部六路交付已入库，无未合入提交。

---

## 2. 冲突检查结果（逐项）

| 检查项 | 结论 | 证据 |
|---|---|---|
| 文件冲突 | **0 冲突** | E 合并前 `git merge-tree` 预演 exit=0；实际 merge 自动合并 `HomeView.vue`/`ProductsView.vue`（G 与 E 改不同区块） |
| 共享文件越界 | **合规** | `pytest.ini`/`requirements*.txt`/`docs/UNIFIED_API.md`/`docs/REMAINING_TASKS.md` 零改动；仅 `main.py` 由主控修改 |
| API 冲突 | **0 冲突** | 新增端点仅 4 个：`GET /questionnaire`、`GET /home/overview`、`GET|POST /advisor/messages`，均在冻结契约内 |
| 数据类型冲突 | **0 冲突** | D 的 `evidence` 为可选字段向后兼容；未改既有 schema |
| 数据库迁移冲突 | **无迁移** | 零 SQL/DDL 新增；唯一 `TRUNCATE` 位于测试 conftest，且有 `_test` 库名断言 |
| 依赖版本冲突 | **0 冲突** | `requirements.lock.txt` 未改；前端 `package.json` 仅新增脚本与描述 |
| 重复业务逻辑 | **无** | `advisor_router.py` 为 B 单一实现（466 行），A 的占位版被 B 版取代（冻结契约指定以 B 为准） |
| Mock 代码残留 | **无污染** | `app/` 下无 mock 残渣；`evaluation/runner.py` 的 stub 为既有设计且自我标注"非真实模型服务" |
| 安全问题 | **无新增高危** | 无硬编码密钥；新增端点鉴权正确（overview 无效 Bearer 返 401 不静默降级；advisor 可选 Bearer + 限流） |

### 2.1 tests 目录隔离裁决（F 合并）
`tests/round2/`（A+D+B，无 `__init__.py`，48 用例）与 `tests/round2_contract/`（F，有 `__init__.py`，27 用例）**物理隔离**，两目录包属性必须相反。运行契约：**一个目录一次 pytest 调用**。

---

## 3. 统一测试执行结果（全部真实执行）

### 3.1 后端（分目录单次调用）

| 套件 | 命令环境 | 结果 | 基线 | 判定 |
|---|---|---|---|---|
| `tests/foundation` | 默认库 | **23 passed** | 23 | ✅ 零回退 |
| `tests/ai` | `hairbee_int_round2_test` + Redis /2 | **57 passed** | 57 | ✅ 零回退 |
| `tests/recommendation` + `test_user_center.py` | 同上 | **148 passed** | 148 | ✅ 零回退 |
| `tests/round2`（A+D+B） | asyncpg+psycopg 同库 | **48 passed** | 48 | ✅ 零回退 |
| `tests/round2_contract`（F） | `hairbee_int_round2_contract_test` | **25 passed, 2 skipped** | 23+4 | ✅ 进步（advisor 2 项转真实通过） |
| `tests/phase8_e2e` | 根 `.env` | **10 passed** | 10 | ✅ 零回退 |

**合计：311 passed, 2 skipped, 0 failed**

2 个 skip 理由（`-rs` 原文）：
1. `test_contracts.py:192` 请求体校验先于鉴权（F_REPORT P3-2 已备案行为）
2. `test_contracts.py:317` 独立测试库无 `reco_kb` 数据，来源标注契约待有数据后补验

### 3.2 前端

| 项目 | 命令 | 结果 |
|---|---|---|
| Web 类型检查 | `npm run typecheck`（vue-tsc） | **0 错误** |
| Web E2E（mock） | `npm run qa:e2e` | **30/30 passed**，Console errors: none |
| 商品详情核查 | `npm run qa:detail` | **9/9 passed** |
| H5 构建 | `npm run build` | **成功**（8.95s） |
| 微信小程序构建 | `npm run build:mp-weixin` | **成功**（仅 select 选择器样式告警） |
| 管理后台构建 | `npm run build`（web-admin） | **成功**（19.54s，含 vue-tsc） |
| 依赖告警 | `npm install` | EBADENGINE：`@vueuse/shared@15` 要求 node>=22，当前 v20.18.1；**未阻断构建** |

### 3.3 API 集成与完整业务流程（真实 HTTP，服务 `127.0.0.1:8020`）

**端点存活探测（全部 200）**：`/questionnaire`、`/home/overview`、`/advisor/messages`、`/products`、`/docs`

**remote 冒烟（`apps/web/scripts/remote-smoke.mjs`）**

- 修复前：**7/8**，卡在 `POST /recommendations` → 403 FORBIDDEN
- 根因：脚本传 `user_key: "smoke"`，而统一入口下 `user_key` 强制绑定登录用户（`main.py` `reco_require_identity`），`recommendation/api.py:66` 拒绝 `claimed != uid`
- 实测对照：`user_key=smoke` → 403；`anonymous` → 201；省略 → 201
- 判定：**后端安全行为正确，脚本越权**。真实前端 `httpAdapter.ts:1016` 用 `"anonymous"`，不受影响
- 修复后：**10/10 passed**（注册/登录/概览/建分析/问卷/快照/商品/推荐/打卡/日历）

**完整业务链路（主控脚本，20+ 字段真实问卷 + 双角度照片）**

| 步骤 | 结果 |
|---|---|
| 注册 | 200 |
| 创建分析 | 201 |
| 提交问卷（20+ 字段） | 200 |
| 上传照片 top + hairline（1200×900） | 201 ×2，质检通过 |
| 状态推进 | `draft` → `ready`（state_version 3） |
| 启动分析 | 202 → **`blocked_config`** |
| 读取报告 | 409 `REPORT_NOT_READY`（拒绝伪造） |
| 顾问提问（带 Bearer） | 200，`disclaimer: true` |

**诚实性约束验证通过**：未配置 `DEEPSEEK_API_KEY` 时，任务进入 `blocked_config`，界面标签为「AI 模型服务待接入」，报告接口返回 `REPORT_NOT_READY` **不生成任何伪造报告**。符合冻结文档 §2.5。

**契约对齐验证**：
- 问卷端点返回 **8 题**，对齐 `DiagnosisQuestion[]`
- `home/overview` 返回完整 `HomeOverview`（user/latestReport/checkin/milestones）
- 顾问降级回复 `productIds: []`（不点名商品）、`disclaimer: true`、文本明示「本次为内置规则建议，未调用在线大模型」

---

## 4. 失败项定位与处置

| 项 | 状态 | 处置 |
|---|---|---|
| remote 冒烟 403（`user_key=smoke`） | **已修复** | 改为 `"anonymous"`（与前端一致），复跑 10/10 |
| 照片质检 fail（320×240） | **非缺陷** | 质检逻辑正确拦截低分辨率；改用 1200×900 通过 |
| start 409（draft 不能启动） | **非缺陷** | 状态机要求照片质检通过 + 问卷齐备；补齐后进入 ready |
| 报告 409 `REPORT_NOT_READY` | **预期行为** | 诚实性约束：无模型配置不产出报告 |
| phase8 记录 6 项未通过 | **基线既有** | 测试代码本轮未改；探测的是 `/advisor/chat|consult` 旧路径名，实际端点为 `/advisor/messages`；phase8 断言为记录式，不影响 10 passed |
| web-admin EBADENGINE | **环境约束** | `@vueuse/shared@15` 需 node≥22，当前 v20；构建仍成功 |
| Mimosa scanner_enobufs | **工具限制** | 提交时扫描器缓冲区不足未得完整结论，按兼容策略放行；**不得据此宣称项目安全**，需重跑完整审计 |

---

## 5. 遗留事项（如实列出，未完成）

1. **apps/client、apps/admin 不在本轮六人分工**（E 仅覆盖 `apps/web`），未做 remote 接线与构建验证。
2. **`apps/web-user-center`、`apps/ai-web` 未构建**（无 node_modules，本轮未列入验收）。
3. **视觉模型适配器未实现**（D 仅做 KB 统一）。
4. **F 提的 4 个 P2 未修复**（下轮 P1 候选）：
   - `/auth/demo` 无 IP 限流
   - `/user-center/phone/send-code|bind` 缺 IP 限流（短信轰炸面）
   - `uc_reports` 规则投影无对外标注（撞"不得冒充 AI 输出"红线）
   - 个人中心无法删单条报告且删除不级联派生报告
5. **商品仍为虚构演示品牌**（`DEMO-P-*`，`registration_status: demo_placeholder`），`purchase_url` 被 DB 约束与校验规则刻意禁止。站点内跳转与"演示商品无购买链接"诚实标注已由 G 落实；接真实商品需用户授权决策。
6. **真实 LLM 链路未端到端验证**（无 `DEEPSEEK_API_KEY`），仅验证了规则降级与 `blocked_config`。B 已用 `httpx.MockTransport` 在单测层验证请求构造。
7. **Mimosa 完整安全审计待重跑**（本次 `scanner_enobufs`）。
8. **`pytest tests` 全局一把跑不可行**（架构既有约束），验收必须分目录。

---

## 6. 回滚节点

| 节点 | commit | 说明 |
|---|---|---|
| 合并前基线 | `25cf367` | Round 2 起始点，接口冻结文档入库处 |
| 分批合并点 | `88be68b` → `0f1e62f` → `f395519` → `375c838` → `b121a2b` → `1c0e7af` → `4a2ff4a` | 每 Agent 独立合并提交，可单独 revert |
| 本轮验证前 | `84eee6b` | 全部六路合入、文档校准完成 |
| 集成终态 | 见 `docs/round2/INTEGRATION_REPORT.md` 所在提交 | 本报告提交 |

回滚方式：`git revert <merge-commit>` 或 `git reset --hard 25cf367`（整轮回退）。

---

## 7. 关于"不得部署生产"

本轮**未执行任何生产部署动作**。所有操作限于本地 `127.0.0.1`、本地 PG/Redis、本地构建产物。生产部署需用户明确确认后另行执行。
