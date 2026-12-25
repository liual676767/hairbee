# 发小蜜 HairBee 2.0 · 集成与合并计划（INTEGRATION_PLAN）

> 本文件定义第五阶段如何把三个并行分支合成一个可发布的 `main`，以及每一步的验收标准。
> 前置：第一阶段（本分支）已产出 `PAGE_AUDIT.md`、`DESIGN_BASELINE.md`、`FILE_OWNERSHIP.md`、`COMPONENT_CONTRACTS.md`。

---

## 1. 依赖顺序（不可并行的地方）

```text
第一阶段（基线，已完成）
  │  令牌 + 契约 + 所有权
  ▼
Agent A：组件与令牌层（commit 1）          ← 阻塞 B、C 的最终视觉
  │  10 个 Hb* 组件 + base.scss + tokens
  ▼
B、C 基于 A 的 commit 1 建 worktree 并 rebase
  │
  ├─ Agent A：首页/品牌（commit 2）
  ├─ Agent B：检测/报告
  └─ Agent C：商城/顾问/个人中心
        │
        ▼
第五阶段：合并 → 统一 → 回归 → 部署
```

**关键决策**：B、C 不等 A 的页面，只等 A 的**组件层**。这样三者并行度最高，且 B/C 不会因为 A 的组件签名变化而返工。

若 A 的组件层无法在合理时间内交付，主控干预：由主控代为交付组件层（因为契约已冻结，实现只需照契约写）。

---

## 2. 合并顺序

```bash
git checkout feature/ui-integration   # 从 feature/ui-audit-baseline 切出
git merge --no-ff feature/ui-home         # 1. 组件 + 首页
git merge --no-ff feature/ui-detection    # 2. 检测 + 报告
git merge --no-ff feature/ui-commerce     # 3. 商城 + 个人中心
```

**为什么是这个顺序**：A 提供组件与令牌底座，必须先落地；B 的图表组件独立、依赖最少，紧随其后；C 的体积最大、页面最多，最后合并且有最多机会复用 A/B 的成果。

**禁止**：`git merge -X ours/theirs`（会静默丢改动）、`git checkout <branch> -- .`（整目录覆盖）。

---

## 3. 冲突处理规则（按优先级）

### 3.1 冲突分类与裁决

| 冲突文件 | 裁决 |
|---|---|
| `apps/client/src/styles/tokens.scss` / `base.scss` | 以 A 为准；B/C 的新增样式**迁移到各自页面的 `<style scoped>`** |
| `apps/client/src/components/Hb*.vue` | 以 A 为准；若 B/C 声称修复了组件缺陷，逐行评审后手工合并 |
| `apps/client/src/types/index.ts` | 无人应改；若被改，**回退该文件的改动**并在 `CHANGE_REQUESTS.md` 记录违规 |
| `apps/web/src/styles/global.css` / `editorial.css` | 以 A 为准；B/C 的新增样式迁移到视图的 `<style scoped>` |
| `apps/web/src/router.ts` | 只有 A 可改；B/C 若新增路由视为违规 |
| `package.json`（任一） | 逐项检查新增依赖；**未在变更申请中批准的依赖一律删除** |
| `docs/**`（非 `ui-upgrade/`） | 以 main 原文为准，不采纳任何 Agent 对既有文档的改写 |

### 3.2 冲突记录格式

每个冲突必须在 `docs/ui-upgrade/MERGE_LOG.md` 记录：

```markdown
## C-<序号> · <文件>
- 冲突类型：内容冲突 / 双方新增 / 一方删除
- 涉及提交：A `abc1234` / B `def5678`
- 冲突原因：<为什么双方都改了这里>
- 解决方式：采用 A 的实现 + 手工移植 B 的 <具体片段>
- 验证：合并后 `npm run build` 通过 / 截图核对
```

---

## 4. 合并后的统一动作（主控执行）

### 4.1 视觉一致性修复

合并后必须做一遍「跨页对照」，因为三个 Agent 各自只看到自己范围内的页面：

