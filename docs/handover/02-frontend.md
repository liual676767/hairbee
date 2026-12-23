# 第二阶段（02-frontend）用户端高保真前端交接文档

> 分支：`feature/02-frontend`  
> 工作目录：`D:\新建文件夹 (2)\spaces\2026_12_23_18-57-46`（独立隔离工作区，保留原位）  
> 本文件仅由第二阶段维护；未合并、未部署其他任务成果，未宣布整个项目完成。

---

## 1. 已完成功能

### 1.1 品牌视觉体系
- 参考用户上传的「个人中心」截图与发小蜜 LOGO（提取于 `D:/宁夏首届agent/工作台/发小蜜-项目LOGO-1024.png`），建立精品洗护品牌视觉系统：
  - 主色：暖粉 `#D9536F` / 蜜桃橙 `#F28C6B` / 蜂蜜金 `#E5A93B` / 深可可棕 `#2B1B14` / 奶油纸底 `#FAF5EC`。
  - 质感：细颗粒纸张噪点背景（`grain.svg`）、暖色径向光晕、衬线大标题（宋体系）+ 无衬线正文、毛玻璃吸顶栏与底部栏、杂志风编号标签（`No. 01 / STEP 01 / YOUR SCALP JOURNAL`）。
  - 小蜜蜂 IP：从官方 LOGO 裁切独立小蜜蜂形象 `public/assets/bee.png`，用于头像、顾问气泡、提示条、空状态、分享海报与 favicon。
- 统一按钮体系：`.btn--primary`（粉→橙渐变）、`.btn--honey`（蜂蜜金）、`.btn--dark`（深棕）、`.btn--ghost`（浅底描边），全站 CTA 不再出现颜色混乱。
- 商品视觉：自绘高精度 SVG 瓶器与礼盒包装组件 `ProductVisual.vue`，按 6 套独立调色板（`src/theme/palettes.ts`）呈现泵头、喷雾、滴管、洗护双瓶等差异化瓶型，无外部图床依赖。

