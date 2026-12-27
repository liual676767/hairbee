## HairBee v0.3.0-rc.2 · 未发布的测试候选

🟡 部分完成。新增账户养护笔记、顾问会话目录及存储、新照片到期清理与失败重试。修复问卷版本关联写入和注销清理。仅使用隔离库和测试素材。真实模型、商品审核、云端部署与正式验收尚未完成。详见 [RC2 验收](docs/phase3/30-rc2.md)。

## HairBee v0.3.0-rc.1 · 第三阶段测试候选

🟡 部分完成。Pages 继续使用原演示版本。独立候选包含账户会话校验、照片与问卷授权、模型预算、任务与计划同步、运营指标和部署保护。没有完成真实模型、商品审核或正式上线。详见 [阶段审计](docs/phase3/00-current-state-audit.md)、[接口矩阵](docs/phase3/01-api-integration-matrix.md)、[部署与恢复](docs/phase3/04-production-deployment.md)。

本地使用隔离 PostgreSQL + pgvector 和 Redis，按 services/api/requirements.txt 安装依赖，配置数据库连接后运行 python scripts/integration_init_db.py。apps/web 运行 npm ci，设置 VITE_API_MODE=remote 并 npm run build。返回 services/api 启动 python -m uvicorn app.main:app --host 127.0.0.1。无图问卷需 MIN_PHOTOS=0 且 REQUIRED_PHOTO_VIEWS 为空。禁止使用测试库运行生产或把密钥写入客户端。

## v0.2.0

- 合并统一动效、照片与问卷、报告可视化、商品对比收藏、顾问与养护历史五个模块。
- 修正跨页状态、重复打卡、历史报告恢复、演示标识与移动导航，增加六尺寸 Edge 回归。
- 生产环境顾问无法调用模型时返回 503。Pages 继续独立使用演示模式。
- 上版发布点为 backup/pages-8014f88。撤销发布使用合并提交的 git revert -m 1 后经 PR 重新部署。
