# Round 2 进度看板（Agent F 维护）

> 本文件由 **Agent F（质量与安全，独立验证者）** 维护，用于汇总并行开发期各 Agent 的分支与交付状态。
> 更新时间：2026-12-25（F 本轮收尾时）
> 数据来源：`git worktree list` + 各 worktree `git status --short` + `git log`（**实测，非推测**）

---

## 1. 分支与交付状态

| Agent | 分支 | worktree | 当前 HEAD | 工作区 | 交付状态 | F 的验证结论 |
|---|---|---|---|---|---|---|
| 基线 | `feat/wechat-miniprogram` | `D:\workbuddy-hairbee` | `25cf367` | 干净 | — | 作为本轮所有 Agent 的起点，已验证可跑全部既有套件 |
| A 后端补口 | `feature/A-backend-gaps` | `D:\hairbee-wt\A` | `25cf367` | 干净 | **未开始**（无新 commit） | 无可复审产出；`/home/overview`、`/questionnaire` 端点不存在，F 契约测试对应项 **SKIP** |
| B AI 顾问 | `feature/B-advisor-ai` | `D:\hairbee-wt\B` | `25cf367` | 干净 | **未开始**（无新 commit） | 无可复审产出；`/advisor/messages` 不存在，F 契约测试对应项 **SKIP** |
| C 小程序 | `feature/C-miniprogram` | `D:\hairbee-wt\C` | `25cf367` | 干净 | **未开始**（无新 commit） | 前端，F 本轮无自动化验证；合并后需看 `npm run build:mp-weixin` 与 mock 模式不变的证据 |
| D 知识库统一 | `feature/D-kb-unify` | `D:\hairbee-wt\D` | `25cf367` | 干净 | **未开始**（无新 commit） | 无可复审产出；`knowledge.py` 仍为基线实现。F 已复核基线降级标注（`ai/knowledge.py:4-5,122-123`）符合诚实性约束 |
| E Web 前端 | `feature/E-web-remote` | `D:\hairbee-wt\E` | `25cf367` | 干净 | **未开始**（无新 commit） | 前端，F 本轮无自动化验证 |
| **F 质量与安全** | `feature/F-qg` | `D:\hairbee-wt\F` | 见 §2 | 干净（本地根 `.env` 已 gitignore） | **已完成** | 见 §3 |

> 结论时点说明：F 收尾时 A~E 五个 worktree 均无任何未推送 commit、无未提交改动，全部停在基线 `25cf367`。
> 因此本轮 F 只能完成「基线安全复审 + 回归基线复核 + 契约测试骨架落盘」；**跨 Agent 契约的真实断言须待主控合并后重跑**。

---

## 2. Agent F 本轮 commit 清单（`feature/F-qg`）

| # | commit | 类型 | 内容 |
|---|---|---|---|
| 1 | `027d2ae` | test(f) | 新增 `tests/round2`：conftest（独立库 `hairbee_f_round2_test` + 自建表 + SKIP 机制）+ `test_contracts.py`（信封双形态、S1、S3、auth/me、上传安全） |
| 2 | `d1f3fd5` | test(f) | 补诚实性约束契约：无模型密钥必须 `blocked_config` 且不产出报告；投影必须标注 `deterministic-projection/v1` |
| 3 | `251cb6f` | docs(f) | `docs/verification/round2/security-review.md`：S1~S11 逐项复核 + 上传/限流/日志/伪造AI/IDOR + 7 项待合并复核 |
| 4 | `8f314e3` | docs(f) | `docs/verification/round2/test-runs.md`：五套测试真实命令与原始输出（含 phase8 环境阻塞与 6 项内部未通过原文） |
| 5 | `de39cac` | docs(f) | `docs/round2/F_REPORT.md`：13 条问题清单（0 P0 / 1 P1 / 4 P2 / 8 P3） |
| 6 | 本次 | docs(f) | `docs/round2/PROGRESS.md`（本文件） |

---

## 3. F 的验证结论摘要

### 3.1 回归基线（本轮实测，全部无回退）

| 套件 | 基线 | 实测 | 结论 |
|---|---|---|---|
| `tests/foundation` | 23 | **23 passed** | 无回退 |
| `tests/ai` | 57 | **57 passed** | 无回退 |
| `tests/recommendation` + `test_user_center.py` | 148 | **148 passed** | 无回退 |
| `tests/phase8_e2e` | 10 | **10 passed** | pytest 层无回退（内部 6/231 检查点未通过，属既有缺口，非回归） |
| `tests/round2`（新增） | — | **21 passed / 6 skipped / 0 failed** | 只 pass/skip，符合验收 |

### 3.2 安全复审结论