### 1.2 十二个核心页面（全部真实组件 + 可交互代码）
| 页面 | 路由 | 核心交互与实现 |
|---|---|---|
| 首页 | `#/home` | 品牌顶栏、杂志感主视觉 Hero、肤质/发质速测入口、4 项快捷功能宫格、今日 21 天养护计划卡、按当前报告生成的首选/次选商品双卡、成分小课堂横幅、底部 5 栏 TabBar（首页/精选/拍照/顾问/我的）。 |
| 商品推荐页 | `#/products` | 关键词搜索（支持成分名，如「泛醇」）、6 类需求分类筛选（全部/净澈控油/舒缓敏感/修护受损/丰盈蓬松/净屑清爽）、排序（综合匹配/价格从低到高/价格从高到低）、匹配度标签、收藏切换、空状态一键清空筛选。 |
| 商品详情页 | `#/product/:id` | 瓶器大图与调色板切换、匹配度与 3 大推荐理由、规格选择（容量/套装切换价格）、成分亮点与完整成分表、注意事项与适用/慎用提示、关联搭配推荐、收藏、加入清单与立即购买反馈弹层。 |
| 拍照检测页 | `#/detect/photo` | 原生 `<input type="file" accept="image/*">` 真实本地图片读取与 FileReader 预览、正面/侧面/发缝视角示意切换、示例照片体验、显式勾选授权（未授权拦截并提示）、隐私说明弹层确认授权、跳过照片仅做问卷入口。 |
| 发质问卷页 | `#/quiz` | **题目通过 `api.getQuestionnaire()` 动态加载（组件内不写死题目数据）**；8 题单选、A/B/C/D 选项卡、选中自动前进、进度条与预计剩余秒数、点击步骤胶囊回跳已答题、重新作答、返回重拍照片。 |
| 分析进度页 | `#/analyzing` | 五步分析状态机动画（照片质量检查→头皮油脂评估→发丝损伤识别→问卷交叉验证→生成专属方案），调用 `api.submitAnalysis`，完成后自动跳转新报告页，失败支持重试/返回。 |
| 发质报告页 | `#/report` 与 `#/report/:id` | 综合分圆环、画像标签（如「净澈控油 · 兼顾蓬松平衡」）、置信度、四项维度雷达/条形指标、头皮/发丝/染烫状态解读、洗护步骤建议、TOP3 推荐商品及理由、避坑成分提示；分享海报弹层（Canvas/SVG 海报卡片预览 + 保存提示）；支持查看历史报告与 `?fresh=1` 新报告态。 |
| AI 洗护顾问页 | `#/advisor` | 对话式界面，头像气泡、快捷提问卡片、输入框发送、模拟打字延迟与输入中状态；支持报告解读、推荐理由（内嵌可点击商品卡跳转详情）、成分咨询（内嵌成分速查卡跳转成分页）、出油护理、染烫修护、见效周期、洗头频率、预算推荐、历史趋势（带历史报告入口）、21 天计划（带打卡跳转入口）、安全免责声明；每轮回复下方提供轻量追问文字链。 |
| 个人中心页 | `#/profile` | **重点修复截图全部视觉问题**（见下表）；会员身份卡（深棕金卡面、成长值进度）、蜜豆/优惠券/收藏/报告 4 格数据联动、21 天打卡横幅（今日状态与下一解锁节点文案实时计算）、功能列表（我的报告、养护打卡、优惠券、我的收藏、绑定手机、邀请好友、订阅提醒、意见反馈、关于小蜜）、退出/重置演示数据。弹层涵盖优惠券领取、收藏列表、手机号校验与脱敏（`138****5678`）、邀请码复制、订阅开关持久化、反馈提交、关于与重置。 |
| 养护打卡页 | `#/checkin` | 21 天打卡日历宫格（已完成/今日/未来/阶段里程碑 7/14/21 天）、连续天数与累计蜜豆、今日打卡按钮（+20 蜜豆，防重复打卡）、3 项洗护微习惯清单勾选（正确姿势/护发素避开头皮/低温吹干）、阶段奖励弹层与规则说明。 |
| 历史报告页 | `#/history` | 顶部综合趋势折线（SVG 渐变面积图 + 数值节点）、标签筛选（全部/控油/净屑/舒缓/修护/蓬松）、日期卡片列表（年月日分行不挤压、置信度、分数与进度条）、点击切换查看对应旧报告、底部复测卡（今日已测显示「现在再测一次」，超过 21 天显示复测提醒）。 |
| 成分查询页 | `#/ingredients` | 成分搜索（名称/别名/功效关键词）、全部/友好/慎用筛选、成分手风琴展开详情（功效、适用发质、注意事项）、关联商品跳转、从顾问/报告携带查询参数自动定位成分。 |

### 1.3 截图问题专项修复对照
| 原截图问题 | 本阶段处理 |
|---|---|
| 顶部状态栏与标题重叠 | `PageHeader` 统一预留安全区与固定 56px 导航高度，标题单行省略/自动收缩，右侧操作按钮固定 32–40px 触控区。 |
| 文字换行难看、孤字断行 | 标题使用 `text-wrap: balance` 与合理 `max-width`；卡片标题 `white-space: nowrap; overflow: hidden; text-overflow: ellipsis`；标签使用紧凑胶囊不折行；「第 X 天将解锁」改为精简文案「已打卡 · 第 X 天解锁」。 |
| 卡片宽度异常 | 全部容器使用 `width: 100%` + `min-width: 0` + `box-sizing: border-box`，栅格子项加 `min-width: 0` 防止 flex/grid 撑破。 |
| 底部遮挡 | 页面统一 `.page--tab` 预留 `calc(92px + env(safe-area-inset-bottom))` 底部内边距，详情页预留吸底购买栏高度；输入框与主按钮固定在视口安全区内。 |
| 按钮颜色不统一 | 收敛到 4 个全局按钮变体，主 CTA 统一粉橙渐变或蜂蜜金。 |
| 英文副标/编号与日期挤压换行 | 报告页编号改为短编号（如 `No. 002410 · 2026.12.23`），避免整串 `FXM-...` 撑破头部；问卷预计时间由「分钟」改为合理「秒」。 |

