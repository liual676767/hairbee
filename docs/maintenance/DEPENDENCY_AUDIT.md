# 依赖审计

## 审计口径

检查了七个 app 的 `package.json`、锁文件，以及 `services/api/requirements*.txt` 的静态声明和部分源码、测试、构建脚本引用。源码无直接 import 不能证明依赖无用：Vite/uni-app 平台包、Sass、类型、CLI、pytest 插件与传递依赖可能由构建器隐式加载。本次未使用自动工具完成全量依赖图，**未删除或升级任何依赖声明，也未删除锁文件**。

## 主要结果

| 范围 | 已核实 | 待处理/保留 |
|---|---|---|
| `apps/client` | `pinia` 在入口和 store 引用；`@dcloudio/uni-ui` 通过 `pages.json` easycom 使用；uni、Vite、Vitest、类型检查参与构建和测试。 | 不因为 H5 或微信平台包缺少业务 import 就删除。 |
| `apps/web` | `vue-router`、`lucide-vue-next`、`@vitejs/plugin-vue`、`playwright-core` 有路由、页面、构建或 QA 引用；`vite`、`vue-tsc` 为命令入口。 | `VITE_USE_MOCK` 有示例/类型定义但未见实际读取，且历史文档称其兼容保留；不等于可删除依赖。 |
| `apps/admin`、`apps/web-admin` | 依赖声明版本相同，且都使用 Vue、路由、Pinia、Axios、Element Plus、图标和 ECharts；各有部署路径。 | 不合并或删除独立构建的依赖。 |
| `apps/miniprogram` | `@resvg/resvg-js`、`lucide-static` 被资源脚本使用；`miniprogram-automator` 被验证及录制脚本使用。 | 两套小程序不能单凭依赖相似就合并。 |
| `apps/web-user-center` | Playwright、Vitest、jsdom 有配置或测试使用；静态搜索未发现 `@vue/test-utils` 直接使用。 | 后者为待复核候选，不足以证明所有隐式用途或外部测试不存在。 |
| `apps/ai-web` | uni、Vue 和构建插件用于独立 AI 联调项目。 | 缺少本地完整依赖，未构建，不能凭直接搜索不到删除 `vue-i18n` 等框架依赖。 |
| `services/api` | Dockerfile 安装 `requirements.txt`；dev requirements 包含它，其他文件面向不同模块。 | 主 requirements 内 SQLAlchemy 基包与 asyncio extras、psycopg binary extras 与二进制包声明重叠；是否能移除需解析平台/extras 并复测。requirements lock 的生成范围和与主文件的差异未完整验证。 |

根 `tests/e2e/browser_smoke.py` 导入 Python Playwright，静态检索未见于 `services/api/requirements*.txt`；它可能由独立环境提供，需核对安装文档和运行环境。未据此盲目修改依赖。

## 安装与体积

- 清理的两份 `home` worktree `node_modules` 与各自 package-lock 根依赖声明一致，删除前分别为 233,176,280 和 109,022,524 字节的文件逻辑大小；`npm ci` 可按锁文件恢复。两份目录无已跟踪文件，枚举无 reparse point。
- 主工作区 `apps/client`、`apps/web`、`apps/admin` 的 node_modules 保留以运行回归。此前 `du -sm` 分别显示 263、115、216 MiB；不等同文件内容精确字节或 Windows 分配量。
- 全局 npm 缓存位于 `D:/编程工具/npm缓存`，此前约 2681 MiB；存在其他程序正在使用的 npx 包，保留。
- 其他工作树可能使用 junction 引用共同依赖，不得将 junction 目标当作独立副本直接删除。

## 后续验证

对每个拟删除依赖分别核查 package scripts、动态加载、生成脚本、测试、CI、平台运行时和 lockfile；在隔离副本完成安装和三端构建测试后再做变更。此次没有做批量升级、lockfile 改写或安装依赖。
