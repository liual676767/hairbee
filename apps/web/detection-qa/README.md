# HairBee 2.0 · 检测模块交接

基线为 feature/hairbee-v2-design 的 de899e04152ade3a21bb298dca45c2bd1ed42558。独立分支 feature/v2-ai-detection。工作流 .github/workflows/deploy-pages.yml 在 apps/web 使用 Node 22、npm ci 与 VITE_API_MODE=mock 构建 dist。推送本功能分支不会触发 main 的 Pages 部署。

## 集成

- 原入口 #/detect/photo 同页切换准备、相机、预览。#/detect/quiz 从既有 API 取题，按原选项值调用 saveQuizAnswer，续答定位首个未答题，完成后可逐题改答。#/detect/analyzing 仅接受核对页的内存确认，刷新或直达返回问卷，避免自动重发。完成后沿用 /report?fresh=1。
- 仅修改三个视图并新增同级 detection 目录。复用 BeeAction、BeeMark、atelier 令牌和 silk、micro 图。guide.webp 为本次 AI 生成示意。GSAP、SVG 和 Vue Transition 使用既有依赖。无需新增路由、依赖或问卷字段。未修改公共系统、服务、数据、报告页。旧版依赖示例照片、旧按钮或自动提交的端到端脚本需由集成方按新交互更新。
- 照片限 JPEG、PNG、WebP，最大 12 MiB。短边低于 480、缩小采样亮度均值低于 40 或高于 218、拉普拉斯响应均方低于 80 均会提示重拍。阈值是启发式估算，暗色发丝也可能被判偏暗。没有检测图中主体、疾病或健康状态。原图仅放内存，刷新后需重新选择，答题草稿沿用 store 的本机存储。远端确认后会上传原文件，发布前需核实元数据及服务端保留政策。
- mock 六步为模拟，实际报告仍由 mockAdapter 生成。remote 只显示请求等待和报告返回。现有 httpAdapter 只发 top，后端若强制 top 与 hairline 会拒绝单图或纯问卷。需服务负责人提供双图契约、阶段事件、可恢复任务 ID、取消接口与 AbortSignal 支持。当前停止等待只退出界面，无法终止服务任务或适配器内部副作用。等待 110 秒后允许重试，未结束的请求共享同一 Promise。请求失败后重新提交可能新建服务任务。后台恢复限页面仍在内存，页面被系统销毁后只恢复答案。
- 相机需 HTTPS 或 localhost，拒绝后可上传或跳过。减少动态效果或低配设备停止连续场景动画。低配判断为逻辑核数或可用设备内存提示值不超过 4。

## 验收记录

在 apps/web 下使用 Node 20.18.1、Edge 无头浏览器。npm ci、npm run typecheck、npm run build 均通过。未执行线上发布、真实模型联调、实体手机摄像头切换或 iOS Safari 测试。测试使用本地浏览器和独立临时配置。

1. 用 npx vite preview --host 127.0.0.1 --port 48376 --strictPort 启动默认 mock 构建。node detection-qa/check.mjs 通过。覆盖拒权、模拟拍照重拍、单镜头切换失败反馈、伪格式、超限、低分辨率过亮低细节、WebP、同意门槛、上一题、刷新恢复、核对改答、取消、跳过、减少动态效果和防重发。采样 238 个 requestAnimationFrame 间隔，中位 7.0 ms，P95 8.2 ms，超过 50 ms 为 0。仅代表此环境短样本。
2. node detection-qa/resume.mjs 通过。带图完成八题，模拟四核和页面可见性变化，观察暂停和继续、进入报告和 localStorage 无 WebP 数据 URL。
3. 另一个 PowerShell 窗口运行 $env:VITE_API_MODE='remote' 后用 npx vite --host 127.0.0.1 --port 48377 --strictPort 启动。node detection-qa/remote.mjs 通过。浏览器拦截 API，使用仓库原题，验证断网错误、加速单请求超时、503、重试和返回核对。没有提交真实数据。

## 截图

[桌面分析](analysis.jpg) · [平板分析](analysis-tablet.jpg) · [手机分析](analysis-phone.jpg) · [桌面准备](prepare.jpg) · [平板准备](tablet.jpg) · [手机准备](phone.jpg) · [权限拒绝](denied.jpg) · [照片预览](preview.jpg) · [图片题](quiz.jpg) · [核对](review.jpg) · [模拟服务异常](error.jpg)

截图覆盖 1440×900、768×1024、390×844 及拒权 375×812，无横向溢出。拒权提示在 375×812 下允许纵向滚动。
