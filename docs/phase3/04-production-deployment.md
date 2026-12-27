# 04 生产部署与恢复
🟡 部分完成

已在 Windows 使用 Docker Compose v5.8.1 的 config -q 校验独立生产配置和叠加 smoke.yml 的 CI 配置。使用 Git Bash -n 检查脚本和工作流多行命令，以临时生成的口令做配置校验。没有可用 Docker Engine，未执行镜像构建、TLS、迁移容器、恢复或线上回滚。

1. 先在 GitHub production 设置审核人、限制 main 和五项 SSH Secrets，见 deploy/production/README.md。审核人与策略需要在 GitHub 设置中单独验证。保护 main 及工作流文件，审批正式公开流量后才触发。Pages 工作流独立。
2. 手工指定 main 的完整 SHA 和 DEPLOY-COMPATIBLE。工作流在 GitHub 运行器构建两个 SHA 镜像，临时 CI 项目在回环端口 18443 使用自签证书验证 TLS、两次运行迁移、检查空商品库、封锁后台路径并恢复到隔离测试库。此测试不使用真实用户、生产凭据或付费模型。
3. 再查 main 头和 SSH 主机身份、检查磁盘、传输压缩包并验证 SHA256。生产脚本加锁、核验资源与密钥、检查非超级用户和上传卷。老库缺 hairbee_app 或未完成对象归属转移时须先备份演练，人工评审迁移。初始化 SQL 仅作用于全新卷。
4. 停止本站写入，保留前版 SHA、数据库及上传卷，记录校验和。先运行 Alembic 和推荐迁移，再启动 API 与 Web。容器探针要求 PostgreSQL、vector、Redis 均正常，配置为生产且版本正确。HTTPS 再核对商品列表、版本、就绪和首页。记录部署时间与容器清单。
5. 失败时停止失败版本并尝试重启已保留的兼容前版，首次失败保持入口关闭。禁止自动回退不可逆数据库变更。独立恢复主机用 HAIRBEE_ISOLATED_RESTORE=yes 和明确 PGHOST、PGUSER 调用 restore-test.sh，恢复到新库和新目录。核对角色归属、库版本、行数、照片抽样、数据删除申请与权限后另行审批切换。
