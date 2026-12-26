# HairBee 2.0 商品模块集成

基于 feature/hairbee-v2-design 的 de899e04152ade3a21bb298dca45c2bd1ed42558。保留 apps/web、Vue 3、Vite、Hash 路由、原服务与 store。通过 /products 和 /product/:id 进入，比较使用页面内原生 dialog。无需配置新路由、依赖或密钥。仅引入本模块样式，平板宽度通过仅匹配 .shelf 的 :has 选择器适配现有外框。公共导航沿用原样。

## 合并时

- 全局负责人可将首页“对比暂未开放”更新为前往洗护精选加入对比。个人中心原有的 /products 入口仍适用。跨页面只在当前运行内保存筛选与对比 ID，刷新清空。收藏仍使用 toggleFavorite。
- ProductsView.vue 负责搜索排序、组合筛选与状态，ProductDetailView.vue 负责详情、使用、评价和替代品。components/product 下 ShelfPhoto.vue、ShelfActions.vue、ShelfCompare.vue、shelf.ts、shelf.css 分别负责图库、操作、对比、计算和样式。assets/shelf 为 6 款演示商品生成的正面和俯拍概念图，共 12 张 WebP。
- 查询和排序通过 listProducts，其他条件对本次返回集合取交集。远端原适配层单次请求 50 条，扩大商品库需接入分页。预算区间含两端，比较按未舍入成本计算，并列均显示。缺少有效价格或毫升规格不计算成本。远端适配层以 0 作为缺失分数和价格的占位，界面保守显示待确认。页面不使用佣金字段，服务端算法未审计。
- 香味、柔顺和染烫依据已提供的文字，染烫仅见于评价人设，当前可能无结果。偏好匹配名称和 INCI，避用另查注意事项，无法保证无过敏原。未接入完整配方、价格时间戳、实拍、三维模型。远端不复用概念图。后续需由数据负责人补齐授权图库及结构化字段。
- 原先依赖旧 DOM 选择器的截图或测试脚本需同步更新。公共文件未改。

## 验收

在 apps/web 使用 npm ci、npm run typecheck 和 VITE_API_MODE=mock 的 npm run build。以 node node_modules/vite/bin/vite.js preview --host 127.0.0.1 --port 5293 --strictPort 启动，再执行 node product-qa/check.cjs。Windows 本地 Node 20.18.1，工作流指定 Node 22。

类型检查、构建、Edge 1440 / 768 / 390 × 960 均通过。平板模拟减少动态效果，手机和平板启用触摸能力。覆盖空结果、重置、自定义预算与控油及成分组合、收藏切换、三款上限、移除到两款、窄屏滑动、详情切换视角和放大、跨页对比、无效 ID 重试、拦截图片降级及页面溢出检查。截图按 list、filter、detail、zoom、compare 与宽度命名。未验证实体设备、真实 API、真实交易、全站旧套件及线上发布。
