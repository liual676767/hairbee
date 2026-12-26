# HairBee 2.0 发质报告与洗护手记

基线 feature/hairbee-v2-design，de899e04152ade3a21bb298dca45c2bd1ed42558。功能分支 feature/v2-hair-report。工作流 deploy-pages.yml 从 main 构建 apps/web 并上传 dist。本次不部署。

## 集成

- 仅变更 ReportView、HistoryView、components/report 与本验收目录。保留 Vue 3、Vite、API、store、公共导航、全局样式与依赖。复用 BeeAction、BeeMark、SectionTitle、SheetModal、ProductVisual 和第一期 silk.webp 概念图。
- 复用 /report 与 /history。可选 /report?id=... 指定历史报告，按 ID 校验，remote 对比后恢复最近查看位置。无需新增路由或依赖。报告页按商品 tags 筛选当前推荐。主导航仍使用公共样式。
- 问卷规则分级仅为护理参考。mock 延用首页三位流水号约定，排除预置历史。若更改 ID 规则需同步更新 fixture。云端历史不套用本地 ID 筛选。云端适配器不返回问卷原答、独立照片观察或历史图片，可能为缺失的原始指标及时间设置默认值。无个性档案时不显示分级，部分缺失仍无法逐项识别。后续应由适配层提供字段可用性和来源。AI 标识取自现有元数据，未调用新模型。
- 手动选择的双图仅驻留页面，移除或卸载即释放，换报告可能释放原图。手记按账户和报告存 sessionStorage，仅限当前标签页会话。报告收藏沿用原本地键。长图默认隐藏时间及状态，保留护理方向。不含原图、原答、身份、手记、云端自由文本。PDF 为 A4 单页图片摘要，不含可搜索文本。打印使用隔离 iframe。原生分享不支持文件时改为文字。
- 验收截图来自隔离浏览器的演示环境。对比数据通过两次完整问卷产生，照片槽使用项目概念图测试。无真实用户数据写入项目。

## 测试记录

- PASS npm run typecheck、mock 生产构建、remote 构建产物运行。Edge 无头浏览器 1440、768、390、320 像素，检查页面和关键区域宽度。见 report-1440.png、report-768.png、report-390.png。
- PASS 五维渲染、首项展开与商品筛选、收藏刷新、隐私 PNG 和取消隐藏后的 PDF 下载。Poppler 实际渲染单页 A4。打印调用用测试替身确认图像宽度。见 details.png、private.png、sample.pdf。
- PASS 零份、单份、两份历史，互换、条形图切换、体验记录刷新、双图选择、打开历史详情。见 empty.png、comparison.png、history.png。
- PASS remote 模式拦截接口返回最小合同样本，验证无档案、无商品、错误 ID、减少动态效果。未进行真实后端联调、原生分享面板、实体打印或实体移动设备测试。
- 复跑时在 apps/web 下以 VITE_API_MODE=mock 构建并在 5286 预览，执行 node report-v2/check.cjs（会更新样本）。以 VITE_API_MODE=remote 使用 vite build --outDir dist-remote 和 vite preview --outDir dist-remote --port 5287，执行 node report-v2/remote.cjs。浏览器路径可通过 EDGE 覆盖。
