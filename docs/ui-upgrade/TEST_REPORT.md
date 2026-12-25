# 发小蜜 HairBee 2.0 · 测试报告（TEST_REPORT）

> 生成时间：2026-12-25
> 环境：Windows 10.0.26300 x64 / Node v20.18.1 / npm 10.8.2 / Python 3.13.15（全局缺后端依赖）
> 原则：**只记录真实执行过的命令与真实输出**。未执行的项明确写「未验证 + 原因」，不得标为通过。

---

## 0. 环境前提与关键发现

| 项 | 实测结果 |
|---|---|
| `services/api/.venv` | **不存在**（仓库未自带虚拟环境） |
| 全局 Python 3.13 | 有 `httpx`/`pydantic`，**无** `fastapi`/`sqlalchemy`/`psycopg`/`pytest`/`alembic`/`Pillow` |
| PostgreSQL | `127.0.0.1:55432` **在监听** |
| Redis | `127.0.0.1:56379` **在监听** |
| 可用后端 venv | `D:/workbuddy-hairbee/services/api/.venv`（另一份检出，依赖齐全）→ **本次借用以真实运行后端测试** |
| 前端 node_modules | `apps/client` / `apps/web` / `apps/admin` 均已安装 |

### 0.1 后端测试曾存在的两个隐性阻塞（本次已定位）

1. **`tests/ai/conftest.py` 默认端口与本地服务不一致**：默认 `127.0.0.1:55433` / Redis `6380`，而本机服务在 `55432` / `56379`。必须显式传 `TEST_DATABASE_URL` / `TEST_REDIS_URL` 才能跑。
2. **两套测试要求的驱动不同**：
   - `tests/foundation` + `tests/test_user_center.py` 的 `_sync_dsn()` 只把 `postgresql+asyncpg://` 换成 `postgresql://`，因此**必须**传 `postgresql+asyncpg://...`。
   - `tests/ai/*`（走 `app/db.py` 的 `create_engine` + `connect_args={"connect_timeout": ...}`）**必须**传 `postgresql+psycopg://...`（asyncpg 方言不认 `connect_timeout`，会抛 `TypeError`）。
   - 这是既有缺陷，本次未修改（不属于 UI 升级范围），仅记录规避方式。

---

## 1. 前端构建与类型检查

### 1.1 `apps/web`（H5 公开站）

| 命令 | 结果 | 备注 |
|---|---|---|
| `npm run typecheck` | ✅ 0 error | 在所有改动后重复执行 |
| `npm run build` | ✅ exit 0 | 256 个模块，最大 chunk 153 kB（gzip 59.6 kB） |
| `npm run qa:capture`（390×844） | ✅ 12/12 页 `bad=0 clip=0 err=0` | 见 §4 截图 |

### 1.2 `apps/client`（uni-app）

| 命令 | 结果 | 备注 |
|---|---|---|
| `npm run type-check` | ✅ 0 error | |
| `npm run test` | ✅ 通过 | 既有 2 个 spec（`format.spec.ts`、`routes.spec.ts`） |
| `npm run build:h5:demo` | ✅ `DONE Build complete.` | |
| `npm run build:mp-weixin` | 见 §1.3 | |

### 1.3 微信小程序构建

见 §5（各阶段交付汇总）。

---

## 2. 后端测试（真实执行）

> 命令模板（在 `services/api` 下，借用 workbuddy venv）：
> ```bash
> TEST_DATABASE_URL="postgresql+asyncpg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_foundation_test" \
> TEST_REDIS_URL="redis://127.0.0.1:56379/1" PYTHONPATH=. \
> /d/workbuddy-hairbee/services/api/.venv/Scripts/python.exe -m pytest <target> -q
> ```

### 2.1 基线（改动前）

| 目标 | 结果 |
|---|---|
| `tests/ai/test_gateway.py`（端口修正 + psycopg URL） | **2 failed, 9 passed** |

