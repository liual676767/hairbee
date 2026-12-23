# 发小蜜 HairBee 统一启动脚本（第六阶段集成）
#
# 默认只起一个进程：统一 FastAPI 入口同时托管两套前端静态资源
#   - http://127.0.0.1:8020/             第二阶段前端（视觉权威，apps/web/dist）
#   - http://127.0.0.1:8020/user-center/ 第五阶段前端统一模式（apps/web-user-center/dist-unified）
#   - http://127.0.0.1:8020/docs         OpenAPI 文档
#
# 前置条件：
#   1. PostgreSQL(pgvector) 与 Redis 已启动（阶段一脚本：python scripts\local_services.py）
#   2. 根目录 .env 已配置 HAIRBEE_DATABASE_URL 等变量（模板见 .env.example）
#   3. 后端依赖已安装（services\api\.venv）
#
# 用法：
#   powershell -ExecutionPolicy Bypass -File scripts\start-unified.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\start-unified.ps1 -InitDb -Build
#   powershell -ExecutionPolicy Bypass -File scripts\start-unified.ps1 -Modules foundation,user_center -ApiPort 8021

param(
    # API 端口
    [int]$ApiPort = 8020,
    # 挂载模块：all / foundation / ai / recommendation / user_center / 逗号组合
    [string]$Modules = 'all',
    # 先执行 scripts/integration_init_db.py --create-db（只增不删）
    [switch]$InitDb,
    # 先构建两套前端产物（apps/web/dist 与 apps/web-user-center/dist-unified）
    [switch]$Build,
    # 额外启动前端 dev server（第二阶段 5188 / 管理后台 5174）
    [switch]$DevFrontends,
    # 只做初始化/构建，不启动 API
    [switch]$NoApi
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Api = Join-Path $Root 'services\api'
$Py = Join-Path $Api '.venv\Scripts\python.exe'
$WebStage2 = Join-Path $Root 'apps\web'
$WebStage5 = Join-Path $Root 'apps\web-user-center'
$Admin = Join-Path $Root 'apps\admin'

if (-not (Test-Path $Py)) {
    Write-Error ('未找到后端解释器：' + $Py + '（请先在 services\api 下创建 .venv 并安装 requirements.txt）')
}

Write-Host '=== 发小蜜 HairBee 统一环境 ===' -ForegroundColor Cyan
Write-Host ('模块：' + $Modules + '    API 端口：' + $ApiPort)

if ($InitDb) {
    Write-Host '[1/3] 数据库初始化 / 升级（幂等，只增不删）' -ForegroundColor Yellow
    Push-Location $Api
    & $Py scripts\integration_init_db.py --create-db
    if ($LASTEXITCODE -ne 0) {
        Pop-Location
        Write-Error '数据库初始化失败'
    }
    Pop-Location
}

if ($Build) {
    Write-Host '[2/3] 构建前端产物' -ForegroundColor Yellow
    Push-Location $WebStage2
    npm run build
    if ($LASTEXITCODE -ne 0) {
        Pop-Location
        Write-Error '第二阶段前端构建失败'
    }
    Pop-Location

    Push-Location $WebStage5
    npm run build:unified
    if ($LASTEXITCODE -ne 0) {
        Pop-Location
        Write-Error '第五阶段前端统一模式构建失败'
    }
    Pop-Location
}

if (-not $NoApi) {
    Write-Host '[3/3] 启动统一 API + 前端静态托管' -ForegroundColor Yellow
    Write-Host ('  第二阶段前端： http://127.0.0.1:' + $ApiPort + '/') -ForegroundColor Green
    Write-Host ('  第五阶段前端： http://127.0.0.1:' + $ApiPort + '/user-center/') -ForegroundColor Green
    Write-Host ('  OpenAPI 文档： http://127.0.0.1:' + $ApiPort + '/docs') -ForegroundColor Green
    Write-Host ('  就绪检查：     http://127.0.0.1:' + $ApiPort + '/health/ready') -ForegroundColor Green

    $apiCmd = "Set-Location '$Api'; `$env:HAIRBEE_MODULES='$Modules'; .venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port $ApiPort"
    Start-Process powershell -ArgumentList '-NoExit', '-Command', $apiCmd
    Start-Sleep -Seconds 2
}

if ($DevFrontends) {
    Write-Host '[dev] 启动前端开发服务器' -ForegroundColor Yellow
    # 第二阶段：remote 模式直连统一 API（默认 mock 模式不依赖后端）
    $webCmd = "Set-Location '$WebStage2'; `$env:VITE_API_MODE='remote'; `$env:VITE_API_BASE_URL='http://127.0.0.1:$ApiPort'; npm run dev"
    Start-Process powershell -ArgumentList '-NoExit', '-Command', $webCmd
    Start-Sleep -Seconds 1
    if (Test-Path (Join-Path $Admin 'package.json')) {
        $adminCmd = "Set-Location '$Admin'; npm run dev"
        Start-Process powershell -ArgumentList '-NoExit', '-Command', $adminCmd
    }
    Write-Host '  第二阶段 dev： http://127.0.0.1:5188' -ForegroundColor Green
    Write-Host '  管理后台 dev： http://127.0.0.1:5174' -ForegroundColor Green
}

Write-Host '完成。' -ForegroundColor Cyan