1. 同一组件在不同页面的呈现是否一致（按钮高度、卡片圆角、标签字号）。
2. 首页 → 检测 → 报告 → 商城 → 个人中心 的连贯性：标题字号是否递减合理、配色是否跳变。
3. 演示横幅是否在**所有**数据页出现（遗漏的补上）。
4. 底部 tab 是否在**所有** tab 页出现且不遮挡内容。

### 4.2 令牌收口

```bash
# 合并后统计硬编码色值，目标：client ≤ 10 处、web ≤ 20 处（允许 rgba 与图片路径）
grep -rhoE '#[0-9A-Fa-f]{6}\b' apps/client/src/pages apps/web/src/views | sort -u | wc -l
```

未达标则主控直接修（此时代码已合入，主控有权改任何文件）。

### 4.3 演示标注核对

逐页确认 `COMPONENT_CONTRACTS.md §5` 的三条：

- `AnalyzingView.vue` 有「当前为演示进度，非真实模型推理」。
- `AdvisorView.vue` 有「当前为规则回复（演示），未接入大模型」。
- 所有评分/匹配度数值旁有「规则推导」说明。

---

## 5. 回归测试矩阵（主控执行，逐项记录真实结果）

| # | 命令 | 工作目录 | 通过标准 | 失败处理 |
|---|---|---|---|---|
| T1 | `npm run type-check` | `apps/client` | 0 error | 阻断合并，退回对应 Agent |
| T2 | `npm run test` | `apps/client` | 全部通过 | 同上 |
| T3 | `npm run build:h5:demo` | `apps/client` | exit 0 | 同上 |
| T4 | `npm run build:mp-weixin` | `apps/client` | exit 0 | 同上（小程序红线） |
| T5 | `npm run typecheck` | `apps/web` | 0 error | 同上 |
| T6 | `npm run build` | `apps/web` | exit 0 | 同上 |
| T7 | `npm run qa:capture` | `apps/web` | 页面 `bad=0 clip=0 err=0` | 记录问题页，修复后重跑 |
| T8 | `npm run qa:e2e` | `apps/web` | 全部 ✓ | 同上 |
| T9 | `npm run build` | `apps/admin` | exit 0（本阶段未改，做基线确认） | 若失败，确认是否被误改 |
| T10 | `pytest -q` | `services/api` | 基线一致 | 见 §6 |
| T11 | 多尺寸渲染 | `apps/web` / client H5 产物 | 320/360/375/390/414/430/768 无溢出无遮挡 | 修复 |

> **诚实性要求**：任何一项无法执行（缺依赖、缺凭据、缺 Docker），必须在 `TEST_REPORT.md` 写明「未验证 + 原因」，**不得标记为通过**。

---

## 6. 后端测试的环境现状

审计时确认：

- `services/api/.venv` 不存在。
- 系统 Python 3.13 未安装 `fastapi` / `sqlalchemy` / `psycopg` / `pytest`。
- PostgreSQL（55432）与 Redis（56379）端口在监听。

因此 `pytest -q` **默认无法执行**。处理策略：

1. 优先尝试用仓库内 `scripts/setup-dev.ps1` 建立 venv（不动全局环境）。
2. 若建立失败，在 `TEST_REPORT.md` 明确记录「后端测试未执行，原因：缺少 Python 依赖」，并在 `FINAL_REPORT.md` 的「尚未完成事项」列出。
3. **禁止**用「前端测试通过」代替「后端测试通过」。

---

## 7. 部署门槛

合并进 `main` 前必须同时满足：

1. T1–T8 全部通过（或明确记录未验证原因）。
2. T11 通过。
3. §4.1 / §4.2 / §4.3 三项检查通过。
4. **`git push` 能通过 Mimosa 安全门禁**（见 §8）。

部署只由 `main` 的 push 触发 `.github/workflows/deploy-pages.yml`（`VITE_API_MODE=mock` 构建 `apps/web` 到 Pages）。

**部署后核验**（必须做，不得假设成功）：

1. 等待 GitHub Actions 的 `build` + `deploy` job 均为 success。
2. 打开 `https://liual676767.github.io/hairbee/`，用无头浏览器抓取首屏，确认：
   - 无白屏；
   - 主标题为「懂你的发质，选对每一次洗护。」；
   - 主按钮为「立即检测发质」；
   - 底部 tab 正常；
   - 控制台无 `pageerror`。
