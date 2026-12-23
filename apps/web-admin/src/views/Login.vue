<template>
  <div class="login-page">
    <section class="brand-pane">
      <div class="bee-grid" aria-hidden="true"></div>
      <div class="orb orb-a"></div>
      <div class="orb orb-b"></div>

      <div class="brand-top">
        <div class="logo-lock">
          <svg viewBox="0 0 40 40" width="38" height="38" aria-hidden="true">
            <path d="M20 2.5 35.2 11.3v17.4L20 37.5 4.8 28.7V11.3Z" fill="none" stroke="#e7aa45" stroke-width="2.2" />
            <path d="M14 13v14M26 13v14M14 20h12" stroke="#f8f3e5" stroke-width="2.6" stroke-linecap="round" />
          </svg>
          <div>
            <div class="logo-name">发小蜜 <span>OPC</span></div>
            <div class="logo-sub">HAIRBEE · OPERATIONS CENTER</div>
          </div>
        </div>
        <div class="version-chip">PHASE 07</div>
      </div>

      <div class="brand-copy">
        <div class="kicker"><span></span> 一人公司 · 智能辅助经营</div>
        <h1>一个人的公司，<br />有一支 AI 团队在背后。</h1>
        <p>
          把发质检测、专业知识、商品推荐、内容与用户反馈收进同一间运营中枢。
          小蜜运营助手以真实业务数据为底座，让每一次决策都有迹可循。
        </p>
        <div class="feature-row">
          <div v-for="f in features" :key="f.title" class="feature">
            <div class="f-ico"><el-icon><component :is="f.icon" /></el-icon></div>
            <div><b>{{ f.title }}</b><span>{{ f.desc }}</span></div>
          </div>
        </div>
      </div>

      <div class="brand-foot">
        <div class="agent-stack">
          <span v-for="a in ['总控','视觉','画像','推荐','内容']" :key="a">{{ a }}</span>
        </div>
        <div class="foot-note">五个专业智能体 · 全链路可观测 · 费用可估算</div>
      </div>
    </section>

    <section class="form-pane">
      <div class="form-wrap">
        <div class="form-kicker">ADMIN PORTAL</div>
        <h2>登录管理后台</h2>
        <p class="form-sub">使用管理员账号进入发小蜜 OPC 智能运营中心</p>

        <el-form ref="formRef" :model="form" :rules="rules" label-position="top" size="large" @keyup.enter="submit">
          <el-form-item label="管理员账号" prop="username">
            <el-input v-model.trim="form.username" placeholder="请输入账号" autocomplete="username" :prefix-icon="User" />
          </el-form-item>
          <el-form-item label="登录密码" prop="password">
            <el-input v-model="form.password" type="password" placeholder="请输入密码" show-password autocomplete="current-password" :prefix-icon="Lock" />
          </el-form-item>
          <div class="form-extra">
            <span><el-icon><CircleCheck /></el-icon> 基于管理员角色与权限控制访问</span>
          </div>
          <el-button type="primary" class="login-btn" :loading="loading" @click="submit">
            进入运营中心
            <el-icon v-if="!loading" class="el-icon--right"><Right /></el-icon>
          </el-button>
        </el-form>

        <div class="cred-hint">
          <el-icon><Key /></el-icon>
          <div>
            <b>本地演示管理员</b>
            <span>账号 admin　密码 HairBee@Admin2026（由环境变量配置时可覆盖）</span>
          </div>
        </div>

        <div class="form-foot">
          <span>发小蜜 · 智能发质检测与个性化养护</span>
          <span>v7.0</span>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { CircleCheck, Cpu, DataAnalysis, Key, Lock, Monitor, Right, User } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import { errorMessage } from '@/api/http'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()
