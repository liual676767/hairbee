# 发小蜜 HairBee Windows 本地一键初始化脚本（首次运行）
# 用法：在项目根目录执行  powershell -ExecutionPolicy Bypass -File scripts\setup-dev.ps1
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Api = Join-Path $Root "services\api"

Write-Host "==> [1/6] 准备后端环境变量" -ForegroundColor Cyan
if (-not (Test-Path (Join-Path $Api ".env"))) {
    Copy-Item (Join-Path $Api ".env.example") (Join-Path $Api ".env")
    Write-Host "已复制 services/api/.env.example -> .env，请按需修改配置" -ForegroundColor Yellow
}

Write-Host "==> [2/6] 安装后端依赖（Python 3.12 虚拟环境）" -ForegroundColor Cyan
Push-Location $Api
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    uv venv --python 3.12 .venv
}
uv pip install --python .venv\Scripts\python.exe -r requirements-dev.txt
Pop-Location

Write-Host "==> [3/6] 启动本地 PostgreSQL(pgvector) 与 Redis" -ForegroundColor Cyan
$ApiPython = Join-Path $Api ".venv\Scripts\python.exe"
& $ApiPython (Join-Path $Root "scripts\local_services.py")
if ($LASTEXITCODE -ne 0) {
    Write-Host "本地服务启动失败，如已安装 Docker 可改用: docker compose up -d postgres redis" -ForegroundColor Yellow
}

Write-Host "==> [4/6] 执行数据库迁移与引导数据" -ForegroundColor Cyan
Push-Location $Api
& .venv\Scripts\python.exe -m alembic upgrade head
& .venv\Scripts\python.exe scripts\seed.py
Pop-Location

Write-Host "==> [5/6] 安装用户端依赖" -ForegroundColor Cyan
Push-Location (Join-Path $Root "apps\client")
npm install
Pop-Location

Write-Host "==> [6/6] 安装管理后台依赖" -ForegroundColor Cyan
Push-Location (Join-Path $Root "apps\admin")
npm install
Pop-Location

Write-Host ""
Write-Host "初始化完成。运行 scripts\start-dev.ps1 启动后端(8010)、用户端H5(5173)、管理后台(5174)。" -ForegroundColor Green
