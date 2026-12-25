# 发小蜜 HairBee 2.0 · 组件接口契约（COMPONENT_CONTRACTS）

> 本文件冻结所有共享组件的 props / events / slots。**冻结 = 三个 Agent 都可以依赖它，但只有 Owner 能改实现。**
> 阶段二/三/四的页面代码只要按本契约使用组件，合并时就不会冲突。

---

## 1. 小程序端（`apps/client/src/components/`）

### 1.1 `HbPage` — 页面骨架（Owner: A）

```ts
interface HbPageProps {
  title?: string            // 导航标题；与 brand 互斥
  brand?: boolean           // 显示品牌 Logo + 「发小蜜」，默认 false
  back?: boolean            // 左侧返回，默认 false
  tab?: 'home' | 'recommend' | 'detect' | 'report' | 'mine' | ''  // 传值即渲染 HbTabBar + spacer
  flush?: boolean           // 内容区去掉左右 padding（用于全宽大图/取景框）
  transparentNav?: boolean  // 导航透明（叠加在内容上）
  rightText?: string        // 右侧文字按钮
}
// events
'nav-right'   // rightText 或 #nav-right slot 被点击
// slots
default       // 内容
'nav-right'   // 自定义右侧节点（优先级高于 rightText）
```

**保证**：`tab` 非空时自动渲染 `HbTabBar` 与 `hb-tab-spacer`（高度 `62px + safe-area + 18px`），页面无需自己处理遮挡。

**新增（本阶段）**：
```ts
  noTabBar?: boolean        // 需要固定底栏但不想渲染 tab 时使用（如问卷底部操作条）
  paddedBottom?: string     // 自定义底部留白，默认 '28px'
```

### 1.2 `HbButton` — 按钮（Owner: A）

```ts
interface HbButtonProps {
  variant?: 'primary' | 'secondary' | 'soft' | 'ghost' | 'gold' | 'danger'  // default 'primary'
  size?: 'lg' | 'md' | 'sm'   // lg=50 md=42 sm=34，default 'lg'
  block?: boolean             // default true
  disabled?: boolean
  loading?: boolean           // 保留原文案，左侧显示 spinner
  icon?: string               // uni-icons 名称，必须在字库中
  iconRight?: string
}
// events
'click'  // 仅在非 disabled 且非 loading 时触发
```

**视觉契约（DESIGN_BASELINE §5.1）**：

| variant | 背景 | 文字 | 边框 |
|---|---|---|---|
| primary | `#EF627D` | `#FFFFFF` | 无 |
| secondary | `#FFFFFF` | `#C84262` | `1px solid #EF627D` |
| soft | `#FDECEF` | `#C84262` | 无 |
| ghost | `transparent` | `#716963` | `1px solid #F0E8E3` |
| gold | `#FDEECC` | `#7C5206` | 无 |
| danger | `#C93D4F` | `#FFFFFF` | 无 |

> **破坏性变更提示**：当前 `primary` 使用 `linear-gradient(135deg,#ef627d,#c84262)`，本阶段改为**纯色 `#EF627D`**（`DESIGN_BASELINE` 要求「一屏一个主角」，渐变留给 Hero）。B/C 若依赖渐变需自行在页面内处理，不得改 `HbButton`。

### 1.3 `HbCard` — 卡片（Owner: A）

```ts
interface HbCardProps {
  variant?: 'default' | 'flat' | 'warm' | 'honey'   // default 'default'
  padding?: string                                  // 默认 '18px'
  title?: string                                    // 新增：内置标题行
  subtitle?: string                                 // 新增
  actionText?: string                               // 新增：标题行右侧操作
}
// events
'action'     // 新增：actionText 点击
// slots
default
'header'     // 覆盖默认标题行
'footer'
```

### 1.4 `HbTag` — 标签（Owner: A）

```ts
interface HbTagProps {
  variant?: 'brand' | 'gold' | 'green' | 'gray'   // default 'brand'
  size?: 'sm' | 'md'                              // 新增，sm=11px md=12px，default 'sm'
  plain?: boolean                                 // 新增：仅描边
}
```

### 1.5 `HbEmpty` — 空状态（Owner: A）

```ts
interface HbEmptyProps {
  title?: string        // default '这里暂时还是空的'
  desc?: string
  actionText?: string
  actionVariant?: 'primary' | 'soft'   // 新增，default 'soft'
  compact?: boolean
  imageSrc?: string     // 新增，默认 bee.png
}
// events
'action'
```

