# 发小蜜 HairBee 数据库迁移与引导数据脚本（可重复执行）
# 用法：powershell -ExecutionPolicy Bypass -File scripts\init-db.ps1
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Api = Join-Path $Root "services\api"

Push-Location $Api
& .venv\Scripts\python.exe -m alembic upgrade head
& .venv\Scripts\python.exe scripts\seed.py
Pop-Location
Write-Host "数据库迁移与引导数据完成。" -ForegroundColor Green
