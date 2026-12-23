# 测试报告（TEST_REPORT）

> 测试时间：2026-12-23 19:20 – 20:28（北京时间）
> 测试环境：Windows（win32）、Python 3.12 虚拟环境、Node.js + npm、PostgreSQL 16 + pgvector 0.6.2（`127.0.0.1:55432`）、Redis 5.0.14（`127.0.0.1:56379`）
> 原则：所有结果均为本机真实执行输出；未执行的项目明确标记「未验证」，不伪造通过。

---

## 1. 结果总览

| 测试项 | 命令 / 方式 | 结果 | 状态 |
|---|---|---|---|
| 后端依赖安装 | `uv pip install ...` / `requirements-dev.txt`（已导出 `requirements.lock.txt`） | 安装成功，Python 3.12 | 通过 |
| 数据库迁移升级 | `alembic upgrade head`（开发库与测试库） | `04145425efcc` → `3840f8f1b1ab (head)` | 通过 |
| 数据库迁移回滚与重放 | 在专用测试库 `hairbee_foundation_test` 执行 `downgrade base`、`upgrade head`、插入管理员刷新令牌后 `downgrade -1` 再 `upgrade head` | 全链路无错误；回滚仅清除非用户刷新会话 | 通过 |
| 后端 pytest 接口测试 | `cd services/api && .venv/Scripts/python.exe -m pytest -q` | **23 passed, 1 warning in 72.24s**（此前多次复跑 68.24s / 87.71s / 96.38s 均全通过） | 通过 |
| 前端 Vitest 单元测试 | `cd apps/client && npm run test`（`vitest run`） | **Test Files 2 passed (2)，Tests 8 passed (8)** | 通过 |
| 用户端 TypeScript 检查 | `cd apps/client && npm run type-check`（`vue-tsc --noEmit`） | 0 错误退出 | 通过 |
| 用户端 H5 生产构建 | `cd apps/client && npm run build:h5` | `DONE Build complete.`，输出 `dist/build/h5` | 通过 |
| 微信小程序编译 | `cd apps/client && npm run build:mp-weixin` | `DONE Build complete.`，`dist/build/mp-weixin/app.json` 页面数实测 **42** | 通过 |
| 管理后台类型检查与构建 | `cd apps/admin && npm run build`（`vue-tsc --noEmit && vite build`） | 构建成功，0 类型错误 | 通过 |
| Docker Compose 配置校验 | Python `yaml.safe_load(open('docker-compose.yml'))` | 5 个服务（postgres、redis、api、client、admin）、2 个卷解析正常 | 通过（仅语法） |
| Docker Compose 容器构建与运行 | `docker compose up -d --build` | 本机 `docker: command not found`，未安装 Docker | **未验证** |
| 微信开发者工具实机模拟器 | 导入 `dist/build/mp-weixin` | 本机未启动微信开发者工具 GUI；已验证编译产物完整 | **未验证（编译已过）** |
| 后端服务启动与健康检查 | `uvicorn app.main:app --host 127.0.0.1 --port 8010` + `GET /health/ready` | `status: ok`，DB ok，pgvector `0.6.2` ok，Redis `PONG` | 通过 |
| 前端开发服务与代理 | `5173`（H5）、`5174`（Admin）curl 与代理 `/api/v1/meta/config` | 两端口 HTTP 200，代理返回 `code:0` | 通过 |
| 浏览器端到端冒烟（仓库脚本） | `services/api/.venv/Scripts/python.exe tests/e2e/browser_smoke.py` | **6 组断言全部 PASS，pageerror = 0** | 通过 |
| 实时 HTTP 接口冒烟（curl/httpx 打 8010） | 16 项请求断言（见第 4 节） | 全部符合预期状态码与业务码 | 通过 |

> 测试库隔离改进记录：初版 `conftest.py` 使用 `hairbee_test` 且清理 `public` 下所有非 Alembic 表。发现共享库风险后已改为专用库 `hairbee_foundation_test`（不存在自动创建并启用 `vector`），只清理 `Base.metadata.sorted_tables` 中的本模块表、Redis 只删除 `hairbee:rl:*` 键。修改后完整跑通 23 passed。

---

## 2. 后端 pytest 覆盖明细（23 项）

