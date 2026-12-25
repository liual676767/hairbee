# 文件与目录保留清单

## 判定原则

仅凭名称、版本、静态搜索不到引用或 `.gitignore` 不视作可删除证明。动态路由、uni-app easycom、运行时拼接的资源路径、构建及部署脚本均可能使用文件。此清单是部分静态审计结果，不是全仓逐文件引用证明。

## 必须保留

| 范围 | 原因 |
|---|---|
| `.github/workflows/deploy-pages.yml` | GitHub Pages 使用 `apps/web` 构建 mock H5；未改变工作流。 |
| `apps/client` 与 `apps/miniprogram` | 两个独立小程序工程：前者注册 42 页，后者包含 mock/remote 适配和不同的资源、页面；不能单凭重叠代码删一套。 |
| `apps/admin` 与 `apps/web-admin` | Compose 与开发脚本引用前者，后端统一入口默认 `/admin` 静态目录引用后者，路由和 API 不完全相同。 |
| `apps/web`、`apps/web-user-center`、`apps/ai-web` | 分别用于 Pages、统一个人中心入口、AI 联调；AI 前端有后端请求和状态功能代码，是否下线需产品决策。 |
| `services/api`、`packages`、`scripts`、`deploy`、`tests` | 后端、多入口、测试、部署与跨端契约存在直接或动态引用；未完整判定每个模块。 |
| `.env`、数据库、Redis 数据、`uploads`、`data`、各 worktree | 用户数据、配置或尚有独立提交/未提交内容，未删除。 |
| `README.md`、`docs/DESIGN_SYSTEM.md`、`docs/AGENTS.md`、API/部署/架构文档 | 正式入口与项目规范；现有 README 和设计文档部分内容与当前状态存在偏差，需后续更新，不应以此作为删除依据。 |
| `docs/ui-upgrade/screenshots`、`apps/web/docs/qa`、`apps/web-user-center/tests/e2e/artifacts` | 含历史验收截图和指标，即使部分被忽略也可能是唯一原始证据；本次未删除。 |
| `apps/web/scripts/_shot.mjs`、`_view.mjs` | 历史交接文档有引用，未因名称带下划线删除。 |
| Git 分支及备份 | 多条开发分支有未合并提交；远程仅 main，未删除任何分支。 |

## 疑似重复但未删除

- `apps/miniprogram` 与 `apps/web` 若干 `domain`、`data`、`mockAdapter.ts` 文件内容相同。两端构建链和运行环境不同，合并需设计共享包、同步构建和双端测试，不在本次可安全删除范围。
- 两个后台的 `App.vue` 字节相同，但各自是独立构建入口，不能删除其中之一。
- `apps/miniprogram` 图标文件 `lock-icon-ink.png` 与 `lock-ink.png` 内容相同，但路径可能由名称动态拼接，尚未证明两者都无调用。
- `packages/design-tokens` 与各端映射、本地类型与 `packages/shared-types` 存在重复维护风险；静态搜索未证明共享包可以删除。
- 客户端若干页面疑似存在未使用组件导入；本次仅对反馈页 `STORAGE_KEYS` 做了独立复核和移除，其他候选保留待逐文件核验。

## 需用户确认或额外证据

1. 是否归档或删除历史文档与未跟踪验收截图：先明确历史证据保留期限；不同环境重跑截图不保证能复原历史结果。
2. 是否整合或下线任一小程序、后台或 `apps/ai-web`：须明确正式产品入口，完成远程 API、权限及构建部署回归。
3. 是否清理其他 GitHub Sync 副本与独立工作区：部分存在未提交内容或主仓库没有的提交；先做独立备份与差异复核。
4. C 盘 Playwright/Puppeteer 缓存与 D 盘 npm 全局缓存由其他项目共用，保留；清理会影响其他项目和离线重装。
5. 其他 worktree 的 `node_modules`、venv 与 dist 部分曾被服务使用；本次只删除明确核实的 home worktree 两份依赖。不要穿透目录联接删除其目标。

## 本次删除范围与恢复

仅删除 `D:/hairbee-ui-wt/home/apps/client/node_modules` 与 `D:/hairbee-ui-wt/home/apps/web/node_modules`。对应目录保留 `package.json` 和 `package-lock.json`，需用时在各自目录运行 `npm ci`。未删除应用源文件、图片、历史文档、测试、数据库或远端内容。