### 1.4 架构与接口适配层
- 组件不直接写死业务接口返回：`src/services/` 提供统一 `ApiClient` 接口（`src/services/types.ts`）。
  - `VITE_API_MODE=mock`（默认）：`mockAdapter.ts` 负责模拟接口，内置延迟、校验与 `ApiError` 异常结构，数据来源于 `src/data/` 与 `src/domain/` 规则引擎，并同步 `src/store/index.ts`（localStorage 持久化）。
  - `VITE_API_MODE=remote`：`httpAdapter.ts` 通过 `fetch` 请求 `/api/v1`，自动注入 `localStorage["fxm:token"]` 的 `Bearer` 头并支持 Cookie（`credentials: "include"`），统一解析后端 `code/message` 或 `error.code/message` 错误结构。
- 状态管理：轻量响应式 `reactive` store（`src/store/index.ts`），存储当前报告、历史报告、蜜豆、优惠券、收藏、打卡状态、手机号脱敏值、订阅开关、问卷草稿（`quizDraft`）。刷新后状态保持。

---

## 2. 新增文件清单

以下全部位于工作区根目录（均为本任务新建，提交于 `4eb6d53`）：

- **根配置**：`package.json`、`package-lock.json`、`tsconfig.json`、`vite.config.js`、`index.html`、`env.d.ts`、`.env.example`、`.gitignore`
- **静态资源**：`public/assets/bee.png`、`public/assets/favicon.png`、`public/assets/logo-full.png`、`public/assets/grain.svg`
- **入口与路由**：`src/main.ts`、`src/App.vue`、`src/router.ts`、`src/env.d.ts`（无，环境声明在根 `env.d.ts`）
- **类型/主题/样式**：`src/types/index.ts`、`src/theme/palettes.ts`、`src/styles/global.css`
- **数据与领域规则**（仅 Mock 适配层及本地兜底引用，组件不直接硬编码接口数据）：
  - `src/data/products.ts`、`src/data/questionnaire.ts`、`src/data/ingredients.ts`
  - `src/domain/recommendation.ts`、`src/domain/advisor.ts`
  - `src/store/index.ts`
- **服务适配层**：`src/services/types.ts`、`src/services/index.ts`、`src/services/mockAdapter.ts`、`src/services/httpAdapter.ts`
- **通用组件（10 个）**：`src/components/BeeAvatar.vue`、`PageHeader.vue`、`ProductCard.vue`、`ProductVisual.vue`、`ScoreRing.vue`、`SectionHead.vue`、`SheetModal.vue`、`TabBar.vue`、`ToastHost.vue`
- **工具 Composable**：`src/composables/useToast.ts`
- **页面（12 个）**：`src/views/HomeView.vue`、`ProductsView.vue`、`ProductDetailView.vue`、`IngredientsView.vue`、`PhotoView.vue`、`QuizView.vue`、`AnalyzingView.vue`、`ReportView.vue`、`AdvisorView.vue`、`ProfileView.vue`、`CheckinView.vue`、`HistoryView.vue`
- **测试与 QA 脚本**：
  - `scripts/qa-capture.mjs`（375/390/430 三档逐页截图 + 横向溢出/元素越界/文字裁切/底部遮挡/控制台错误自动审计）
  - `scripts/e2e.mjs`（30 项端到端业务流程测试）
  - `scripts/e2e-extra.mjs`（13 项补充交互与弹层/分支测试）
  - `scripts/_shot.mjs`、`scripts/_view.mjs`（单页调试截图辅助脚本）
- **测试报告**：`docs/qa/375-report.json`、`docs/qa/390-report.json`、`docs/qa/430-report.json`、`docs/qa/flows/e2e-report.json`、`docs/qa/flows/e2e-extra-report.json`
- **本地截图（保留在磁盘，未纳入 Git，避免约 70MB 图片膨胀）**：`docs/qa/{375,390,430}/` 各 36 张整页/首屏/底部截图，`docs/qa/flows/` 下 30 张流程截图。
- **交接文档**：`docs/handover/02-frontend.md`

---

## 3. 修改文件清单