3. 把截图与结论写入 `FINAL_REPORT.md` 的「部署结果」。

---

## 8. 部署链路的已知阻塞（必须在第五阶段前解决）

`git push` 被 Mimosa 安全门禁拦截，实测：

```text
$ git push --dry-run origin feature/ui-audit-baseline
Mimosa L3 在 push 前发现 20 个高危、7 个低危，最高等级 high
```

**命中的文件**（按性质分类）：

| 性质 | 文件 | 说明 |
|---|---|---|
| 真实可修 | `services/api/scripts/integration_ui_e2e.py` | 已有 `shell=True` 两处、未校验日志路径、`wait_up` 接受任意 URL |
| 真实可修 | `services/api/scripts/integration_smoke.py` | 硬编码 stub 密钥、`wait_up` 无回环校验 |
| 真实可修 | `services/api/tests/phase8_e2e/harness.py` | 硬编码 stub 密钥、`wait_http` 无回环校验 |
| 真实可修 | `services/api/tests/ai/conftest.py` | 硬编码 `test-text-key` 等 |
| 真实可修 | `services/api/tests/foundation/conftest.py` | `TRUNCATE TABLE {table_sql}` 字符串拼接（表名来自 ORM metadata，实际安全，但扫描器判为注入） |
| **需要决策** | `services/api/app/core/config.py` | `DEFAULT_ADMIN_PASSWORD` / `DEFAULT_DEMO_PASSWORD` 是**开发默认值**，且被生产加固逻辑当作「弱值哨兵」使用（`if self.ADMIN_BOOTSTRAP_PASSWORD == DEFAULT_ADMIN_PASSWORD: problems.append(...)`）。删除或改为随机值会**破坏生产环境拒绝启动的保护** |
| **需要决策** | `services/api/app/user_center/seed_service.py` | `DEMO_PASSWORD` / `SECOND_PASSWORD` 为用户中心演示种子账号的固定口令，被 `docs/handover/05-user-center.md` 与 E2E 依赖 |

**处理原则**：

- 「真实可修」的 5 个文件按 `integration_smoke.py` 已有的加固范式（随机密钥 + 回环断言 + `shell=False` + 路径断言）统一处理。
- 「需要决策」的 2 个文件**不得为了过扫描而破坏生产保护**。应改为：
  - 把哨兵值下沉为**不可用于登录的常量**（如 `_DEFAULT_ADMIN_PASSWORD_SENTINEL = "..."; ` 仅用于比较，且在实际赋默认值时改为 `""` 并在开发环境启动时随机生成一次性口令打印到日志）。
  - 种子账号改为从环境变量读取，未配置时**不创建**，并在文档中写明。
- 若门禁机制本身支持「已审阅豁免」，优先使用豁免并在 `FINAL_REPORT.md` 记录豁免理由；**不得伪造修复**。

> 这一项是第五阶段能否真正上线的前提。若无法在本次解决，必须如实报告「代码已完成但无法部署，原因：安全门禁」，不得声称已上线。

---

## 9. 交付物清单（第五阶段）

```text
docs/ui-upgrade/
├── PAGE_AUDIT.md            （第一阶段）
├── DESIGN_BASELINE.md       （第一阶段）
├── FILE_OWNERSHIP.md        （第一阶段）
├── COMPONENT_CONTRACTS.md   （第一阶段）
├── INTEGRATION_PLAN.md      （第一阶段，本文件）
├── MERGE_LOG.md             （第五阶段）
├── FINAL_REPORT.md          （第五阶段）
├── CHANGELOG.md             （第五阶段）
├── TEST_REPORT.md           （第五阶段）
└── SCREENSHOT_INDEX.md      （第五阶段）
```

每个 Agent 的交接文档：`docs/ui-upgrade/handover/{home,detection,commerce}.md`，必须包含：

- 完成内容 / 修改文件 / 新增文件 / 删除文件
- Commit SHA 列表
- 测试结果（命令 + 真实输出摘要）
- 截图目录
- 已知问题
- 依赖其他分支的事项
