# 发小蜜 HairBee Windows 本地启动脚本（后端 8010 / 用户端 H5 5173 / 管理后台 5174）
# 用法：powershell -ExecutionPolicy Bypass -File scripts\start-dev.ps1
$Root = Split-Path -Parent $PSScriptRoot
$Api = Join-Path $Root "services\api"
$Client = Join-Path $Root "apps\client"
$Admin = Join-Path $Root "apps\admin"

Write-Host "启动发小蜜开发环境..." -ForegroundColor Cyan
Write-Host "后端 API:   http://127.0.0.1:8010  (Swagger: /docs)" -ForegroundColor Green
Write-Host "用户端 H5:  http://127.0.0.1:5173" -ForegroundColor Green
Write-Host "管理后台:   http://127.0.0.1:5174" -ForegroundColor Green

Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Api'; .venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8010 --reload"
Start-Sleep -Seconds 2
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Client'; npm run dev:h5"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Admin'; npm run dev"