- **未修改任何其他任务或外部仓库的业务文件。**
- 本任务为独立新建 Git 仓库（工作区根目录 `git init -b feature/02-frontend`），因此 Git 跟踪范围内全部为「新增」。
- 工作区磁盘内存在其他并行任务目录（`hairbee/`、`worktrees/feature-03-ai-agents/`），本任务**只读查看过其路由定义以核对 `/api/v1` 契约**，未做任何写入、删除或移动；已在 `.gitignore` 中忽略这两个目录，不会混入本分支提交。
- 共享/外部文件只读引用记录：`D:/宁夏首届agent/工作台/发小蜜-项目LOGO-1024.png` 仅被读取并复制裁切到本工作区 `public/assets/`，原文件未改动。

---

## 4. 数据库变更清单

- **无。** 本阶段未创建、修改或删除任何数据库表，未执行迁移，未连接或重置共享 PostgreSQL / Redis。
- 前端演示数据持久化仅使用浏览器 `localStorage`（键前缀 `fxm:state:v1`、令牌键 `fxm:token`）。

---

## 5. API 接口清单

### 5.1 前端适配层当前定义接口（统一前缀 `/api/v1`，Mock 模式已在页面内明确标注「MOCK（本地演示适配层）」）

通用异常：HTTP 非 2xx 时抛出 `ApiError(status, code, message)`；网络不可达抛出 `status=0, code="NETWORK_ERROR"`。除标注匿名外，remote 模式携带 `Authorization: Bearer <fxm:token>`（若未登录则由后端返回 401）。

| 前端方法 | 方法 & 地址 | 输入 | 输出 | 认证 | 主要异常 |
|---|---|---|---|---|---|
| getHomeOverview | GET `/home/overview` | 无 | `HomeOverview`（报告摘要、打卡、蜜豆、推荐商品） | 可选（未登录返回演示概览） | 500 |
| getQuestionnaire | GET `/questionnaire` | 无 | `{ questions: DiagnosisQuestion[8] }` | 否 | 500 |
| listProducts | GET `/products` | query: `q, category, sort` | `{ items: ProductWithFit[], total }` | 否 | 400, 500 |
| getProduct | GET `/products/{id}` | path: id | `ProductDetailResult`（含 fitScore、reasons、related、favorite） | 可选 | 404, 500 |
| listIngredients | GET `/ingredients` | query: `q, verdict` | `{ items: IngredientFaq[], total }` | 否 | 400, 500 |
| listReports | GET `/reports` | 无 | `{ items: ReportListItem[], stats }` | 是 | 401, 500 |
| getReport | GET `/reports/{id}` 或 `/reports/latest` | path: id 可选 | `{ report: AnalysisReport, isDemo }` | 是（演示报告除外） | 401, 404 |
| submitAnalysis | POST `/analysis` | body: `{ answers, hasPhoto, photoQuality? }` | `AnalysisReport` | 可选 | 400（漏答）, 422 |
| getProfileOverview | GET `/profile/overview` | 无 | `ProfileOverview`（user、beans、coupons、member 等） | 是 | 401 |
| getCheckinOverview | GET `/checkins/today` | 无 | `CheckinOverview`（status、tasks、beans） | 是 | 401 |
| checkIn | POST `/checkins` | 无 | `{ awarded, rewardPoints, day, status, beans }` | 是 | 401, 409（重复打卡） |
| toggleCareTask | POST `/checkins/care-tasks` | body: `{ key }` | `{ done: string[] }` | 是 | 400, 401 |
| toggleFavorite | POST `/favorites/{productId}/toggle` | path: productId | `{ favorites: string[], favorite }` | 是 | 401, 404 |
| updatePhone | POST `/user/phone` | body: `{ phone }`（11 位大陆手机号） | `{ phoneMasked }` | 是 | 400（格式错误）, 401 |
| listMessages | GET `/advisor/messages` | 无 | `{ messages: ChatMessage[], suggestions }` | 可选 | 500 |
| sendAdvisorMessage | POST `/advisor/messages` | body: `{ text }` | `{ reply: ChatMessage }` | 可选 | 400（空文本）, 429 |
| claimCoupon | POST `/coupons/{id}/claim` | path: 券模板 id | `{ coupon, beans }` | 是 | 400（积分不足）, 409（已领） |

### 5.2 与并行后端真实接口的只读核对结果（重要：第六阶段合并需做路径/DTO 映射）

