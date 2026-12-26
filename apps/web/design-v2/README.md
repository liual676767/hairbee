# 发小蜜 HairBee 2.0 · 第一期交付

[桌面长图](1440-full.png) · [手机长图](390-full.png) · [七档首屏](sheet.png) · [首页采样](metrics.json) · [业务回归](e2e-report.json)

## 01 源码与生产环境审查

基线为 liual676767/hairbee 的 main，提交 8014f88671d7f1e17eeb63c90a1bfb3786e0a1eb。以 Git 远端 HEAD、GitHub Pages API、近期 Actions 运行和生产 HTML 交叉核对。生产入口引用 index-DXY0Ffo-.js 和 index-CnoOoK45.css。采用稀疏检出，审查范围为用户端 apps/web 与工作流，未审计后台服务内部实现。

.github/workflows/deploy-pages.yml 在 main 下 apps/web 或本工作流变化时触发，也允许手动触发。Node 22 在 apps/web 执行 npm ci，VITE_API_MODE=mock 构建，上传 dist 后由 GitHub Pages 部署。此分支不触发正式部署。入口从 index.html 到 src/main.ts、App.vue、Vue Router Hash 路由、/home 对应 HomeView.vue。Vite 相对基址支持 /hairbee/ 子目录。

| 状态 | 证据与边界 |
| --- | --- |
| 已有且本地可操作 | 照片选择、同意与跳过、八题问卷和草稿、报告、推荐排序筛选、收藏、打卡、历史、成分和顾问界面。路由按页导入，Vue reactive store 与 localStorage 负责本地状态。照片 dataUrl 留在内存，不随 persist 保存。 |
| 已实现的模拟 | mockAdapter 调用 domain/recommendation.ts 和 advisor.ts。报告为规则推断，照片质量字段可影响置信度，不做图像识别。商品、价格、奖励、问答、会员与历史都有演示成分。示例报告通过 defaultAnswers 在内存计算，关闭不会切换活动报告。 |
| 已有接入代码，未做真实联调 | services/index.ts 选择 ApiClient。http.ts 使用 /api/v1、Bearer、超时与 401 刷新。httpAdapter 先读 /home/overview，404 时组合现有接口。远端模式使用鉴权路由、上传、问卷提交和轮询。本阶段未验证服务端照片保存周期、删除、模型质量与商品来源。 |
| 未完成或仅提示 | ProfileView 的 compare 指向商品列表，未发现独立对比功能。导出和删除申请只弹演示提示。购买没有真实交易链接。首页把对比标为暂未开放，隐私区指向个人中心中的本地重置。 |

### 发现与处理

1. store/index.ts 初始生成 4 份报告与 6 天打卡，旧首页通知还写死复测间隔。保留其他页面依赖的预置数据，首页按当前 ID 约定只选择三位流水号的实际本地问卷。01、21、41、66 为预置后缀。回访展示问卷类型与相应推荐。远端只取已登录聚合结果。首页不显示连续天数。历史页、个人中心等仍有演示记录。
2. 原有 global.css 默认 480px 限宽，editorial.css 在 1024px 起使用 1200px 外框与 212px 侧栏。首页改用独立通栏布局与导航。旧样式中 .home .hero、.hero__score、.home-tools 等已不命中新模板。未批量移除共享样式，其他页面保留原有视觉与路由切换。
3. 基线 21 个组件均找到导入。ProductCard 与 ProductMatchCard 分别负责列表和详情匹配，ProductVisual 负责外观，不宜合并删除。原首页与 ProfileCheckinCard 都展现打卡状态，首页保留计划入口，避免重复计算。原有直接依赖未发现明确可移除项。npm 安装提示 lucide-vue-next 旧包已弃用，图标迁移需另做全站回归。
4. 新版初测 768、1920 宽下 CLS 分别为 0.1406 和 0.1875。LayoutShift 记录指向 .app-frame 从旧宽度切到全宽。调整 main.ts 等待首个路由就绪再挂载，复测见下表。

## 02 视觉设计规范

视觉主体使用微距发丝、精华与蜂形标志。三幅 WebP 均为本次 AI 生成的原创概念视觉，产品图不是 SKU 实拍，微观图不是检测证据。BeeMark 为可复用矢量图。文字和操作均为原生 DOM。

| 设计项 | 约定 |
| --- | --- |
| 颜色 | 纸白 #FAF9F6、杏仁 #F5EDE1、蜂蜜金 #C99443、浅金 #E2C49A、深棕 #352A24、鼠尾草绿 #829B89。正文深棕，提示用深青绿或深铜色，浅金只作点缀。 |
| 字体 | 标题为 Georgia 与宋体系回退，正文沿用系统无衬线。首屏 40–96px，手机 10vw。二级标题 30–60px，三级 21px，正文 15–19px，辅助 13px。展示与正文行高分别为 1.23 和 1.8。 |
| 布局 | 内容最大 1680px，左右留白至少 6.4vw，双栏 1.12 比 1 交替排列，栏距 24–96px，区块间距 68–160px。工具区五列。1100px 内收紧，960px 内简化导航。740px 及以下改为 6vw 边距单列和安全区底栏。 |
| 图像与控件 | 主图及常规摄影图 3 比 2，平板两栏图用 1 比 1.1 裁切。图角 6px，主次按钮高度 54px，紧凑 48px。主按钮深色，次按钮描边。悬停轻提，按下缩小，键盘焦点有描边。阴影 0 12px 32px #45270024 仅强调浮层与反馈。 |
| 动效 | 快反馈 180ms，图片 700ms，主缓动 cubic-bezier(.22,1,.36,1)。首屏依次错开 70ms，滚动过渡只触发一次，Vue 页面淡入淡出沿用 220–240ms。无强制滚动。 |