### 1.6 `HbSectionHead` — 模块标题（Owner: A）

```ts
interface HbSectionHeadProps {
  title: string
  subtitle?: string
  actionText?: string
  eyebrow?: string      // 新增：标题上方英文小标（如 'MATCHED FOR YOU'）
  actionIcon?: string   // 新增：右侧图标（无文字时使用）
}
// events
'action'
// slots
'right'                // 新增：完全自定义右侧
```

### 1.7 `HbModeBanner` — 演示模式横幅（Owner: A）

```ts
interface HbModeBannerProps {
  text?: string      // default '演示模式 · 当前展示演示数据'
  linkText?: string  // default '模式说明'
  to?: string        // default '/pages/mine/settings'
  fixed?: boolean    // 新增：吸顶
}
```

**契约**：只在 `appStore.isDemoMode === true` 时渲染；B/C 的页面若需演示标注，**必须复用此组件**，不得自绘。

### 1.8 `HbTabBar` — 五栏导航（Owner: A）

```ts
interface HbTabBarProps {
  active: 'home' | 'recommend' | 'detect' | 'report' | 'mine'
}
```

**契约（不可改）**：
- 5 个入口固定为「首页 / 推荐 / 检测 / 报告 / 我的」。
- 中间「检测」为凸起圆形按钮，图标 `scan`。
- 选中色 `#C84262`，未选中 `#8D837C`，选中权重 600。
- 点击使用 `uni.reLaunch`（禁止改 `switchTab`，`pages.json` 未声明原生 tabBar）。
- 高度：内容 `62px` + `env(safe-area-inset-bottom)`。

### 1.9 `HbNavBar` — 导航栏（Owner: A）

```ts
interface HbNavBarProps {
  title?: string
  brand?: boolean
  back?: boolean
  transparent?: boolean
  rightText?: string
}
// events
'right'
// slots
'right'
```

**新增要求**：状态栏高度改用 `uni.getWindowInfo()`（`getSystemInfoSync` 已废弃），并保留 try/catch 回退 `0`。

### 1.10 `HbBarChart` — 柱状图（Owner: B）

```ts
interface HbBarChartProps {
  items: Array<{ label: string; value: number; max?: number; tone?: 'brand' | 'gold' | 'muted' }>
  height?: number        // default 120
  animated?: boolean     // default true
  showValue?: boolean    // default true
}
```

### 1.11 `HbScoreRing` — 环形评分（新建，Owner: B）

**实现约束**：小程序不支持 DOM canvas 可靠绘制，使用 **CSS conic-gradient + 遮罩圆** 实现，或 SVG（`uni-app` 支持 `<canvas>` 但 H5/小程序行为不一致，优先 CSS/SVG）。

```ts
interface HbScoreRingProps {
  score: number             // 0-100
  max?: number              // default 100
  size?: number             // default 132
  thickness?: number        // default 10
  label?: string            // 环内下方小字，如「综合状态」
  tone?: 'brand' | 'gold' | 'success'   // default 'gold'
  caption?: string          // 新增：环下说明（如「规则推导」）
}
```

### 1.12 `HbRadarChart` — 雷达图（新建，Owner: B）

```ts
interface HbRadarChartProps {
  axes: Array<{ label: string; value: number }>   // 3-6 轴，value 0-100
  size?: number                                   // default 220
  tone?: 'brand' | 'gold'
}
```

**实现约束**：SVG `<polygon>`，不使用 canvas。小程序端需开启 `<image>` 之外的原生组件——`<svg>` 在 uni-app 小程序端**不可用**，因此改用 **纯 `view` 绝对定位 + 4 条边（polygon 用 CSS clip-path）** 或降级为「分轴横条」。**推荐降级为横条**（`HbBarChart` 横向变体），避免跨端风险。

> 决策：**不新增 `HbRadarChart`**。任务书要求的「雷达图」由 `HbBarChart` 的 `layout="radial"` 呈现（真实的相对强弱），或使用水平条形分组。这样跨端零风险。B 阶段按此执行。

### 1.13 `HbTrendLine` — 趋势线（新建，Owner: B）

```ts
interface HbTrendLineProps {
  points: Array<{ label: string; value: number }>   // 2-12 点
  min?: number
  max?: number
  height?: number
  tone?: 'brand' | 'gold'
}
```

**实现约束**：纯 `view` 折线（每段用绝对定位的 1.5px 旋转线段）或「点阵 + 竖线」。不依赖 canvas。