本任务只读检查了当前工作区 `hairbee/services/api/app/` 下其他任务已生成的 FastAPI 路由，全部真实后端接口均以 `/api/v1` 为前缀，但与前端 `httpAdapter.ts` 暂定路径存在差异，**切勿在第六阶段直接改个环境变量就宣称联通**，需按下表在 `httpAdapter.ts` 或后端聚合层做适配：

| 业务域 | 并行后端真实接口（只读核对） | 前端 httpAdapter 暂定接口 | 合并建议 |
|---|---|---|---|
| 照片/分析/问卷/报告 | `POST /api/v1/analyses`（建任务）→ `POST /analyses/{id}/photos`（multipart 上传）→ `PUT /analyses/{id}/questionnaire`（提交问卷）→ `POST /analyses/{id}/start` → 轮询 `GET /analyses/{id}` → `GET /analyses/{id}/report`；`GET /reports/{report_id}` | `POST /analysis`、`GET /questionnaire`、`GET /reports` | 第 3 阶段后端问卷嵌入在分析流程而非独立 `/questionnaire`，需在 `httpAdapter` 或 BFF 聚合层封装「建任务+上传+交问卷+启动+轮询」状态机。第 3 阶段当前为匿名会话（UUID 资源，暂不校验 Authorization）。 |
| 商品/推荐/成分 | `GET /api/v1/products`、`GET /api/v1/products/{product_id}`（UUID 或 product_uid）、`POST /api/v1/recommendations`、`GET /api/v1/knowledge/search` | `GET /products`、`POST /favorites/{id}/toggle` | 商品列表分页参数（`page/page_size`）与商品 ID（UUID / `prod-001` 映射）需统一；成分检索可映射到 `/knowledge/search` 知识库接口。 |
| 用户中心/打卡/券/收藏 | 前缀均为 `/api/v1/user-center/*`：`GET /overview`、`POST /phone/send-code` + `POST /phone/bind`、`GET/POST/DELETE /favorites`、`POST /checkins`、`GET /checkins/today`、`POST /checkins/rewards/claim`、`GET /coupons` + `POST /coupons/{template_id}/claim`；认证走 `POST /api/v1/auth/login` | `/profile/overview`、`/user/phone`、`/favorites/{id}/toggle`、`/checkins` 等 | 路径前补 `/user-center` 前缀；手机绑定后端采用「发短信验证码 + 验证码绑定」两步，前端目前仅有单步手机号弹层，第六阶段需补验证码输入步骤；收藏取消用 `DELETE /favorites/{favorite_id}`（需 favorite_id 而非 productId）。 |

---

## 6. 新增依赖及版本

本工作区 `package.json`（独立安装于本目录 `node_modules`，未改动其他任务的依赖文件）：

**运行时 dependencies**
- `vue` `^3.5.13`
- `vue-router` `^4.5.0`
- `lucide-vue-next` `^0.468.0`（线性图标库）

**开发依赖 devDependencies**
- `vite` `^6.0.5`
- `@vitejs/plugin-vue` `^5.2.1`
- `typescript` `^5.7.2`（lock 实际安装 `5.9.3`）
- `vue-tsc` `^2.2.0`（lock 实际安装 `2.2.12`）
- `@types/node` `^22.10.2`
- `playwright-core` `^1.49.1`（使用本机已安装 Microsoft Edge `C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe` 驱动，无需下载 Chromium）

---

## 7. 环境变量清单

文件：`.env.example`（复制为 `.env.local` 或 `.env` 生效；Vite 读取）：

| 变量 | 默认值 | 说明 |
|---|---|---|
| `VITE_API_MODE` | `mock` | `mock` = 本地 Mock 适配层（离线可演示）；`remote` = 请求真实 `/api/v1` 服务 |
| `VITE_API_BASE_URL` | `/api/v1` | 后端 API 基础地址（若跨域可填 `http://127.0.0.1:8000/api/v1`） |
| `VITE_USE_MOCK` | `true` | 兼容保留开关，当前逻辑以 `VITE_API_MODE` 为准 |

