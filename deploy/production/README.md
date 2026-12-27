# 生产部署前置条件

本方案只部署用户 H5 和统一 API。后台维持独立内网部署。只允许经过评审且向后兼容的数据库增量迁移。先用隔离环境完整演练，禁止直接在生产试跑。

- Linux amd64，Docker Engine 和 Compose v2.24.4+，bash、flock、curl、openssl、sha256sum。2 vCPU / 1 GiB / 30 GB 仅作小流量验证预算。单 worker，数据库共享缓冲 48 MiB，Redis 数据上限 48 MiB，尚需测量峰值、备份空间与 OOM，建议扩容后再开放流量。
- 预建部署账号可写的 /opt/hairbee/releases 和 /opt/hairbee/tls。部署账号须能操作 Docker，严格限制 SSH 来源。只公开 80 和 443，域名解析到服务器，证书链及私钥为 tls/fullchain.pem 和 tls/privkey.pem，续期后 reload nginx。
- 在服务器单独创建 /opt/hairbee/.env.production，权限 0600。按根目录模板填写，六项口令（包含独立的 HAIRBEE_APP_PASSWORD，应用角色只在空库初始化）分别独立生成 64 位随机十六进制串。DOMAIN 不含协议。配置真实模型与已审核的商品数据，禁用演示种子和本地验证码。模型缺失时不能验收真实分析。
- GitHub production 环境限制 main 并启用必需审核人，Secrets 为 SSH_HOST、SSH_USER、SSH_PORT、SSH_KEY、SSH_KNOWN_HOSTS，主机指纹须从控制台独立核实。确认备份空间、迁移兼容、健康检查和恢复演练后填入审核通过的完整 main SHA 和 DEPLOY-COMPATIBLE 手动触发。每次使用新提交。数据库及 Redis 镜像升级单独维护。
- 发布有短暂停写。backups 下保存前版 SHA、数据库与上传文件，另做加密异地备份并设置保留期。Redis 为可丢弃缓存和会话，AOF 持久化，灾后重新登录。保留前版 releases 目录、镜像和匹配配置。失败自动恢复旧应用，首次失败停止入口。不可逆迁移禁止通过此流程。
- 在独立 PostgreSQL 16 + vector 恢复主机设置 HAIRBEE_ISOLATED_RESTORE=yes、PGHOST、PGUSER，以 bash deploy/production/restore-test.sh 备份目录 hairbee_restore_001 恢复到新库和新目录。检查数据库版本、用户数量、照片引用及权限后再计划停机切换，禁止覆盖活动库。