- **S1~S11 全部在 HEAD 真实生效**，无「文档写了代码没做」。关键项：统一入口下 AI 接口强制 Bearer + 归属校验（S1）、推荐接口强制登录且 user_key 绑定（S3）、XFF 不被无条件信任（S5）、生产环境配置强制校验（S7）。
- **上传链路无实质缺陷**：体积 / 声明类型 / 真实格式 / 像素上限 / 重编码去元数据 / 服务端生成路径，六重防护齐全。
- **「不伪造 AI 输出」实测成立**：无密钥时 `state=blocked_config`、`error_code=MODEL_NOT_CONFIGURED`、`missing_services=['text','vision']`、错误文案含「未调用任何模型」，且 `GET /report` 返回 409，不产出任何报告内容。
- **IDOR 抽查 10 个资源全部通过**（个人中心报告/对比/趋势/收藏、AI 分析及其照片/报告、推荐快照、ops、admin/recommendation、auth/me）。
- **日志脱敏完整**（密钥/手机号/邮箱/异常栈），唯一问题是 `X-Request-ID` 未校验即回显（P3-6）。

### 3.3 发现的问题（详见 `docs/round2/F_REPORT.md`）

| 等级 | 数量 | 要点 |
|---|---|---|
| P0 | 0 | 无可被未授权利用以读他人数据/伪造报告/提权的缺陷 |
| P1 | 1 | `tests/phase8_e2e` 依赖**仓库根** `.env`，worktree 内必然 `SystemExit`；需主控补冻结文档（F 已本地临时处置） |
| P2 | 4 | `/auth/demo` 无限流；手机号验证码端点缺 IP 限流；`uc_reports` 规则投影无对外标注；个人中心无单条报告删除且删除不级联派生报告 |
| P3 | 8 | phase11 修复记录缺失、请求体校验先于鉴权、反向代理下限流桶共享、敏感授权 fail-open、无病毒扫描、X-Request-ID 未校验、ops 断言形状不符、推荐/知识库无限流 |

### 3.4 环境/工具链发现（供全体参考）

1. **E-1**：phase8 harness 读仓库根 `.env`（`harness.py:42,73-75`），worktree 只有 `services/api/.env` → 所有 Agent 复跑 phase8 都会失败。F 在 `D:\hairbee-wt\F\.env` 建本地文件（gitignored）后才跑通。
2. **E-2**：当前 FastAPI 版本把 `include_router` 结果包装为 `_IncludedRouter`，`[r.path for r in app.routes]` 得到空集。F 的路由探测改为「递归展开 + `app.openapi()` 兜底」；提醒后续 Agent 勿用扁平遍历。
3. **E-4**：`RECO_TEST_DATABASE_URL` 与 `TEST_DATABASE_URL` 必须同时指向同一库，否则 recos 会在公共库建 `reco_test_xxx` schema（污染）。

---

## 4. 合并期建议动作（给主控）

1. 先处理 **P1-1**（在 `INTERFACE_FREEZE.md` §4.2 补「worktree 根目录需放置 `.env`」），否则每个 Agent 的 phase8 复跑都会卡住。
2. 按冻结文档 §8 顺序合并：D → B → A → C → E → F。
3. **每合一个 Agent 就跑一次 `pytest tests/round2 -q`**：SKIP 转 PASS 的数量即该 Agent 是否真接上冻结契约的直接指标。
   - 合并 B 后预期：`test_advisor_messages_contract`、`test_advisor_empty_text_rejected` 由 SKIP → PASS
   - 合并 A 后预期：`test_home_overview_contract`、`test_questionnaire_contract` 由 SKIP → PASS
   - 合并 D 后预期：`test_knowledge_search_evidence_contract` 由 SKIP → PASS（前提：测试库已导入并发布 kb 数据）
4. 全部合并后完整复跑：foundation 23 / ai 57 / reco+uc 148 / phase8_e2e 10 / **round2 27 passed 0 skipped**。
5. 合并 `main.py`（共享文件）时确认：`unified_ai_guard` 仍在 `ai_router` 之前、`ai_require_auth`/`reco_require_identity` 置位块未被覆盖 —— F 的 `test_s1_*` / `test_s3_*` 会自动回归这一点。

---

## 5. 本文件的更新约定

- 本文件**只由 Agent F 在验证后更新**，记录「实测到的事实」，不记录推测。
- 状态口径：`未开始`（无 commit）/ `进行中`（有 commit 未交付说明）/ `已交付待验证`（有 commit + 交付说明，F 尚未跑）/ `已验证`（F 跑过对应套件并给出结论）。
- 若其他 Agent 合入新 commit，请由主控通知 F 重跑并更新本表。