另：remote 模式下用户令牌读取自浏览器 `localStorage.getItem("fxm:token")`。本阶段不涉及任何大模型密钥，DeepSeek / 视觉模型密钥均由服务端持有，前端不配置、不暴露。

---

## 8. 与其他模块的依赖关系

1. **第一阶段 `01-foundation`（基础架构/数据库/基础设施）**
   - 本阶段未依赖其数据库表结构，本地用内存 + localStorage Mock。
   - 合并时依赖其统一鉴权机制（JWT / Session）、CORS 配置（remote 跨端口访问需后端允许前端源）与 `/api/v1` 路由挂载。
2. **第三阶段 `03-ai-agents`（AI 检测与智能体）**
   - 报告的数据结构（画像标签、四维指标、置信度、注意事项、非医疗免责声明）按第三阶段常见输出语义设计；但前端当前 `AnalysisReport` DTO 为 UI 友好结构，合并时需映射后端 `ReportOut` 字段。
   - 真实照片视觉分析需接入第三阶段 `POST /analyses/{id}/photos` 与质检结果（当前 `PhotoView` 的 `ImageQuality` 仅为本地模拟尺寸/格式检查，未虚构视觉模型已联通）。
3. **第四阶段 `04-recommendation`（推荐引擎与商品库）**
   - 前端商品 `id`（`prod-001`~`prod-006`）、匹配度 `fitScore`（0–100）、`reasons` 与后端推荐引擎 `POST /recommendations` 输出需要对齐（后端商品 ID 为 UUID / `product_uid`，分数维度权重与前端标签加权规则不同）。
4. **第五阶段 `05-user-center`（用户中心）**
   - 蜜豆（积分）、优惠券模板与领取、会员成长值、打卡奖励、收藏 ID 与手机号绑定均依赖第五阶段接口（见 5.2 路径映射表）。
   - 顾问模块前端当前在 Mock 适配层内置 `src/domain/advisor.ts` 规则回复；接入真实大模型对话后，应由服务端返回 `text / productIds / ingredientIds / action / disclaimer` 结构，前端 `ChatMessage` 类型已预留这些字段。

---

## 9. 模拟数据所在位置

> 明确边界：模拟数据仅存在于 `src/data/`、`src/domain/`（Mock 规则）与 `src/services/mockAdapter.ts`，**未作为接口响应写死在页面模板中**（页面统一通过 `api.*` 异步获取）。

| 内容 | 文件位置 |
|---|---|
| 8 道问卷题目、选项权重、6 类发质画像文案与成分目标 | `src/data/questionnaire.ts` |
| 6 款演示商品（名称、价格、规格、成分、功效标签、注意点、paletteKey） | `src/data/products.ts`（配色映射拆至 `src/theme/palettes.ts`） |
| 成分百科与 FAQ（泛醇、水杨酸、氨基酸表活、角蛋白、硅油、烟酰胺等） | `src/data/ingredients.ts` |
| 画像打分、商品匹配度排序、综合报告评分生成（Mock 算法，非视觉模型） | `src/domain/recommendation.ts` |
| 顾问规则回复与推荐卡/成分卡关联 | `src/domain/advisor.ts` |
| 预置历史报告 4 份（62/69/73 分等）、初始蜜豆 130、初始优惠券、打卡演示状态、异步延迟与模拟异常 | `src/store/index.ts`（初始态）与 `src/services/mockAdapter.ts` |
| 模拟照片质量参数（尺寸、清晰度评分等） | `src/views/PhotoView.vue`（仅本地预览元信息，分析请求只传 `hasPhoto` 与 `photoQuality` 给 Mock） |

---

## 10. 已知问题