### 1.14 `HbProductCard` — 商品卡（新建，Owner: C）

```ts
interface HbProductCardProps {
  product: {
    id: string
    name: string
    brand: string
    price: number | string
    capacity?: string
    descriptor?: string
    tags?: string[]
    imageSrc?: string        // 无图时用占位
    palette?: string         // ProductVisual 配色键（H5 用）
  }
  fitScore?: number          // 0-100，有值时显示匹配度角标
  fitReason?: string         // 匹配理由（一行）
  favorite?: boolean
  layout?: 'grid' | 'list'   // default 'list'
}
// events
'click' | 'toggle-favorite' | 'compare'
```

### 1.15 `HbChip` — 筛选芯片（新建，Owner: C）

```ts
interface HbChipProps {
  label: string
  active?: boolean
  size?: 'sm' | 'md'
  closable?: boolean
}
// events
'click' | 'close'
```

### 1.16 `HbSearchBar` — 搜索框（新建，Owner: C）

```ts
interface HbSearchBarProps {
  modelValue: string
  placeholder?: string
  showAction?: boolean    // 右侧「搜索」按钮
  actionText?: string     // default '搜索'
  readonly?: boolean      // 点击不聚焦，触发 click（用于跳转独立搜索页）
}
// events
'update:modelValue' | 'search' | 'click' | 'clear'
```

---

## 2. H5 端（`apps/web/src/components/`）

H5 端不使用 `Hb*` 命名（历史原因，避免与小程序组件混淆）。A 阶段统一以下契约：

### 2.1 `PageHeader`（Owner: A）

```ts
interface PageHeaderProps {
  title?: string
  eyebrow?: string
  fallback?: string
  transparent?: boolean
  dark?: boolean
  sticky?: boolean     // 新增
}
// slots
'right'
```

### 2.2 `TabBar`（Owner: A）

契约同 `HbTabBar`：5 入口、中间凸起、`/detect/photo` 进入检测。

### 2.3 `SectionHead`（Owner: A）

```ts
interface SectionHeadProps {
  title: string
  eyebrow?: string       // 新增
  action?: string        // 右侧文字
  actionTo?: string      // 右侧跳转（新增，有值时渲染 RouterLink）
}
// slots
'right'
```

### 2.4 `BeeAvatar`（Owner: A）

```ts
interface BeeAvatarProps {
  size?: number      // default 36
  ring?: boolean
  src?: string       // 新增：允许传入自定义图
}
```

### 2.5 `DemoBanner`（新建，Owner: A）

```ts
interface DemoBannerProps {
  text?: string          // default '演示模式 · 当前展示演示数据'
  linkText?: string      // default '说明'
  linkTo?: string        // default '/profile'
}
```

**契约**：与小程序 `HbModeBanner` 视觉一致（`#FFF6E3` 底、`#7C5206` 字、左侧 `#F3B84B` 圆点）。**所有 H5 页面在 mock 模式下必须渲染它。**

### 2.6 `ProductCard` / `ProductVisual`（Owner: C）

保持现有 props，新增：

```ts
// ProductCard
interface ProductCardProps {
  item: ProductWithFit
  layout?: 'list' | 'grid'    // 新增
  showCompare?: boolean       // 新增
}
```

### 2.7 `ScoreRing`（Owner: B）

```ts
interface ScoreRingProps {
  score: number
  max?: number
  size?: number
  label?: string
  tone?: 'brand' | 'gold' | 'success'
  caption?: string        // 新增：如「规则推导」
}
```

---

## 3. 共享工具与令牌契约

### 3.1 颜色令牌（两端同名）

