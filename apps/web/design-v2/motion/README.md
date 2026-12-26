# HairBee 2.0 全局设计系统和动效

[第一阶段视觉基线](../README.md) · [集成清单](INTEGRATION.md) · [首页测量](metrics.json) · [导航矩阵](navigation.json) · [往返采样](cycles.json) · [业务回归](e2e-report.json)

## 接入

在 apps/web 下开发。main.ts 在一期 atelier.css 后载入 system.css。使用纸白 #faf9f6、奶油杏 #f5ede1、金 #c99443、墨棕 #352a24，正文和交互优先墨棕与深铜。旧 --hb-* 在网页层映射，保留原包。标题沿用 --bee-display 和正文系统字体。蜂形标志沿用 BeeMark，摄影内容保持比例。bee-columns 在桌面为 1.12 比 1，在 960px 及以下单列。以页面命名空间限定模块样式。

| 公共接口 | 约定 |
|---|---|
| BeeAction | to 可选，secondary 次按钮，busy 禁止重复操作，disabled 禁用。表单内显式指定 type。 |
| BeeField | 在 form.bee-form 内用 v-model、label、error。text、email、tel、password、date、select 和 radio 使用字符串，checkbox 组初始值传空数组。选项为 value、label、disabled。沿用原生日期及下拉弹出控件。 |
| SheetModal、BeeConfirm | 前者保留 v-model、title、sub、tall、header 和 footer，741px 起居中。后者接收 v-model、title、message，发出 confirm 或 cancel。Esc 取消，关闭恢复焦点。 |
| BeeState、ToastHost | kind 取 loading、skeleton、empty、success 或 error，传 text 和可选 action，通过 @action 绑定重试。沿用 toast(text, tone, duration)，tone 支持 default、success、warn。 |
| PageHeader、ScoreRing | 顶栏沿用 title、eyebrow、fallback 和 right 插槽，历史为空时 replace 到 fallback。环形数字使用 useCount，传入真实的目标值函数，切换时从当前值继续。 |
| BeeImage | 传 src、alt、width、height 预留空间。默认懒加载，首屏关键图才传 priority。失败后由用户重试。 |
| 动效 | 从 composables/motion 导入 vReveal 使用 v-reveal 做一次性显示。局部切换使用 Transition name="bee-fade"。不要在已有 GSAP reveal 上叠加。 |

组件位置为 src/components 及其 atelier 子目录。动效时长由 --bee-fast 180ms、--bee-normal 280ms、--bee-page 420ms（退出 180 + 进入 240）、--bee-slow 700ms 控制。主曲线为 cubic-bezier(.22,1,.36,1)。隐藏标签页暂停 CSS 动画、计数与发丝渲染，首页清理 GSAP context。内存不超过 4 GB、逻辑核不超过 4、节流或减少动态时关闭装饰动效。三维发丝仍等主图加载后再按需请求。

## 浏览器复现

在 apps/web 执行 npm ci、npm run typecheck、npm run build 和 npm run preview -- --port 5257 --strictPort。第二个 PowerShell 窗口设置 $env:QA_BASE='http://127.0.0.1:5257'，依次执行下列命令。首页性能脚本若需 Web Vitals，将 VITALS 环境变量设为测试机 web-vitals 4.2.4 的 web-vitals.iife.js 文件路径，不引入前端包。

~~~powershell
node scripts/motion.mjs
node scripts/motion-cycle.mjs
node scripts/motion-controls.mjs
npm.cmd run qa:e2e
node scripts/home-v2.mjs
~~~

motion-controls 经独立 Vite 测试页验证输入、日期、单选、多选、下拉、Esc、焦点恢复、取消、确认、重试、计数和图片失败恢复。测试页不进入 dist。导航脚本在 Edge 无头模式下模拟触控和桌面输入，覆盖七档与 844×390 横屏，逐页检查推荐、养护、我的和检测导航可点击、固定位置、活动状态、溢出及已完成加载的图片。375 模拟双核，430 模拟减少动效，两者均不请求 fibres。首页指标脚本另以常规动效运行。

## 边界

全部使用本地 mock 与一期已有预置数据。未调用真实分析、交易、远端账号或生产服务。未测实体手机、刘海屏、真实软键盘、Safari、弱网、长期显存及线上流量。visualViewport 和安全区样式仍需真机验收。旧业务模块的局部颜色及自定义控件保留，未批量改写。

## 最终构建实测

Windows Edge 159.0.4402.78 无头，DPR 1，本地回环，无网络或 CPU 节流。类型检查和 Vite 生产构建通过。入口 gzip 71.51 kB，首页 JS 52.32 kB，异步 fibres 118.23 kB。业务回归 31/31，无控制台错误。导航 8 个视口共 32 组断言通过。首页每档一次，部分脚本并行，数据受本机负载影响。

| 宽度 px | LCP ms | CLS | INP ms |
|---|---:|---:|---:|
|375|1276|0|48|
|390|336|0|32|
|430|252|0|48|
|768|208|0|48|
|1024|236|0|48|
|1440|224|0|32|
|1920|204|0|32|

首页与推荐往返五次，使用 locator 避免测试句柄保留旧 DOM，使用可注销的媒体查询监听和 GSAP context。每轮离开首页后无残留 canvas。CDP 强制回收后 746 个节点、92 个 JS 监听器，window 7 个、document 14 个，返回均恢复至 620px。有限重复不能排除长期泄漏。

运行 node scripts/motion-scroll.mjs 获取 [滚动数据](scroll.json)。每档 240 次 requestAnimationFrame 采样，390px 回调间隔 P95 为 7.4ms，最大 88.8ms，超过 50ms 一次。1440px P95 为 7.1ms，最大 8ms。模拟 visibilitychange 后 CSS 暂停与恢复标识通过。回调间隔不能等同于设备实际渲染帧率或真实用户指标。
