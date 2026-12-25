# 发小蜜 HairBee 2.0 · 变更日志（CHANGELOG）

> 范围：本次 UI 升级（`feature/ui-audit-baseline` → `feature/ui-{home,detection,commerce}` → `feature/ui-integration`）
> 基线：`origin/main` @ `0128a2b`
> 记录方式：按「新增 / 优化 / 修复 / 安全 / 工程」分组，只列可核验的改动。

---

## 一、新增

### 1.1 文档与规范（`docs/ui-upgrade/`）

| 文件 | 内容 |
|---|---|
| `PAGE_AUDIT.md` | 42 个小程序页 + 13 个 H5 视图逐页审计；含 4 项实测缺陷（320px Hero 遮挡、报告页加载死锁、问卷字段与后端契约不对齐、`coupon` 图标不存在） |
| `DESIGN_BASELINE.md` | Premium Beauty Technology 视觉基线：8 级字号 / 5 级圆角 / 3 级阴影 / 3 类渐变 / 一屏一主角 / 颜色职能化 |
| `FILE_OWNERSHIP.md` | 三分支 worktree 隔离 + 逐文件可写清单 + 冲突矩阵 + 变更申请流程 |
| `COMPONENT_CONTRACTS.md` | 16 个组件 props/events/slots 冻结；明确不引入雷达图（跨端风险） |
| `INTEGRATION_PLAN.md` | 合并顺序、冲突裁决表、11 项回归矩阵、部署门槛 |
| `MERGE_LOG.md` | 合并记录 + 8 项主控修复项（M-01～M-08） |
| `CHANGE_REQUESTS.md` | 5 条变更申请与裁决 |
| `TEST_REPORT.md` | T1–T10 真实执行结果 + 未验证项 |
| `SCREENSHOT_INDEX.md` | 截图路径、复现命令、每张图「看到了什么」 |
| `FINAL_REPORT.md` | 最终交付报告 |
| `handover/{home,detection,commerce}.md` | 三个 Agent 的交接文档 |

### 1.2 设计令牌

| 文件 | 内容 |
|---|---|
| `packages/design-tokens/tokens.json` | v2.0：字号 10→8 级、圆角 6→5 级、阴影新增 `sheet`、模块间距 16→24px、主按钮 50→48px、新增 8 个语义浅底色、新增 `rules` 约束块 |
| `apps/web/src/styles/tokens.css` | **新建**。与小程序端共用 `--hb-*` 命名，便于跨端评审 |

### 1.3 小程序组件

| 组件 | 说明 |
|---|---|
| `HbScoreRing.vue` | 环形评分。**两段半圆旋转遮罩**实现，不用 `conic-gradient`/canvas/svg（微信小程序兼容），支持 `caption`（规则推导说明）与 `prefers-reduced-motion` 降级 |
| `HbTrendLine.vue` | 折线趋势。点阵 + 绝对定位旋转线段；量不到宽度时**自动降级为「点 + 竖线」** |
| `HbProductCard.vue` | 商品卡：grid/list 双布局、匹配度角标 + 规则推导说明、收藏/对比事件、无图时纯 CSS 瓶身剪影 |
| `HbChip.vue` | 筛选芯片，三态 + 可关闭 |
| `HbSearchBar.vue` | 搜索框，`readonly` 模式用于跳转独立搜索页 |

### 1.4 H5 组件

| 组件 | 说明 |
|---|---|
| `DemoBanner.vue` | **新建**。演示模式横幅，与小程序 `HbModeBanner` 视觉一致；内部判断 `api.mode === 'mock'` 才渲染（remote 模式不误标） |
| `components/report/`（3 个） | `ReportCoverCard` / `ReportSignals` / `ReportPoster` |
| `components/product/`（4 个） | `ProductHero` / `ProductMatchCard` / `ProductSpecPanel` / `ProductRitualReviews` |
| `components/profile/`（4 个） | `ProfileMemberCard` / `ProfileCheckinCard` / `ProfileToolGrid` / `ProfileSheets` |

### 1.5 工程工具

| 脚本 | 用途 |
|---|---|
| `scripts/ui_consistency_check.py` | 视觉一致性核查：硬编码色值 / 阶梯字号 / 标准圆角 / 图标有效性 |
| `scripts/ui-capture.mjs` | 统一截图，**新增底栏纵向遮挡检测**（`coveredByBar`）——原 `qa-capture.mjs` 只测横向溢出，正是漏掉 M-01 的原因 |

