# 视觉与组件设计规范（DESIGN_SYSTEM）

## 1. 设计定位与品牌 IP

- 关键词：蜂蜜、自然、柔和、清洁、科学洗护、健康生活、轻盈、舒适。
- 品牌 IP：原创圆润金黄色小蜜蜂（大眼睛、柔和触角、蜂蜜金与深棕条纹，避免低幼廉价卡通风）。
- 品牌素材位置：`apps/client/src/static/brand/` 与 `apps/admin/public/brand/`，统一包含 `bee.png`（透明底 IP）、`bee-avatar.png`（头像圆形底）；由 `scripts/generate_brand_assets.py` 使用 Pillow 程序化绘制生成，可随时替换同名文件而不改代码。

## 2. 颜色系统（严格对齐总指令）

唯一令牌源：`packages/design-tokens/tokens.json`；同步文件：`apps/client/src/styles/tokens.scss`（运行时 CSS 变量 `--hb-*`）、`apps/web/src/styles/tokens.css` 与 `apps/admin/src/styles/tokens.css`。

- 同步说明：tokens v2.0（依据 `docs/ui-upgrade/DESIGN_BASELINE.md`，字号收敛为 8 级、圆角 5 级、新增 8 个语义浅底/深字色）已同步到用户端 H5（`apps/web/src/styles/tokens.css`）与小程序端（`apps/client/src/styles/tokens.scss`）；`apps/admin/src/styles/tokens.css` 目前只同步核心色与管理端侧边栏色，尚未纳入 v2.0 的字号阶梯、圆角、阴影与语义浅底色。下方色表与第 3 节的字号/圆角数值是早期摘要，完整令牌以 `tokens.json` 为准。

| 用途 | 色值 | 变量名（用户端） |
|---|---|---|
| 品牌主色（蜜桃玫红） | `#EF627D` | `--hb-primary` |
| 品牌深色 | `#C84262` | `--hb-primary-dark` |
| 品牌辅助色（蜜桃橙） | `#F59B82` | `--hb-secondary` |
| 品牌强调色（蜂蜜金） | `#F3B84B` | `--hb-accent` |
| 页面背景 | `#FFF9F5` | `--hb-bg` |
| 卡片背景 | `#FFFFFF` | `--hb-surface` |
| 一级文字 | `#292421` | `--hb-text` |
| 二级文字 | `#716963` | `--hb-text-secondary` |
| 辅助文字 | `#8D837C` | `--hb-text-tertiary` |
| 分割线 | `#F0E8E3` | `--hb-line` |
| 成功 | `#398F71` | `--hb-success` |
| 警告 | `#AA6B12` | `--hb-warning` |
| 错误 | `#C93D4F` | `--hb-danger` |
| 管理端侧边栏 / 背景 | `#25211F` / `#F6F3F1` | admin `--admin-sidebar` / `--admin-bg` |

- 暖粉至蜜桃橙渐变 `--hb-gradient-brand`（`#F7A6B4 → #EF627D → #F59B82`）仅用于启动页、首页核心 Hero、检测核心按钮等重点品牌区域，不做大面积滥用。
- 浅色背景正文使用 `#292421`/`#716963`，不使用白色小字放在浅蜜桃底色上造成对比度不足。

## 3. 排版、间距、圆角与阴影

- 基础设计宽度：375px；页面左右内边距 `16px`；模块间距 `16px`；卡片内边距 `16–20px`。
- 圆角：卡片 `16px`（`--hb-radius-card`），大容器/面板 `20px`，普通按钮 `12px`，标签 `8px`，核心圆形检测钮为正圆。
- 按钮高度：主要按钮 `48px`（默认大号）/ 普通 `42px` / 小号 `36px`（非主触控场景）；最小可点击区域不小于 `44px`。
- 字号：页面大标题 `26–28px` 加粗；模块标题 `20px` 半粗；卡片标题 `17px`；正文 `14–15px`；辅助文字 `12–13px`；核心数字 `28px`。
- 字体栈：`-apple-system, BlinkMacSystemFont, "PingFang SC", "HarmonyOS Sans SC", "Microsoft YaHei", "Noto Sans SC", sans-serif`（使用系统字体，不加载外部字体包减少首屏延迟）。
- 阴影：卡片轻阴影 `0 6px 20px rgba(200, 66, 98, 0.05)` 或细分隔线，避免重阴影与霓虹发光。
- 动效：`150ms–300ms` 的按压缩放/颜色反馈、图表平滑过渡；`prefers-reduced-motion` 或低性能模式下减少动画。

## 4. 设计禁区（总指令红线）

- 禁止大量毛玻璃、霓虹、无意义几何装饰、机械式全卡片化、过密小图标、Emoji 充当功能图标。
- 禁止截屏图片代替真实界面、禁止把参考截图做页面背景。
- 禁止 H5 伪造手机状态栏与微信胶囊；`HbNavBar` 通过平台适配层仅在小程序端计算胶囊避让高度，H5 使用 `--status-bar-height`（H5 为 0）。

## 5. 通用组件清单（`apps/client/src/components/`）

| 组件 | 关键 Props / 作用 |
|---|---|
| `HbPage` | `title, brand, back, tab(TabKey), flush, transparentNav, rightText`；统一承载导航栏、演示提示条插槽、底部安全区与 `HbTabBar` 占位（`hb-tab-spacer`），解决底部遮挡 |
| `HbNavBar` | 自定义导航栏，小程序端自动避让微信胶囊；返回优先 `navigateBack`，无栈时回退首页 |
| `HbTabBar` | 固定五栏「首页、推荐、检测、报告、我的」；中间凸起玫红圆形检测按钮；选中色 `#EF627D`、未选中中性灰；点击用 `uni.reLaunch` |
| `HbButton` | `type(primary/secondary/outline/ghost/danger), size(lg/md/sm), block, loading, disabled`；统一品牌色替代默认蓝色按钮 |
| `HbCard` | `title, subtitle, shadow, padding, clickable`；支持标题栏与默认插槽 |
| `HbTag` | `type(primary/honey/success/warning/danger/neutral), plain`；克制使用胶囊标签 |
| `HbEmpty` | `title, description, image(默认小蜜蜂 IP), actionText`；空状态引导 |
| `HbModeBanner` | 演示模式提示条：演示模式下显著展示「演示数据」标识与模式说明，支持跳转设置页 |
| `HbSectionHead` | `title, subtitle, actionText`；模块标题与右侧「查看全部」操作 |
| `HbBarChart` | 纯 `<view>` 柱条高度实现的柱状趋势组件（无需 DOM canvas），兼容微信小程序与 H5 |

## 6. 图标与安全区适配

- 图标统一使用 `@dcloudio/uni-ui` 的 `uni-icons` 字体图标（已核对字库内有效名称如 `home`、`search`、`camera`、`chatbubble`、`person`、`settings`、`locked`、`info`、`star`、`calendar`、`heart`、`right` 等），不使用 Emoji。
- 顶部：`HbPage` 通过 `var(--status-bar-height)` 预留状态栏高度，小程序端计算 `menuButtonInfo` 胶囊位置。
- 底部：`padding-bottom: calc(24px + env(safe-area-inset-bottom))`，有 tab 时额外预留 `hb-tab-spacer` 高度，兼容全面屏 Home Indicator。
- 已实测 320/360/375/390/414/430/768px 七种宽度下 5 个主 Tab + 登录页共 42 次页面渲染，`scrollWidth` 均未超出 `clientWidth`（0 横向溢出）。