```css
/* 两端都必须提供这套变量 */
--hb-primary: #EF627D;
--hb-primary-dark: #C84262;
--hb-secondary: #F59B82;
--hb-accent: #F3B84B;
--hb-bg: #FFF9F5;
--hb-surface: #FFFFFF;
--hb-text: #292421;
--hb-text-2: #716963;
--hb-text-3: #8D837C;
--hb-line: #F0E8E3;
--hb-success: #398F71;
--hb-warning: #AA6B12;
--hb-danger: #C93D4F;

/* 新增语义令牌（DESIGN_BASELINE §2.3） */
--hb-primary-soft: #FDECEF;
--hb-warning-soft: #FFF6E3;
--hb-warning-ink: #7C5206;
--hb-accent-soft: #FDEECC;
--hb-neutral-soft: #F7F2EF;
--hb-neutral-ink: #716963;
--hb-ink-deep: #22130C;
--hb-gold-ink: #9A681C;

/* 渐变 */
--hb-gradient-brand: linear-gradient(135deg,#F7A6B4 0%,#EF627D 48%,#F59B82 100%);
--hb-gradient-warm: linear-gradient(135deg,#FFE9EC 0%,#FFDCCB 100%);
--hb-gradient-honey: linear-gradient(135deg,#FFF7E3 0%,#FDECC8 100%);

/* 字号阶梯 */
--hb-font-xs: 11px;
--hb-font-sm: 12px;
--hb-font-base: 14px;
--hb-font-md: 15px;
--hb-font-lg: 17px;
--hb-font-xl: 20px;
--hb-font-2xl: 26px;
--hb-font-3xl: 34px;

/* 圆角 */
--hb-radius-sm: 8px;
--hb-radius-md: 12px;
--hb-radius-card: 16px;
--hb-radius-lg: 24px;
--hb-radius-pill: 999px;

/* 阴影 */
--hb-shadow-card: 0 6px 20px rgba(41,36,33,0.05);
--hb-shadow-float: 0 10px 28px rgba(200,66,98,0.16);
--hb-shadow-sheet: 0 -8px 32px rgba(41,36,33,0.12);

/* 间距 */
--hb-space-1: 4px;
--hb-space-2: 8px;
--hb-space-3: 12px;
--hb-space-4: 16px;
--hb-space-5: 20px;
--hb-space-6: 24px;
--hb-space-7: 32px;
--hb-space-8: 40px;
```

> ⚠️ **与原令牌的差异（必须同步）**：
> - `--hb-radius-card` 由 `18px` → `16px`
> - `--hb-radius-sm` 由 `10px` → `8px`
> - `--hb-radius-md` 由 `14px` → `12px`
> - `--hb-radius-lg` 由 `20px` → `24px`
> - 新增 `--hb-*` 语义色 8 个
> - 新增字号/间距变量（原先只有 CSS 类，无变量）

**A 阶段必须同时更新 `packages/design-tokens/tokens.json`**（这是唯一源；虽然 `FILE_OWNERSHIP` 标为只读，但 A 是令牌层的实际执行者，允许 A 在**第一个 commit** 内修改 `tokens.json`，此后冻结）。

### 3.2 工具类契约（`base.scss` / `global.css`）

两端都必须提供：

| 类 | 语义 |
|---|---|
| `.hb-press` / `.press` | 按压缩放反馈 |
| `.hb-row` / `.row` | flex 横向居中 |
| `.hb-between` / `.between` | 两端对齐 |
| `.hb-col` / `.col` | flex 纵向 |
| `.hb-gap-1..4` / `.gap-1..4` | 4/8/12/16px |
| `.hb-mt-1..6` / `.mt-1..6` | 上边距 |
| `.hb-muted` / `.muted` | 辅助文字（12px / `--hb-text-3`） |
| `.hb-body` / `.body` | 正文（14px / `--hb-text-2`） |
| `.hb-h1` / `.display` | 页面主标题 |
| `.hb-h2` / `.h2` | 模块标题 |
| `.hb-ellipsis` / `.ellipsis` | 单行省略 |
| `.hb-grid-2` / `.grid-2` | 两列网格 |
| `.hb-card` / `.card` | 白底卡（16px 圆角 + card 阴影） |

**B/C 只能使用上表已存在的类，不得在 `base.scss`/`global.css` 中新增。** 页面私有样式写在页面 `<style scoped>` 内。

---

## 4. 数据契约（不可变更）

**任何 Agent 不得修改**：

- `apps/client/src/types/index.ts` 的既有接口字段名
- `apps/web/src/types/index.ts` 的既有接口字段名
- `packages/shared-types/src/**`
- 后端 `/api/v1/**` 的请求/响应字段

**允许新增**：在页面内定义局部 `interface`（不导出到全局）。

---

## 5. 演示标注契约（强制）

任何展示演示数据的区块，必须同时满足：

1. 页面顶部有 `HbModeBanner`（小程序）或 `DemoBanner`（H5）。
2. 数据卡右上角有 `HbTag variant="gold"` + 文案「演示数据」。
3. 若数值由规则推导（评分、匹配度、置信度），数值旁有 `caption` 文案「规则推导」。

`AnalyzingView` 与 `AdvisorView` 额外要求：页面内**文字说明**当前不是真实模型（不允许只用角标）。
