# 部署手册（DEPLOYMENT）

> 安全前提：总指令与并行协调指令均要求「不得擅自部署生产环境」。本手册为交付部署配置与操作指引，第一阶段未向任何生产服务器发布代码。

## 1. Docker Compose 部署（Linux 服务器 / 支持 Docker 的 Windows 机器）

### 1.1 准备环境变量

```bash
cp .env.example .env
```

编辑 `.env`（生产环境务必修改）：

```dotenv
POSTGRES_DB=hairbee
POSTGRES_USER=hairbee
POSTGRES_PASSWORD=<强随机数据库密码>
POSTGRES_PORT=55432
REDIS_PORT=56379
API_PORT=8010
CLIENT_PORT=5173
ADMIN_PORT=5174
DEMO_MODE=false                 # 正式生产环境关闭演示入口；比赛演示场景可设 true
APP_ENV=production
SECRET_KEY=<至少32位随机字符串>
AUTO_BOOTSTRAP_ADMIN=false      # 首次初始化完成后建议关闭自动引导
ADMIN_BOOTSTRAP_USERNAME=admin
ADMIN_BOOTSTRAP_PASSWORD=<强密码>
DEEPSEEK_TEXT_MODEL=deepseek-v4-flash
DEEPSEEK_API_KEY=
```

`docker-compose.yml` 特点：

- 包含 `postgres`（`pgvector/pgvector:pg16`）、`redis`（`redis:7-alpine`，开启 AOF）、`api`、`client`、`admin` 五个服务。
- 健康检查：`postgres` 使用 `pg_isready`、`redis` 使用 `redis-cli ping`、`api` 请求 `/health/live`；`api` 仅在数据库与 Redis 健康后启动，`client` 与 `admin` 在 `api` 健康后启动。
- `api` 启动命令自动执行 `alembic upgrade head` 和 `python scripts/seed.py`（幂等），再运行 `uvicorn`。
- 不依赖未提交到 Git 的 `services/api/.env`（通过 Compose `environment` 注入，未设置时使用 `.env` 或默认值），干净克隆可直接 `docker compose up -d --build`。

```bash
docker compose build
docker compose up -d
docker compose ps
curl http://127.0.0.1:8010/health/ready
```

> 验证状态说明：本开发机未安装 Docker CLI / Docker Desktop，Compose YAML 已用 PyYAML 解析校验（5 个服务、2 个卷结构合法），但容器镜像实际构建和容器间网络通信未在本机实测，标记为「未验证」。

## 2. Nginx 反向代理（`deploy/nginx/hairbee.conf`）

Compose 内部已为用户端 H5 和管理后台分别配置 Nginx（`apps/client/nginx.conf`、`apps/admin/nginx.conf`，将 `/api/` 代理到 `http://api:8000`）。

若使用单域名对外（推荐生产方案）：

1. 安装 Nginx，将 `deploy/nginx/hairbee.conf` 放入 `/etc/nginx/conf.d/` 并按证书路径修改 `ssl_certificate` / `ssl_certificate_key`。
2. 该配置包含：HTTPS 跳转、HSTS / X-Content-Type-Options / X-Frame-Options 等安全头、静态资源缓存、`/api/` 反代到 `127.0.0.1:8010`、限制客户端上传体积（如 20m）。
3. `services/api/.env` 中 `CORS_ORIGINS` 必须设置为明确的正式域名（如 `https://api.yourdomain.com`），生产环境严禁 `*`。

## 3. 非 Docker 的 Linux systemd 部署步骤

```bash
# 1) 系统依赖：PostgreSQL 16 + pgvector 扩展包 + Redis 7 + Python 3.12 + Node.js 22
sudo apt-get update
sudo apt-get install -y postgresql-16 postgresql-16-pgvector redis-server python3.12-venv nginx

# 2) 建库（使用 postgres 超级用户执行一次，不在应用启动时自动重置数据库）
sudo -u postgres psql -c "CREATE USER hairbee WITH PASSWORD '强密码';"
sudo -u postgres createdb -O hairbee hairbee
sudo -u postgres psql -d hairbee -c "CREATE EXTENSION IF NOT EXISTS vector;"

# 3) 后端
cd /opt/hairbee/services/api
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env   # 编辑 DATABASE_URL 指向 postgresql+asyncpg://hairbee:***@127.0.0.1:5432/hairbee
.venv/bin/alembic upgrade head
.venv/bin/python scripts/seed.py

# 4) 前端产物构建（也可在本地构建后上传 dist）
cd /opt/hairbee/apps/client && npm ci && npm run build:h5
cd /opt/hairbee/apps/admin  && npm ci && npm run build
```

