# HairBee 2.0 第二阶段集成清单

公共分支 `feature/v2-motion-system`。以下四个任务的提交均核实为直接基于 `de899e04152ade3a21bb298dca45c2bd1ed42558`。只读审查了各分支源文件和交接材料，尚未合并。最终集成前更新下表并重跑全流程。

| 任务与审查版本 | 路由与依赖申请 | 集成验收 |
|---|---|---|
| 检测 d8d8d29 · detection-qa/README.md | 沿用 /detect/photo、quiz、analyzing，复用 GSAP、SVG 和 Vue，无新增 | 替换旧照片示例及自动提交断言，检查新版流程底部操作和当前步骤 |
| 商品 7525a7e · product-qa/README.md | /products 和 /product/:id，页内原生对比框，无新增 | 用新版 shelf 取代旧 products-rows 定位，复核平板外框与详情粘性栏偏移 |
| 报告 6d2b39b · report-v2/README.md | /report、/history，可选查询参数 id，无新增 | 检查 journal 和 archive 宽度、导出及弹层焦点，报告页从桌面导航或手机个人中心进入 |
| 个人养护 6e5ca61 · personal-care-qa/INTEGRATION.md | 当前面板内嵌，无新增包。若独立档案需独立 URL，最终集成时决定路径并接入鉴权 | 原型标注未完成，先统一新旧打卡口径、同意和清除范围，远端顾问取消需服务端支持 |

## 接入要求

- 此分支不增加路由记录。router.ts 仅协调 out-in 过渡与浏览器滚动恢复。首页专用根类 bee-home 区分其他任务复用的 atelier，避免误隐藏桌面导航。全局栏高使用 --bee-header、--bee-dock，内页吸顶元素需要给桌面栏留位。删除旧侧栏补偿之前先在集成副本复测。
- 路由级动态 import、WebP 与 Three.js 异步分块沿用一期。无新增运行依赖、无锁文件变更。动画使用现有 CSS、Vue Transition、GSAP 3.13 和 Three 0.180，无需增加其他动画库。若有新请求，登记用途、现有方案差异、分包大小、降级和卸载方式后再决定。
- 首页仅调整公共导航与动效、横屏适配。未改其他业务视图、鉴权、适配层、数据或演示记录。公共控件可分批接入。验收数据针对本分支加一期业务，不能替代四个模块合并后验收。
- .github/workflows/deploy-pages.yml 在 main 的 apps/web 或工作流变更时触发，亦支持手动触发。工作目录 apps/web，上传 dist，使用 mock。此交付不触发部署。