测试文件：`tests/test_health.py`、`test_auth.py`、`test_users.py`、`test_admin.py`、`test_security.py`。

- 健康与元信息：`/health/live`、`/health/ready`（DB/pgvector/Redis 就绪检查）、`/api/v1/meta/config` 演示特性开关、`X-Request-ID` 请求头透传/生成与响应体 `request_id` 一致。
- 注册与登录：正常手机号注册（密码 bcrypt 哈希、不返回明文哈希）、重复账号 `409/40900`、未同意隐私政策/弱密码 `422/42200`、密码登录成功、错误密码 `401/40100`。
- 演示模式隔离：演示一键登录返回 `is_demo=true`、`user_no=HXDEMO0001`；演示账号走普通密码入口被拒绝；`DEMO_MODE=false` 时演示登录与演示刷新返回 `403/40310`；非演示账号访问 `/demo/overview` 返回 `403`；演示快照带 `data_label="演示数据"`。
- 令牌生命周期：访问令牌过期/篡改签名返回 `401`；`refresh` 成功轮换新令牌且旧 `jti` 写入吊销时间；重复使用旧 refresh token 返回 `401/40102`；`logout`（含 `all_devices`）后 refresh 失效。
- 用户资料/偏好/授权/注销：未带令牌 `401`；资料 PATCH 与 PUT 更新并回读一致（含 city=宁夏银川断言）、空 body `422`；偏好预算越界或下限大于上限 `422`、正常偏好保存回读；授权 upsert 与撤回（`granted=false` 写 `revoked_at`）；注销确认文字不符拒绝、密码正确时软删除并吊销令牌。
- 管理后台：管理员登录、`/auth/me` 权限列表、看板统计与 `admin_users` 表真实行数一致（测试断言在清理生命周期种子后按实际创建数计算，例如断言引导管理员存在而非写死错误基数）、用户列表手机号/邮箱脱敏与筛选分页、用户详情 `404`、普通用户令牌访问后台接口 `401`、管理员刷新令牌轮换与旧令牌 `401`、管理员密码错误与连续错误触发 `429` 限流、手机号/邮箱脱敏函数单测。

唯一告警：Starlette `TestClient` 关于 `httpx` 的 `StarletteDeprecationWarning`（FastAPI 0.168.4 自带依赖内部使用），不影响功能与断言。

## 3. 前端 Vitest 覆盖明细（8 项）

- `src/utils/__tests__/format.spec.ts`（6 项）：分转元（整数不带小数、非整数两位小数、空值 `--`）；北京时间转换（UTC `12:00Z` → `20:00`）、非法日期回退；手机号/邮箱掩码；按北京时间早/午/晚问候语切换。
- `src/utils/__tests__/routes.spec.ts`（2 项）：`pages.json` 恰好注册 42 个不重复页面且每个对应 `.vue` 文件非空存在；`TAB_ROUTES` 5 个 tab 互不相同且全部在注册页面内，`ROUTES` 常量也全部指向已注册路由。

## 4. 真实接口冒烟记录（运行中的 8010 端口）

| 检查项 | 实测结果 |
|---|---|
| `GET /health/ready` | 200，`database.ok=true`、`pgvector.version=0.6.2`、`redis.message=PONG` |
| `GET /api/v1/meta/config` | 200，`mode="demo"`，响应含 `request_id` |
| `POST /api/v1/auth/demo` | 200，`user_no=HXDEMO0001`，`is_demo=true` |
| `GET /api/v1/users/me`（携带演示令牌） | 200，`user.is_demo=true` |
| `PUT /api/v1/users/me` `{city:"宁夏中卫"}` | 200，返回 `profile.city="宁夏中卫"` |
| `GET /api/v1/users/me/preferences` | 200，返回 9 个偏好字段 |
| `GET /api/v1/users/me/consents` | 200，返回 4 条演示授权记录 |
| `GET /api/v1/demo/overview` | 200，`data_label="演示数据"` |
| `POST /api/v1/auth/refresh`（正常轮换） | 200，新 access_token 与旧值不同 |
| `POST /api/v1/auth/refresh`（重放旧 refresh） | HTTP 401，`code=40102`（拒绝重用） |
| `POST /api/v1/admin/auth/login`（独立开发库 `hairbee_foundation`） | 200 |
| `GET /api/v1/admin/dashboard/overview` | 200，含 `stats`、`registration_trend`、`recent_users`、`module_status`、`system` |
| `GET /api/v1/admin/users` | 200，`total` 为数据库真实统计值 |
| `GET /api/v1/users/me`（伪造 Bearer 令牌） | HTTP 401，`code=40102`，含 `request_id` |
| `POST /api/v1/auth/register`（非法参数） | HTTP 422，`code=42200` |