---

## 二、优化

### 2.1 首页

- 主标题统一为任务书指定文案「**懂你的发质，选对每一次洗护。**」（原小程序为「你的头发，值得更合适的洗护。」、H5 为「先懂头皮，再选洗发水。」）
- 主按钮「立即检测发质」、次按钮「查看洗护方案」（原小程序无次按钮、H5 为「查看我的报告」）
- 补齐品牌介绍区（理念 + 蜜蜂 IP + 医疗免责声明）
- 4 宫格文案缩短，320px 下四项全部单行
- 单屏强调色由 6 种降至 3 种
- 演示数据加载失败：由「首屏大块粉色报错卡」降级为一行轻提示 + 重试

### 2.2 检测流程

- 检测入口：首屏即出主操作（原真正按钮在第 4 屏之后）；拍摄须知折叠
- 问卷：9 步可点击三态指示器 + 选中态按基线（玫红描边 + 浅底 + check）
- 上传质检：由「通过/不通过」升级为「通过 / 建议重拍 + 逐条原因」
- 删除死代码：`shots` 数组 icon 二次覆盖、`source` 恒为 `'album'`（改为用户显式选择拍照/相册）

### 2.3 报告中心

- **修掉加载态死锁**：三态互斥（骨架 / 空态+重试 / 内容），不再依赖 `demoError`
- 图表：柱状 → 环形评分 + 横向条形 + 趋势线
- 新增「风险提示与信息边界」（只聚合既有 `evidence.unknown` + `care_advice.avoid`，不编造）
- 「置信度 92%」加「· 规则推导」（原易被误读为模型输出）
- `ReportView.vue` **1301 → 713 行**

### 2.4 商城与顾问

- 推荐页**不再整页塌陷**：渲染 3 条演示商品（原为一句「个性化推荐尚未接入」占满一屏）
- 补齐筛选体系：分类 chip（就地筛选）+ 品牌/功效/价格弹层 + 三档排序（**明确不做销量排序**，因演示数据无该字段）
- 商品详情：结构化表格（功效/适用发质/成分/注意，缺失项如实标注）
- 成分百科：新增成分对比（2 选，6 行对比表，不输出「哪个更好」）
- 顾问页：小程序改为结构化界面 + 三处显式声明；H5 补「当前为规则回复（演示），未接入大模型」

### 2.5 个人中心

- 修 `uni-icons type="coupon"` 不存在 → `wallet`
- 权益数字去重（只在会员主卡出现一次）
- 3 套列表样式收敛为 2 套
- `delete-account` 危险区独立样式 + 二次确认
- `settings` 原生 picker → `HbChip` 分段控件
- `ProfileView.vue` **2286 → 519 行**；`ProductDetailView.vue` **1287 → 644 行**

### 2.6 养护

- `plan`：21 天进度加 7/14/21 天里程碑节点
- `checkin`：打卡态由 `primary` 改 `soft` 禁用（原状态差异小易误触）
- `calendar`：图例合并 + 里程碑 `★` 标记

---

## 三、修复（真实缺陷，均有证据）