1. **技术栈形态差异（需第六阶段决策）**：协调补充指令提出用户端使用 `uni-app`，而本阶段启动时用户原始指令要求「高保真开发 + 浏览器逐页检查 375/390/430」。本任务在独立工作区采用 **Vue 3 + TypeScript + Vite + vue-router 的 H5 Web 工程**交付，未引入 uni-app 运行时。若第六阶段统一要求 uni-app 小程序端，可将本阶段 12 个页面的 `<template>`/样式/领域规则/适配层迁移为 uni-app 页面（替换 DOM 专属 API：FileReader、window.scrollTo、localStorage → `uni.getStorageSync`、路由 `router.push` → `uni.navigateTo`）。当前 H5 版本可直接嵌入 WebView 或作为移动端 H5 使用。
2. **后端接口路径与 DTO 尚未联通**：`httpAdapter.ts` 当前接口地址为按前端页面需求设计的契约，未直接对齐 5.2 所列后端真实路径；切换 `VITE_API_MODE=remote` 前必须先完成路径映射与字段转换。
3. **照片视觉分析为 Mock**：本地仅做文件格式/大小/预览与模拟质检文案，未调用真实视觉识别模型（遵循「不虚构模型能力」原则，页面明确标注分析供日常参考）。
4. **购买闭环为交互反馈**：商品详情「立即购买」为订单确认/演示提示弹层，未接入真实微信支付或订单后端。
5. **AI 顾问在 Mock 模式下为规则匹配**：关键词/意图规则回复（`src/domain/advisor.ts`）虽覆盖 11 类常见意图并返回商品/成分卡，但并非真实 LLM 流式输出。
6. **商品与成分数据规模为演示集**：6 款商品、若干核心成分词条；成分搜索仅覆盖库内词条。

---

## 11. 尚未完成功能

- 真实 `/api/v1` 联调（依赖第六阶段统一映射路由、认证 Token 获取与 DTO 转换）。
- 短信验证码绑定手机号流程（当前为演示用直接校验手机号格式并脱敏展示）。
- 真实微信支付下单、订单列表与物流查看页（原 12 页范围之外）。
- 微信小程序原生相机拍摄/相册授权组件与 uni-app 跨端编译（见已知问题 1）。
- 分享海报调用微信原生保存相册接口（当前 H5 为海报预览弹层 + 保存提示）。

---

## 12. 实际测试结果

测试环境：Windows，Node（支持 Vite 6），Microsoft Edge（Playwright `playwright-core` 驱动，headless，移动触控模拟 `isMobile: true, hasTouch: true, deviceScaleFactor: 2`），Vite dev server `http://127.0.0.1:5188`。

### 12.1 类型检查与构建
- `npm run typecheck`（`vue-tsc --noEmit`）：**通过，0 错误**。
- `npm run build`（生产构建）：**通过**（12 个页面全部代码分割懒加载，入口 JS gzip 约 47.6 KB）。

### 12.2 三档移动端宽度逐页审计（`npm run qa:capture`，最终代码全量重跑）
每档覆盖全部 **12 个页面**（首页、商品推荐、商品详情、成分查询、拍照检测、发质问卷、分析进度、发质报告、AI 洗护顾问、个人中心、养护打卡、历史报告），检测 `scrollWidth == clientWidth`（无横向溢出）、元素右边界越界、文本裁切（textClip）、控制台报错与页面异常：

| 宽度 | 视口高度 | 页面数 | 横向溢出 | 越界元素 (bad) | 文字裁切 (clip) | JS/Console 错误 |
|---|---|---|---|---|---|---|
| 375 px | 812 px | 12/12 | 0 | 0 | 0 | 0 |
| 390 px | 844 px | 12/12 | 0 | 0 | 0 | 0 |
| 430 px | 932 px | 12/12 | 0 | 0 | 0 | 0 |

此外已逐张人工目检首屏/中部/底部/弹层截图（含 375px 与 430px 个人中心、报告页、首页、问卷、商品详情、打卡、历史页底部按钮与 TabBar 间距），确认无顶部重叠、底部遮挡与异常换行。

### 12.3 端到端业务交互测试
- `npm run qa:e2e`：**30/30 全部通过**，Console errors: none。
  覆盖：首页 CTA、未选照片/未勾选授权拦截、真实文件上传预览、示例照片、隐私弹层、8 题作答自动推进、分析进度自动跳转 82 分新报告、个人中心蜜豆与报告数联动、打卡 +20 蜜豆与第 7 天权益文案、手机号绑定脱敏、收藏、搜索「泛醇」、分类筛选、价格排序、详情购买反馈、成分展开、顾问 5 类问答与卡片跳转、历史筛选与切换旧报告、打卡页清单与奖励、分享海报弹层、跳过照片仅做问卷路径。