const formRef = ref<FormInstance>()
const loading = ref(false)
const form = reactive({ username: 'admin', password: '' })
const rules: FormRules = {
  username: [{ required: true, message: '请输入管理员账号', trigger: 'blur' }],
  password: [{ required: true, message: '请输入登录密码', trigger: 'blur' }]
}
const features = [
  { icon: Cpu, title: '五个智能体', desc: '总控 · 视觉 · 画像 · 推荐 · 内容' },
  { icon: DataAnalysis, title: '真实数据底座', desc: '运营指标与成本统计均来自数据库' },
  { icon: Monitor, title: '全链路可观测', desc: '运行任务、耗时与脱敏摘要实时追踪' }
]
async function submit() {
  if (!formRef.value || loading.value) return
  const ok = await formRef.value.validate().catch(() => false)
  if (!ok) return
  loading.value = true
  try {
    await auth.login(form.username, form.password)
    ElMessage.success('登录成功，欢迎回来')
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : '/overview'
    await router.replace(redirect.startsWith('/') && !redirect.startsWith('/login') ? redirect : '/overview')
  } catch (e) {
    ElMessage.error(errorMessage(e, '登录失败，请检查账号或密码'))
  } finally {
    loading.value = false
  }
}
</script>

<style scoped lang="scss">
.login-page { min-height: 100vh; display: flex; background: #f6f4ed; }
.brand-pane {
  position: relative; width: 55%; min-height: 100vh; padding: 38px 54px 34px; overflow: hidden; color: #eff5ef;
  display: flex; flex-direction: column; justify-content: space-between;
  background:
    radial-gradient(700px 460px at 85% 9%, rgba(231,170,69,.16), transparent 65%),
    radial-gradient(620px 520px at 6% 100%, rgba(58,120,94,.42), transparent 65%),
    linear-gradient(145deg, #0d201a 0%, #15362b 55%, #102a21 100%);
}
.bee-grid {
  position: absolute; inset: 0; opacity: .38; pointer-events: none;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='84' height='96' viewBox='0 0 84 96'%3E%3Cg fill='none' stroke='%23a9c5b5' stroke-opacity='.15' stroke-width='1'%3E%3Cpath d='M21 1 42 13v24L21 49 0 37V13Z'/%3E%3Cpath d='M63 25 84 37v24L63 73 42 61V37Z'/%3E%3Cpath d='M21 49 42 61v24L21 97 0 85V61Z'/%3E%3Cpath d='M63 73 84 85v24l-21 12-21-12V85Z'/%3E%3C/g%3E%3C/svg%3E");
  mask-image: linear-gradient(135deg, transparent 15%, #000 60%, transparent 100%);
}
.orb { position: absolute; border-radius: 50%; filter: blur(2px); pointer-events: none; }
.orb-a { width: 360px; height: 360px; right: -130px; bottom: -120px; background: radial-gradient(circle at 35% 35%, rgba(231,170,69,.22), rgba(231,170,69,.02) 62%, transparent 70%); border: 1px solid rgba(231,170,69,.12); }
.orb-b { width: 220px; height: 220px; left: 20%; top: 20%; background: radial-gradient(circle, rgba(74,143,113,.18), transparent 68%); }
.brand-top { display: flex; align-items: center; justify-content: space-between; position: relative; z-index: 2; }
.logo-lock { display: flex; align-items: center; gap: 12px; }
.logo-name { font-size: 22px; font-weight: 800; color: #f7f2e6; letter-spacing: 2px; }
.logo-name span { background: var(--honey); color: #15261f; font-size: 10px; letter-spacing: 1px; padding: 3px 6px; border-radius: 5px; vertical-align: 3px; margin-left: 3px; }
.logo-sub { font-size: 9px; letter-spacing: 2.2px; color: #86a999; margin-top: 3px; font-weight: 600; }
.version-chip { font-size: 10px; letter-spacing: 1.8px; color: #d2b77f; border: 1px solid rgba(231,170,69,.28); padding: 6px 11px; border-radius: 99px; background: rgba(231,170,69,.06); font-family: "JetBrains Mono", Consolas, monospace; }
.brand-copy { position: relative; z-index: 2; max-width: 620px; padding: 30px 0; }
.kicker { display: flex; align-items: center; gap: 11px; color: #d5b678; font-size: 12px; letter-spacing: 3px; font-weight: 700; margin-bottom: 24px; }
.kicker span { width: 28px; height: 1.5px; background: var(--honey); border-radius: 2px; }
h1 { font-size: clamp(34px, 3.8vw, 52px); line-height: 1.28; letter-spacing: -1.5px; margin: 0 0 24px; font-weight: 800; color: #f3f0e6; }
h1::first-line { color: #fbf7ed; }
.brand-copy p { max-width: 510px; font-size: 14.5px; line-height: 1.95; color: #adc5b7; margin: 0 0 40px; }
.feature-row { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
.feature { display: flex; gap: 11px; align-items: flex-start; padding: 14px 12px; background: rgba(255,255,255,.045); border: 1px solid rgba(255,255,255,.075); border-radius: 13px; backdrop-filter: blur(6px); }
.f-ico { width: 30px; height: 30px; border-radius: 9px; display: grid; place-items: center; color: var(--honey); background: rgba(231,170,69,.10); flex-shrink: 0; font-size: 16px; }
.feature b { display: block; font-size: 12.5px; color: #f0eee4; white-space: nowrap; }
.feature span { display: block; font-size: 10px; color: #89a696; margin-top: 5px; line-height: 1.6; }
.brand-foot { display: flex; align-items: center; gap: 16px; position: relative; z-index: 2; flex-wrap: wrap; }
.agent-stack { display: flex; }
.agent-stack span { width: 30px; height: 30px; border-radius: 50%; display: grid; place-items: center; font-size: 9.5px; font-weight: 700; background: #1f4d3c; border: 2px solid #102a21; margin-left: -7px; color: #cfe0d4; }
.agent-stack span:first-child { margin-left: 0; background: var(--honey); color: #1a2a22; }
.foot-note { font-size: 11px; color: #7d9d8c; letter-spacing: .3px; }
.form-pane { flex: 1; display: flex; align-items: center; justify-content: center; padding: 36px 44px; position: relative; background:
  radial-gradient(520px 400px at 100% 0%, rgba(226, 235, 221, .8), transparent 70%), #f6f4ed; }
.form-wrap { width: 100%; max-width: 400px; }
.form-kicker { font-size: 10px; font-weight: 800; letter-spacing: 2.6px; color: #7d9a88; margin-bottom: 10px; }
h2 { font-size: 29px; letter-spacing: -.5px; color: var(--forest-950); margin: 0 0 8px; font-weight: 800; }
.form-sub { font-size: 13px; color: #7a8a80; margin: 0 0 30px; }
:deep(.el-form-item) { margin-bottom: 20px; }
:deep(.el-form-item__label) { font-size: 12.5px; color: #42564b; font-weight: 700; padding-bottom: 7px; }
:deep(.el-input__wrapper) { background: #fff; padding: 3px 13px; box-shadow: 0 0 0 1px #dde3da inset, 0 2px 5px rgba(16,35,28,.025); }
:deep(.el-input__inner) { font-size: 14px; }
.form-extra { display: flex; justify-content: space-between; align-items: center; margin: -3px 0 20px; }
.form-extra span { font-size: 11.5px; color: #7d8f84; display: flex; align-items: center; gap: 5px; }
.form-extra .el-icon { color: #4c8a6c; }
.login-btn { width: 100%; height: 46px; font-size: 14px; letter-spacing: 1px; border-radius: 11px; box-shadow: 0 8px 18px rgba(24, 66, 48, .18); }
.cred-hint { display: flex; gap: 10px; margin-top: 24px; padding: 12px 14px; border: 1px dashed #d5d9ca; background: rgba(255,255,255,.5); border-radius: 11px; align-items: flex-start; color: #8a7c5c; }
.cred-hint .el-icon { font-size: 15px; margin-top: 2px; color: #b68b3d; }
.cred-hint b { display: block; font-size: 11.5px; color: #6d613f; margin-bottom: 3px; }
.cred-hint span { font-size: 11px; line-height: 1.65; color: #84795e; word-break: break-word; }
.form-foot { display: flex; justify-content: space-between; margin-top: 46px; font-size: 10.5px; color: #9aa79e; letter-spacing: .3px; }
@media (max-width: 1020px) { .brand-pane { width: 48%; padding: 30px 34px; } .feature-row { grid-template-columns: 1fr; } .feature { padding: 11px; } }
@media (max-width: 800px) { .brand-pane { display: none; } .form-pane { flex: 1; } }
</style>
