import { spawn } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const here = path.dirname(fileURLToPath(import.meta.url))
const webDir = path.resolve(here, '../..')
const projectRoot = path.resolve(webDir, '../..')
const apiDir = path.join(projectRoot, 'services', 'api')
const dataDir = path.join(projectRoot, 'data')
const dbPath = path.join(dataDir, 'e2e_user_center.db')
// 第六阶段集成：阶段五原始入口保留为 app.main_user_center（统一入口 app.main 不挂载
// 第五阶段 auth_router，E2E 必须继续验证原入口）；Python 解释器优先取环境变量，
// 其次 services/api/.venv，最后才回落到原来的 <root>/.venv。
const pythonCandidates = [
  process.env.HAIRBEE_PYTHON,
  path.join(apiDir, '.venv', 'Scripts', 'python.exe'),
  path.join(projectRoot, '.venv', 'Scripts', 'python.exe'),
].filter(Boolean)
const python = pythonCandidates.find((candidate) => fs.existsSync(candidate)) || pythonCandidates[0]
const appModule = process.env.HAIRBEE_E2E_APP_MODULE || 'app.main_user_center:create_app'

fs.mkdirSync(dataDir, { recursive: true })
for (const suffix of ['', '-wal', '-shm']) {
  const file = `${dbPath}${suffix}`
  if (fs.existsSync(file)) fs.rmSync(file, { force: true })
}

const url = `sqlite:///${dbPath.replace(/\\/g, '/')}`
const child = spawn(
  python,
  ['-m', 'uvicorn', appModule, '--factory', '--host', '127.0.0.1', '--port', '8137', '--log-level', 'warning'],
  {
    cwd: apiDir,
    env: {
      ...process.env,
      UC_DATABASE_URL: url,
      UC_ENV: 'development',
      UC_SEED_DEMO: '1',
      // 第六阶段集成：第五阶段前端在集成目录中位于 apps/web-user-center（apps/web 归第二阶段）
      UC_WEB_DIST_DIR: path.join(webDir, 'dist'),
      PYTHONUNBUFFERED: '1',
    },
    stdio: 'inherit',
  },
)

let stopping = false
function stop(code = 0) {
  if (stopping) return
  stopping = true
  if (!child.killed) child.kill()
  setTimeout(() => process.exit(code), 500)
}

child.on('exit', (code) => {
  if (!stopping) process.exit(code ?? 0)
})
process.on('SIGTERM', () => stop(0))
process.on('SIGINT', () => stop(0))
process.on('exit', () => {
  if (!child.killed) child.kill()
})