systemd 服务示例（`/etc/systemd/system/hairbee-api.service`）：

```ini
[Unit]
Description=HairBee FastAPI
After=network.target postgresql.service redis.service

[Service]
Type=simple
User=www-data
WorkingDirectory=/opt/hairbee/services/api
EnvironmentFile=/opt/hairbee/services/api/.env
ExecStart=/opt/hairbee/services/api/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8010 --workers 2
Restart=on-failure
RestartSec=3

[Install]
WantedBy=multi-user.target
```

启用：`sudo systemctl daemon-reload && sudo systemctl enable --now hairbee-api`，再配置 Nginx 将静态目录指向 `apps/client/dist/build/h5` 和 `apps/admin/dist`（或 `apps/admin/dist` 实际产物目录，以 `vite.config.ts` 输出为准）并反代 `/api/`。

## 4. Windows 开发机启动（无 Docker，本次已实测）

1. 基础服务：下载便携版 Redis 解压到 `tools/redis/`（需含 `redis-server.exe`）；`services/api` 虚拟环境安装 `requirements-dev.txt`（含 `pgserver`）。运行：

   ```powershell
   services\api\.venv\Scripts\python.exe scripts\local_services.py
   ```

   脚本会将 PostgreSQL 二进制复制到纯 ASCII 路径 `%LOCALAPPDATA%\HairBee\pg`（规避中文路径下 `initdb` 编码失败），在 `127.0.0.1:55432` 启动，创建 `hairbee` 角色（密码 `hairbee_dev`）、开发库 `hairbee`，并启用 `vector` 扩展；同时启动 `tools/redis` 监听 `127.0.0.1:56379`。**脚本不会重置已有数据库目录**。

2. 迁移与种子：`powershell -ExecutionPolicy Bypass -File scripts\init-db.ps1`
3. 启动前后端：`powershell -ExecutionPolicy Bypass -File scripts\start-dev.ps1`
4. 停止：关闭脚本弹出的 PowerShell 窗口；停止本地 PostgreSQL 可运行：
   `& "$env:LOCALAPPDATA\HairBee\pg\bin\pg_ctl.exe" -D "$env:LOCALAPPDATA\HairBee\pgdata" stop -m fast`

## 5. 微信开发者工具导入与上线注意

1. 构建：`cd apps/client && npm run build:mp-weixin`。
2. 微信开发者工具 → 导入项目 → 目录选择 `apps/client/dist/build/mp-weixin`。
3. `src/manifest.json` 中 `mp-weixin.appid` 当前为空字符串，正式联调请填写真实小程序 AppID（本地测试可选「测试号」）。
4. 本地调试接口：微信开发者工具 → 详情 → 本地设置 → 勾选「不校验合法域名…」，并确保 `services/api/.env` 的 `CORS_ORIGINS` / 小程序后台 request 域名与部署域名一致；真机预览必须将 `VITE_API_BASE_URL` 改为可公网访问的 HTTPS 域名。
5. 后台域名配置：微信公众平台 → 开发管理 → 开发设置 → 服务器域名，添加 `https://你的API域名`（request 合法域名）。上传图片后续开放时需同步配置 uploadFile 合法域名。

## 6. 上线前安全清单

- [ ] `DEMO_MODE=false`、`APP_ENV=production`、`AUTO_BOOTSTRAP_ADMIN=false`
- [ ] `SECRET_KEY` 为 >= 32 位强随机值；数据库、管理员、演示账号密码全部非默认
- [ ] HTTPS 全站开启，`CORS_ORIGINS` 显式指定；微信小程序 AppID/Secret 已配置并仅保存在服务端
- [ ] 数据库端口 `5432` 与 Redis `6379` 不对公网开放；Redis 配置密码（若跨机访问）
- [ ] 用户照片存储使用私有桶 / 带过期时间的签名 URL，不使用公开永久链接
- [ ] 已执行 `alembic upgrade head` 并确认无其他分支误生成的 `drop_table` 语句