### 动效体验

进入首页观察标题、发丝和液滴，移动指针观察视差，悬停蜜蜂可进入顾问。打开示例报告后按 Esc 关闭。选择向下探索，点击微观图或五个步骤切换观察点。悬停产品静物图，使用左右键形状的按钮轮换推荐。进入检测体验路由过渡。

Three.js 仅在主图加载后导入。32 根程序化发丝以透视相机和顶点着色器控制空间起伏，片元着色器计算移动高光，底图为静态摄影风格图。像素比上限 1.5，离屏暂停，卸载释放材质、几何、渲染器、上下文及监听器。系统减少动态效果关闭首页动画。内存不超过 4 GB、逻辑核心数不超过 4 或节流模式会跳过 3D 与视差。无 WebGL2 时保留主图。未引入 Rive。

## 03 文件与依赖

所有路径相对 apps/web。文件级记录可通过 git diff --name-status 8014f88 HEAD -- apps/web 在仓库根目录查看。

- src/App.vue、src/main.ts、src/views/HomeView.vue 负责外框选择、首次路由就绪和五段首页。
- src/styles/atelier.css 定义全局 --bee-* 变量，src/styles/home.css 作用于首页。
- src/components/atelier 下 BeeMark.vue、BeeAction.vue、SectionTitle.vue、SilkScene.vue 与 fibres.ts 为新组件和渲染模块。
- src/assets 下 silk.webp、micro.webp、ritual.webp 分别为 335290、110162、137994 字节。后两幅使用原生懒加载。
- package.json 与 package-lock.json 新增 gsap 3.13.0、three 0.180.0 与开发类型 @types/three 0.180.0。ScrollTrigger 来自 GSAP。未修改后端、路由表、API 格式、数据存储、管理端、部署工作流或密钥。
- scripts/e2e.mjs 更新首页断言、授权说明定位和回访验证。scripts/home-v2.mjs 新增七档检查。design-v2 目录保留本报告、测试数据与关键截图，不进入 dist。

## 04 构建、验收和复现

在 apps/web 运行以下 PowerShell 命令。默认使用 mock。

~~~powershell
npm.cmd ci --no-audit --no-fund
npm.cmd run typecheck
npm.cmd run build
npm.cmd run preview -- --port 5196 --strictPort
~~~

第二个终端在同目录运行。VITALS 为可选的 web-vitals 4.2.4 IIFE 文件路径，未提供时只做布局、交互与帧回调采样。测试工具不进入运行时包。

~~~powershell
$env:QA_BASE='http://127.0.0.1:5196'
npm.cmd run qa:e2e
node scripts/home-v2.mjs
~~~

本机 Windows、Node 20.18.1、Vite 6.4.6、Edge 159.0.4402.78 无头模式，类型检查与生产构建通过。主入口 gzip 70.13 kB，首页 JS 约 52.73 kB，异步发丝 JS 118.18 kB。业务回归 31/31，控制台无错误。七档检查覆盖初访、标题、按钮、横向滚动、示例无写入、通知、微观步骤、推荐切换、收藏、减少动效和顾问跳转。另测减少动态与模拟双核首载，均未请求 fibres，正常模式离开首页后 WebGL 上下文已释放。

| 视口 | LCP 毫秒 | CLS | INP 毫秒 | rAF 回调/秒 |
| --- | ---: | ---: | ---: | ---: |
| 375 × 812 | 788 | 0 | 40 | 144.5 |
| 390 × 844 | 232 | 0 | 48 | 144.4 |
| 430 × 932 | 216 | 0 | 48 | 144.2 |
| 768 × 1024 | 184 | 0 | 48 | 144.4 |
| 1024 × 768 | 252 | 0 | 64 | 143.1 |
| 1440 × 900 | 296 | 0 | 48 | 144.4 |
| 1920 × 1080 | 288 | 0 | 32 | 144.3 |

每档独立浏览器上下文，DPR 1，手机宽度模拟触控能力。本机回环地址，无网络或 CPU 限速。web-vitals 4.2.4 对每档一次脚本交互采样，非真实用户第 75 百分位。rAF 统计首屏约 1.5 秒回调频率，不能证明 GPU 每帧实际呈现或真机稳定 60 FPS。未测实体手机、Safari、弱网、真实后端、线上新版本、长期显存和真实用户性能。首页首访结果不代表全站旧页面已去掉预置内容。

## 05 第二阶段建议

1. 为本地报告、打卡和收藏增加显式数据来源与版本迁移，提供独立演示空间。用空账号、旧缓存、产生新报告后三种状态验证历史与个人中心。
2. 联调远端上传、撤销、删除、导出和授权记录，核验服务端保留期限后再统一照片页与隐私说明。验收未授权零上传、删除状态可查询。
3. 接入每款商品的授权摄影、配方、价格时间戳和来源，再做多款比较。以同规格价格和成分差异为基础，标明缺失字段。
4. 分页迁移检测、问卷、报告、推荐与个人中心。清理旧选择器前建立页面截图回归。补充真实 Android、iOS、弱网和降级模式的帧时间与长期内存检查。