| # | 缺陷 | 证据 | 修复 |
|---|---|---|---|
| 1 | 首页 Hero 撑满视口 → **四宫格被固定 TabBar 完全覆盖**（390×844 实测 8 个可点元素被覆盖） | `ui-capture.mjs` 的 `coveredByBar=8` + 截图 | 去 `min-height: calc(100vh - 180px)`、蜜蜂 240→168px；修后 `coveredByBar=0`，Hero 664→457px |
| 2 | H5 `--tabbar-space` 92px 不足 → profile「常用工具」被 TabBar 压住 | 截图 + 滚动到底实测 gap ≈ 2px | 92 → 124px；修后 gap 68–80px |
| 3 | 报告页演示加载态**永久卡在「正在加载演示报告…」**（后端不可达时无错误态） | 截图 + `offline` 场景实测 | 三态互斥；B 用后端不可达场景验证 `deadlock=false empty=true` |
| 4 | **购买说明弹层失去入口**（CTA 改 disabled 后 `@click` 不触发） | e2e 点不动 | 常驻文案改为可点入口 `.buybar__note--link` |
| 5 | `mine` 页 `uni-icons type="coupon"` 字库无此图标，渲染空白 | 自动化 + 人眼 | 改 `wallet` |
| 6 | `HbProductCard` 容量文字与瓶盖共用类名 → 「400ml」渲染成粉色块 | Agent C 截图 | 拆分类名 |
| 7 | `match_basis` 把预算误归「主要功效」 | Agent C 截图 | 修正分组逻辑 |
| 8 | 成分详情未加载快照导致联动误报 | Agent C 截图 | 加加载态判断 |
| 9 | 测试断言被改成**空洞**：用随机口令登录后断言 403（必然 401 假失败） | 实跑 `47 passed` 前先复现 1 failed | 改用真实演示口令断言 403，验证规则本身 |
| 10 | `test_gateway` 的 fallback 密钥断言与实际随机密钥不一致 | 实跑 2 failed | 断言改为比对同一变量 |
| 11 | `ProductDetailView` 演示态购买按钮**看起来可点**却无链接 | 审计 | 真 `disabled` + 常驻说明 |
| 12 | `AnalyzingView` 定时器驱动的假进度**无任何标注** | 审计 | 三处显式「当前为演示进度，非真实模型推理」 |

---

## 四、安全

| 项 | 改动 |
|---|---|
| **用户中心演示种子无生产门禁** | `seed_demo_data` 原无任何环境判断，生产库开启 seed 即创建可登录的 `demo/Hairbee@2026`。改为：口令只从 `UC_DEMO_SEED_PASSWORD` / `UC_SECOND_SEED_PASSWORD` 读取，未配置时**跳过种子** |
| **固定默认口令** | `config.py` 的 `DEFAULT_ADMIN_PASSWORD` / `DEFAULT_DEMO_PASSWORD` 改为导入时随机派生（`insecure-default-*`），仓库中不再存在可用口令；生产加固的哨兵比较与 `AUTO_BOOTSTRAP_ADMIN` 拒绝逻辑仍然生效 |
| **集成脚本加固** | `integration_smoke` / `phase8_e2e/harness` / `integration_ui_e2e`：回环断言（`_assert_loopback`）+ `follow_redirects=False` + 运行时随机 stub 密钥 + 日志路径包含性断言 + `shell=False` |
| 门禁计数 | Mimosa L3 拦截项 **49 high / 7 low → 14 high / 7 low**（剩余为测试桩常量与 `sql.Identifier` 类误报，逐条判定见 `TEST_REPORT.md` §6） |

---

## 五、工程

| 项 | 改动 |
|---|---|
| Worktree 隔离 | 三个 Agent 各用独立目录 + 独立 `node_modules` + 独立分支，**合并时零冲突** |
| 截图治理 | 136 张 PNG（36MB）移出版本控制，保留脚本与 JSON 指标；`.gitignore` 补规则 |
| e2e 断言升级 | 4 处随视觉升级改严（不是放宽），最终 **30/30 passed** |
| 构建验证 | 两端 6 条构建/类型检查全绿；client 8 个单测；后端 47 + 57 用例 |
| 适配实测 | 6 宽度（320/360/375/390/414/430）× 11 页 = **66 次渲染，横向溢出 0、底栏遮挡 0** |

---

## 六、未完成 / 未验证（诚实清单）

| 项 | 原因 |
|---|---|
| **GitHub Pages 部署** | 被 Mimosa 安全门禁阻断（见 §四），需人工裁决或配置豁免 |
| 视觉一致性收口 | 从 971 → 524 处偏离；剩余主要是 H5 侧 0.5px 级字号（`10.5/9.5/11.5px`，约 67 处）。批量改写会被写入门禁拦截（防批量改源码），需人工逐文件确认语义后处理 |
| 小程序端真实 AI 链路 | 问卷字段与后端 `Questionnaire` 契约不对齐（`extra="forbid"`），第三阶段按指令未改字段，端上仍为演示数据 + 明确标注 |
| 微信真机 / 开发者工具 | 无 GUI 与真机环境 |
| Docker、真实模型调用 | 无 Docker、无 API Key |
| `tests/phase8_e2e`、`round2`、`round2_contract` | 需独立 E2E 库与更长编排链路，本次未执行 |