## 5. 浏览器端到端与界面检查（Playwright）

脚本：`tests/e2e/browser_smoke.py`（可重复执行，截图输出到 `docs/screenshots/`）。

1. **新访客完整链路**：访问 `/` → 自动进入 `#/pages/onboarding/index` → 点两次「下一步」→「开始体验」→ 隐私政策页勾选 →「同意并继续」→ 登录页 →「一键进入演示账号」→ `#/pages/home/index`，页面断言包含「演示数据」字样。截图：`docs/screenshots/e2e-home.png`。
2. **五栏导航**：依次点击「推荐、检测、报告、我的、首页」，URL 均正确切换到对应 `/pages/<tab>/...` 路由，`wait_for_url` 断言通过。
3. **真实接口联动**：个人资料页点击「保存个人资料」→ 出现「个人资料已保存」；隐私与授权管理页加载并显示「条记录」后端授权记录。
4. **响应式宽度**：在 320、360、375、390、414、430、768px 七种宽度下分别检查「首页、推荐、检测、报告、我的」5 个主页面（共 35 次断言；另早先扩展脚本覆盖登录页共 42 次检查也全为 0 溢出），`document.documentElement.scrollWidth <= clientWidth + 1` 全部成立。
5. **管理后台链路**：`/login` 输入 `admin` 密码登录 → 跳转 `#/dashboard` → 展示真实统计卡（截图 `docs/screenshots/e2e-admin-dashboard.png`）→ 点击「用户管理」→ 点击「系统信息」（展示 pgvector / Redis 状态）。
6. **运行时错误**：全过程监听 `pageerror`，最终计数为 **0**。

人工截图复核过的页面还包括：3 屏引导第 3 屏、隐私政策确认页、登录页、AI 拍照检测页、上传质量检查（上传本地图片→本地质量检查打分通过）、问卷第 1 步与第 9 步补充页、发质报告页（含演示数据标签）、推荐页、我的页面、授权撤回/开启确认弹窗（按钮为中文「取消 / 确认开启」）。

## 6. 测试过程中发现并修复的真实缺陷

1. `refresh_tokens` 初始外键仅指向 `users.id` 导致管理员刷新失败 → 新增迁移 `3840f8f1b1ab` 移除单一外键并支持 `user_type` 多态校验。
2. 角色权限种子并发/重复绑定唯一冲突 → 改为显式查询 `role_permissions` 关联表后补齐。
3. 回滚迁移时若存在管理员刷新令牌会因恢复 `users.id` 外键报 FK 冲突 → 在 `downgrade` 中先清理非用户主体刷新令牌，并在专用测试库实测通过。
4. 测试夹具原本清空测试库 `public` 全部表（含潜在 `reco_*` 表）→ 改为专用 `hairbee_foundation_test` 与仅清理本模块表 + `hairbee:rl:*` 键。
5. H5 首页 Hero 标题换行挤压蜜蜂插画、引导页 flex 高度溢出、uni-app H5 `router.base="./"` 导致 URL 不更新、部分确认弹窗取消按钮为英文 `Cancel` → 均已修复并通过截图复查。
6. 共享开发库 `hairbee` 被外部并行任务测试清空 `admin_users`/`roles` → 第一阶段改用独立开发库 `hairbee_foundation` 隔离。

## 7. 未验证项目汇总

- Docker 镜像实际构建、容器启动与跨容器健康检查（原因：本机无 Docker）。
- 微信开发者工具模拟器渲染、真机安全区/胶囊位置实测、真实 `wx.login` 换取 openid（原因：未配置 AppID/Secret 且未运行开发者工具 GUI）。
- 真实 DeepSeek / 视觉 / Embedding 模型推理质量、延迟与成本（属于第三阶段范围，尚未接入）。