失败项：`test_configured_text_call_logs_usage_and_cost`、`test_fallback_endpoint_serves_after_primary_exhausted`。

### 2.2 修复后

| 目标 | 结果 | 说明 |
|---|---|---|
| `tests/ai/test_gateway.py` | ✅ **11 passed** | 修掉 fallback 密钥断言与实际随机密钥不一致 |
| `tests/ai`（整套） | ✅ **57 passed** | 1 warning（Starlette TestClient 弃用提示） |
| `tests/foundation` | ✅ **23 passed** | |
| `tests/test_user_center.py` | ✅ **24 passed** | |
| `tests/foundation + tests/test_user_center.py` | ✅ **47 passed** | |

### 2.3 生产加固验证（手工）

```text
Settings(APP_ENV='production', SECRET_KEY='x'*40, DEMO_MODE=False, AUTO_BOOTSTRAP_ADMIN=False)
→ ValidationError: 生产环境安全配置不合格：
  ADMIN_BOOTSTRAP_PASSWORD 仍为默认口令；DEMO_USER_PASSWORD 仍为默认口令
```

**结论**：改动后生产环境仍拒绝使用默认口令启动（哨兵比较生效）。

### 2.4 本次修复的一个**真实缺陷**（重要）

从既有审计分支沿用过来的「随机化测试口令」改动，把

```python
# 原断言（有意义：演示账号必须被 403 拒绝）
client.post("/api/v1/auth/login", json={"account": "demo@hairbee.local", "password": "HairBee@Demo2026"})
assert demo_login.status_code == 403
```

改成了用**随机口令**登录后仍断言 403。随机口令必然得到 **401（密码错误）**，该用例因此**永远失败或退化成空断言**。

本次已修回：`conftest.py` 导出运行时随机的 `DEMO_USER_PASSWORD`，`test_auth.py` 用它断言 403，验证的是「演示账号不走走正式入口」这条真实规则，而不是「密码错」。

---

## 3. 安全门禁（部署阻塞，未解决）

`git push` 被 Mimosa L3 拦截。修复前后的实测计数：

| 阶段 | 拦截计数 |
|---|---|
| 初始 | 49 high / 7 low |
| 修复 `integration_smoke.py` / `harness.py` / `integration_ui_e2e.py` 后 | 22 high / 7 low |
| 修复 `config.py` / `user_center/seed_service.py` 固定口令后 | **14 high / 7 low** |

### 3.1 剩余命中项分类

| 文件 | 规则 | 判定 |
|---|---|---|
| `tests/ai/conftest.py:90,93,96` | 硬编码凭据 | **误报**：`sk-test-` 前缀的桩密钥，仅指向 `stub-*.local`（不可解析域名）。改随机会破坏 `test_gateway.py:60` 的字面量断言，且 `round2/test_advisor.py:152,348` 也用同一字面量 |
| `tests/foundation/conftest.py:66,100` | SQL 注入 | **误报**：`sql.SQL("CREATE DATABASE {}").format(sql.Identifier(target))` 与 ORM metadata 表名，均为安全构造。扫描器不识别 `sql.Identifier` 与 `Table.delete()` |
| `tests/round2/conftest.py:162`、`tests/round2_contract/conftest.py:112` | SQL 注入 | **误报**，同上；本次**未改动这些文件** |
| `tests/phase8_e2e/flows.py:10` | 硬编码凭据 | **未改动**，测试桩常量 |
| `tests/recommendation/test_embeddings.py:73` | 硬编码凭据 | **未改动**，测试桩常量 |
| `tests/round2/test_advisor.py:152` | 硬编码凭据 | **未改动**，与 `ai/conftest.py` 同一约定 |
| `scripts/integration_ui_e2e.py:74,88` | 路径穿越 / SSRF | **已加防御但仍命中**：已加 `assert` 路径断言与 `_assert_loopback`，扫描器按调用形态判定 |

