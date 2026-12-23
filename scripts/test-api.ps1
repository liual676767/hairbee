# 发小蜜 HairBee Windows 本地运行后端测试
# 用法：powershell -ExecutionPolicy Bypass -File scripts\test-api.ps1
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Push-Location (Join-Path $Root "services\api")
& .venv\Scripts\python.exe -m pytest -q
Pop-Location