- `npm run qa:extra`：**13/13 全部通过**，Console errors: none。
  覆盖：顾问计划/用法/历史分支及跳转、会员/优惠券/邀请/关于弹层、订阅开关保存、反馈提交、演示数据重置、刷新后打卡状态保持、商品空状态清空、三项洗护清单全勾选。
- 桌面宽屏（1440×1000）抽验：页面容器居中限宽（移动端品牌画布居中呈现，左右衬暖色品牌背景），无布局散架。

---

## 13. 后续合并注意事项

1. **不要直接覆盖其他任务目录**：本阶段成果全部在独立工作区根目录；合并代码时按文件清单拷贝或 `git remote add` 后 cherry-pick `4eb6d53`（及文档提交），切勿把 `hairbee/`、`worktrees/` 目录带入提交（已在 `.gitignore` 忽略）。
2. **先对齐技术栈决策**：确认用户端最终载体（H5/WebView 直接使用 vs 迁移 uni-app）。若保留 H5，注意 hash 路由（`#/...`）可直接静态托管；若切 history 模式需配置服务端回退 `index.html`。
3. **适配层集中改造，不动页面**：只需修改 `src/services/httpAdapter.ts` 的路径与请求/响应转换（见 5.2 映射表），页面组件零改动即可切换 `remote`；若后端缺少聚合接口（如 `getHomeOverview`），建议在 `httpAdapter` 内 `Promise.all` 并发拉取 `/user-center/overview` + 当前报告后组装。
4. **商品 ID 统一**：Mock 使用 `prod-001`~`prod-006`，后端使用 UUID/`product_uid`；第六阶段需确保 `ProductDetailView` 路由参数透传真实 `product_uid` 或 UUID，且 `ProductVisual` 的 `paletteKey` 对未知商品有默认 fallback（已实现默认 fallback）。
5. **鉴权流程补全**：个人中心与打卡在真实模式下要求登录 Token（第五阶段 `POST /api/v1/auth/login` 返回 token 后写入 `localStorage["fxm:token"]`）；未登录时应先跳登录或引导一键授权，而非直接暴露 401 报错。手机号绑定需补短信验证码 UI。
6. **图片上传改 multipart**：真实照片上传必须使用 `FormData`（`POST /analyses/{id}/photos`，字段名以第三、一阶段 schema 为准），不能沿用 `httpAdapter` 默认的 JSON `Content-Type`；`httpAdapter` 的 `request()` 当前仅支持 JSON body，上传时需扩展 FormData 分支。
7. **本机联调代理**：`vite.config.js` 当前端口固定 `5188`（`strictPort: true`），如后端运行在 `8000`，跨域联调建议配置 Vite `server.proxy` 将 `/api` 代理到后端，避免 CORS 问题。

---

## 14. 当前代码所在分支或工作目录

- 分支：`feature/02-frontend`（独立 Git 仓库，工作区根目录初始化）
- 绝对工作目录：`D:\新建文件夹 (2)\spaces\2026_12_23_18-57-46`
- 本地预览：Vite dev server 已在 `http://127.0.0.1:5188/` 启动（若进程已结束，执行 `npm install && npm run dev` 即可恢复）。
- 隔离保留：按要求保留现有独立工作区，未迁移、未合并其他任务分支。

---

## 15. 对应提交记录或可交付源码位置

- 源码与测试主提交：`4eb6d53` — `feat(02-frontend): complete 12 high-fidelity user pages with mock/http adapters and 3-width QA`（分支 `feature/02-frontend`）
- 交接文档提交：`feature/02-frontend` 分支 HEAD（紧随 `4eb6d53` 之后、提交信息为 `docs(handover): add 02-frontend handover document` 的独立提交，仅新增本文件，执行 `git log -2` 可查完整哈希）。
- 可交付源码完整位置：`D:\新建文件夹 (2)\spaces\2026_12_23_18-57-46`（包含全部 `.vue` 源码、TypeScript 领域/适配层代码、测试脚本 `scripts/`、JSON 测试报告 `docs/qa/*-report.json` 及本地 PNG 截图目录 `docs/qa/375|390|430|flows/`）。
