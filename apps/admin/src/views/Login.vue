<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import type { FormInstance, FormRules } from 'element-plus'
import { Lock, User } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()

const formRef = ref<FormInstance>()
const loading = ref(false)
const errorMsg = ref('')

const form = reactive({
  username: '',
  password: ''
})

const rules: FormRules = {
  username: [{ required: true, message: '请输入管理员账号', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }]
}

async function submit() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return
  loading.value = true
  errorMsg.value = ''
  try {
    await auth.login(form.username.trim(), form.password)
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : '/dashboard'
    router.replace(redirect)
  } catch (e: any) {
    errorMsg.value = e?.message || '登录失败，请检查账号密码'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <div class="login-brand">
      <div class="login-brand__content">
        <img class="login-brand__bee" src="/brand/bee-avatar.png" alt="发小蜜" />
        <h1 class="login-brand__name">发小蜜</h1>
        <p class="login-brand__en">HAIRBEE · 智能运营管理中心</p>
        <p class="login-brand__slogan">懂你的发质，选对每一次洗护。</p>
        <ul class="login-brand__points">
          <li>真实数据库统计的运营看板，不使用虚构指标</li>
          <li>用户敏感信息默认脱敏展示，操作全程审计</li>
          <li>独立演示模式与正式数据隔离，支持比赛展示</li>
        </ul>
      </div>
    </div>

    <div class="login-panel">
      <div class="login-card">
        <div class="login-mobile-brand">
          <img src="/brand/bee-avatar.png" alt="" />
          <span>发小蜜 · 运营管理中心</span>
        </div>
        <h2 class="login-card__title">管理员登录</h2>
        <p class="login-card__sub">使用管理员账号进入发小蜜运营工作台。</p>

        <el-form ref="formRef" :model="form" :rules="rules" label-position="top" size="large" @submit.prevent="submit">
          <el-form-item label="账号" prop="username">
            <el-input v-model="form.username" placeholder="管理员账号或邮箱" :prefix-icon="User" autocomplete="username" />
          </el-form-item>
          <el-form-item label="密码" prop="password">
            <el-input v-model="form.password" type="password" show-password placeholder="请输入密码" :prefix-icon="Lock" autocomplete="current-password" @keyup.enter="submit" />
          </el-form-item>
          <div v-if="errorMsg" class="login-error">{{ errorMsg }}</div>
          <el-button type="primary" class="login-submit" size="large" :loading="loading" @click="submit">登录运营管理中心</el-button>
        </el-form>

        <div class="login-card__foot">
          <span>发小蜜智能运营管理中心</span>
          <span>OPERATIONS ATELIER</span>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.login-page {
  min-height: 100vh;
  display: flex;
  background: var(--hb-bg);
}

.login-brand {
  flex: 1.1;
  background: linear-gradient(155deg, #fff1f2 0%, #ffe3e3 45%, #ffeccf 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 48px;
  position: relative;
  overflow: hidden;
}

.login-brand::after {
  content: '';
  position: absolute;
  width: 420px;
  height: 420px;
  border-radius: 50%;
  right: -140px;
  bottom: -160px;
  background: radial-gradient(circle, rgba(243, 184, 75, 0.28) 0%, rgba(243, 184, 75, 0) 70%);
}

.login-brand__content {
  max-width: 420px;
  position: relative;
  z-index: 1;
}

.login-brand__bee {
  width: 108px;
  height: 108px;
}

.login-brand__name {
  margin: 16px 0 0;
  font-size: 38px;
  font-weight: 700;
  letter-spacing: 4px;
  color: var(--hb-text);
}

.login-brand__en {
  margin: 6px 0 0;
  font-size: 12px;
  letter-spacing: 2px;
  color: var(--hb-primary-dark);
  font-weight: 600;
}

.login-brand__slogan {
  margin: 20px 0 0;
  font-size: 20px;
  font-weight: 600;
  color: #5a4038;
}

.login-brand__points {
  margin: 24px 0 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.login-brand__points li {
  position: relative;
  padding-left: 18px;
  font-size: 13px;
  line-height: 1.65;
  color: #6d564c;
}

.login-brand__points li::before {
  content: '';
  position: absolute;
  left: 0;
  top: 7px;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--hb-primary);
}

.login-panel {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 32px;
  background: #fff;
}

.login-card {
  width: 100%;
  max-width: 380px;
}

.login-card__title {
  margin: 0;
  font-size: 26px;
  font-weight: 700;
  color: var(--hb-text);
}

.login-card__sub {
  margin: 10px 0 26px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--hb-text-3);
}

.login-card__sub code {
  color: var(--hb-primary-dark);
  background: #fff1f3;
  padding: 1px 5px;
  border-radius: 4px;
  font-size: 11px;
}

.login-error {
  margin: -4px 0 14px;
  padding: 9px 12px;
  border-radius: 10px;
  background: #fff1f2;
  color: var(--hb-danger);
  font-size: 13px;
  line-height: 1.5;
}

.login-submit {
  width: 100%;
  height: 46px;
  margin-top: 6px;
  font-weight: 600;
  border-radius: 12px;
}

.login-card__foot {
  margin-top: 26px;
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  color: var(--hb-text-3);
}

@media (max-width: 860px) {
  .login-brand {
    display: none;
  }
  .login-panel {
    background: linear-gradient(180deg, #fff3ee 0%, #fff9f5 36%);
  }
}
</style>