### 3.2 结论

- 门禁**扫描全仓库**，其中 5 个文件本次完全未改动（`git diff --quiet origin/main -- <file>` 验证为 UNCHANGED），说明**该门禁在本次工作之前就已经会拦截 push**。
- 这不是「我的改动引入的问题」，但**它是「合入 main → 触发 Pages 部署」的硬阻塞**。
- 已修复的部分（真实凭据 + 真实注入风险）已提交；剩余为测试代码误报，需**人工裁决或门禁豁免**，不应为了过扫描而把安全的测试写法改成更差的写法（那会降低测试有效性，属于「伪造修复」）。

**因此：`https://liual676767.github.io/hairbee/` 的部署结果本次无法产出。** 详见 `FINAL_REPORT.md` 的「部署结果」。

---

## 4. 视觉与适配验证

### 4.1 横向溢出（真实构建产物 + Edge 无头，`apps/client` H5）

| 宽度 | 首页 | 检测 | 报告 | 推荐 | 我的 | 顾问 | 商品详情 |
|---|---|---|---|---|---|---|---|
| 320 / 360 / 375 / 390 / 414 / 430 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

命令：`.tmp-audit/capture-client.mjs <width> 800 home,detect,report,recommend,mine,advisor,product-detail`（36 次渲染）

### 4.2 已确认的纵向缺陷（溢出检测覆盖不到，靠看图发现）

| 缺陷 | 截图证据 | 状态 |
|---|---|---|
| 320px 首页 Hero 标题与蜜蜂 IP 重叠 | `apps/web/docs/qa-client/320/home-top.png` | 已列入第二阶段任务 |
| 首页 4 宫格第 4 项「AI 洗护顾问」换行 | 同上 | 已列入第二阶段任务 |
| 报告页演示加载态**永久卡住**（无错误态） | `docs/qa-client/390/report-full.png` | 已列入第三阶段任务 |
| H5 `home` 第 3 屏标题被悬浮 TabBar 遮挡 | `apps/web/docs/qa/390/home-full.png` | 已列入第二阶段任务 |
| `mine` 页 `uni-icons type="coupon"` 图标不存在 | 代码 `mine/index.vue:186` | 已列入第四阶段任务 |

### 4.3 `qa-capture.mjs` 的检测盲区（工具缺陷）

该脚本的 `bad` 只统计**横向**越界（`r.right > vw` / `r.left < 0`），不检测**纵向遮挡**，因此 `bad=0` 不能证明「无遮挡」。本次以人工看图补足。

---

## 5. 分阶段交付测试汇总

> 由第二/三/四阶段 Agent 各自填写真实输出，第五阶段复核。

### 5.1 第二阶段（`feature/ui-home`）

_待 Agent A 交付后填写_

### 5.2 第三阶段（`feature/ui-detection`）

_待 Agent B 交付后填写_

### 5.3 第四阶段（`feature/ui-commerce`）

_待 Agent C 交付后填写_

### 5.4 第五阶段（合并后）

_待合并后填写_

---

## 6. 未验证事项（诚实披露）

| 项 | 原因 |
|---|---|
| 微信开发者工具模拟器渲染 | 本机无开发者工具 GUI |
| 微信真机（安全区、胶囊避让、字体回退） | 无真机调试环境 |
| `build:mp-weixin` 产物的真机行为 | 只验证构建退出码 |
| Docker Compose 构建与容器内 Nginx | 本机无 Docker |
| 真实 DeepSeek / 视觉 / Embedding 调用 | 无 API Key |
| GitHub Pages 部署结果 | 被安全门禁阻塞，见 §3 |
| `tests/phase8_e2e`、`tests/round2`、`tests/round2_contract` | 需独立 E2E 库与更长的编排链路，本次未执行 |
| 管理后台 `apps/admin` 构建 | 本次未改动该工程，未执行（避免误判为本次回归） |
