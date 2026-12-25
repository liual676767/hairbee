# HairBee 项目清理报告

## 范围与结论

本次在 `feature/ui-integration` 工作，检查点为 `a54e62b5300466711cf1fad82c2292bd8d378ad7`。此次为**部分清理及部分静态审计，不是全项目验收通过**。六项代理任务在失败后均已重试完成；其报告均明确未完成全量逐文件引用图、循环依赖和所有业务路径核验，不能据此推断全仓没有冗余或安全问题。

## 保护与版本状态

- 工作开始时主工作区无已跟踪或未跟踪改动；本地 `main` 是 `b757f95686bdc98f58748c654a1a69a5e0b224f4`，不是远端最新提交。GitHub API 实测远端仅有 `main`，为 `0128a2b6d233d4258dd274f344b555dddbdb84c9`。
- 本地分支：`feature/ui-audit-baseline` ccd7c80；`feature/ui-home` fbe51d9；`feature/ui-detection` 7abca31；`feature/ui-commerce` a391809；`feature/ui-integration` a54e62b；`audit/phase1-deep-audit` 012f0ba。以上均未全部进入远端 main；相对 integration，home、detection、commerce 和 audit 分别有 8、4、4、4 个独有提交。保留全部分支。
- 主仓库完整 refs 已备份为 `D:/转身本/质谱/hairbee-backup/2026-12-25-pre-cleanup/hairbee-all-refs.bundle`，已执行 `git bundle verify`；同目录有 Git 状态清单、旧工作区未提交补丁及脚本副本，以及构建与 QA 产物备份。主仓库建立了 `refs/backup/pre-cleanup-20261225/` 检查点。备份不包含忽略文件、其他仓库未提交内容的完整快照或其他仓库不可达对象。
- 老仓库 `D:/workbuddy-hairbee` 有一项已跟踪修改和两个未跟踪脚本，未在原处修改；`D:/新建文件夹 (2)/integration/hairbee-v1` 也有未提交内容；spaces 副本有主仓库缺失的提交。各副本、数据库、上传文件、`.env` 均保留。

## 本次实际修改

1. 删除 `D:/hairbee-ui-wt/home/apps/client/node_modules`：清理前枚举到 22,072 个文件、233,176,280 字节逻辑内容；顶层和内部未发现 reparse point，lockfile 与 package 直接依赖声明一致，Git 未跟踪。
2. 删除 `D:/hairbee-ui-wt/home/apps/web/node_modules`：清理前枚举到 4,664 个文件、109,022,524 字节逻辑内容；同样检查锁文件与 reparse point。以上目录可在对应目录执行 `npm ci` 重建；未删除代码、锁文件或验收截图。
3. `apps/client/src/pages/support/feedback.vue`：仅移除未使用的 `STORAGE_KEYS` 导入，保留其他导入及功能。没有删除测试、组件、页面或依赖声明。
4. 新增本目录四份维护报告。没有提交、推送、合并或删除 Git 分支。

删除的依赖目录中合计枚举 **26,736 个文件**；这是可重建依赖文件数量，不是无效源码或重复源码数量。删除无效源码文件 **0**，删除经证明重复源码文件 **0**；没有单独删除缓存文件。主工作区清理前 Git 跟踪文件为 **879 个**，加上四份新报告后预计为 883 个工作树文件（报告尚未跟踪）；无跟踪文件被删除。包含忽略文件的清理前全量文件数未留存，因此无法如实给出整个项目清理前后文件数。

## 实际测试

| 项目 | 实测结果 | 边界 |
|---|---|---|
| client `npm run type-check` | 通过；移除导入后复跑通过 | |
| client `npm run test` | 通过；2 文件、8 测试；修改后复跑通过 | 现有测试主要为工具函数 |
| client `npm run build:mp-weixin` | 修改后复跑成功 | 仅构建；未验证微信开发者工具和真机 |
| web `npm run typecheck` | 通过 | |
| web `npm run build` | 通过 | |
| web `npm run qa:e2e` | 首次失败：跨日打卡应得 170、实际 155；次日重跑 30/30 通过、无 console error | 仅 mock 演示模式。跨午夜使演示六天连续记录断开的解释与重跑一致，但未做时间冻结复现，不能视为最终根因 |
| admin `npm run build` | 通过 | 未做后台登录/权限业务联调 |
| 后端全量 `pytest -q` | **未完整执行** | 收集阶段缺少 phase8 `.env` 数据库配置，exit 3，80 项已收集；夹具包含截断、清空和删除/重建数据库操作，未对既有数据库执行 |
| 后端 `pytest -q tests/ai/test_domain.py` | **失败：7 项 setup error** | 自动夹具连接默认 127.0.0.1:55433 测试库失败；不是 7 个业务断言失败。夹具会清空 Redis DB 和测试表，未改指向已有数据的实例 |
| 登录状态保持、退出、真实上传/真实 AI、生产权限、微信真机 | 未验证 | 不能用 mock E2E 代替真实服务验证 |

## 重要待办

- `apps/miniprogram/src/services/remoteMappers.ts` 对缺失报告字段使用默认分值，并可能推导综合分；需用真实契约和界面逐项核验是否误导，未在清理任务中改变业务算法。
- `apps/web/src/views/AnalyzingView.vue` 的演示文案与 remote 调用可能不一致，需结合两种模式确认。
- 后端 user-center 读取 `UC_ENV`，生产配置与 `APP_ENV` 分离，默认 seed 风险需结合实际配置复核；未检查或改变生产环境。
- 两套后台和两套小程序有不同功能及部署路径；不因重复文件而整体删除。详见 `FILE_RETENTION_LIST.md`。
- 目录总体积、空闲空间和重建说明见 `LOCAL_STORAGE_REPORT.md`；依赖候选见 `DEPENDENCY_AUDIT.md`。
