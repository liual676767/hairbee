<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppIcon from '../components/AppIcon.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import PageHeader from '../components/PageHeader.vue'
import { ucApi } from '../api'
import { errorText } from '../api/http'
import { toast } from '../stores/ui'
import type { UserPublic } from '../types'
import { AVATARS, avatarStyle } from '../utils/format'

const router = useRouter()
const loading = ref(true)
const loadError = ref('')
const saving = ref(false)
const formError = ref('')
const original = ref<UserPublic | null>(null)

const form = reactive({
  nickname: '',
  avatar: 'sprout',
  gender: 'secret',
  birthday: '',
  hair_type: '',
  scalp_type: '',
  bio: '',
})

const avatarKeys = Object.keys(AVATARS)
const genders = [
  { value: 'female', label: '女' },
  { value: 'male', label: '男' },
  { value: 'other', label: '其他' },
  { value: 'secret', label: '保密' },
]
const hairTypes = [
  { value: '', label: '未填写' },
  { value: 'fine', label: '细软' },
  { value: 'medium', label: '中等' },
  { value: 'coarse', label: '粗硬' },
  { value: 'wavy', label: '微卷' },
  { value: 'curly', label: '卷发' },
]
const scalpTypes = [
  { value: '', label: '未填写' },
  { value: 'oily', label: '油性' },
  { value: 'dry', label: '干性' },
  { value: 'normal', label: '中性' },
  { value: 'sensitive', label: '敏感' },
]

const phoneBound = computed(() => Boolean(original.value?.phone_bound))
const phoneMasked = computed(() => original.value?.phone_masked || '')

function fillForm(user: UserPublic) {
  original.value = user
  form.nickname = user.nickname
  form.avatar = user.avatar
  form.gender = user.gender
  form.birthday = user.birthday || ''
  form.hair_type = user.hair_type
  form.scalp_type = user.scalp_type
  form.bio = user.bio
}

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    const data = await ucApi.profile()
    fillForm(data.user)
  } catch (e) {
    loadError.value = errorText(e)
  } finally {
    loading.value = false
  }
}

function resetForm() {
  if (original.value) fillForm(original.value)
  formError.value = ''
}

async function save() {
  if (saving.value) return
  formError.value = ''
  const nickname = form.nickname.trim()
  if (!nickname) {
    formError.value = '昵称不能为空'
    return
  }
  if (nickname.length > 20) {
    formError.value = '昵称最多 20 个字'
    return
  }
  if (form.bio.length > 200) {
    formError.value = '个人简介最多 200 个字'
    return
  }
  saving.value = true
  try {
    const data = await ucApi.updateProfile({
      nickname,
      avatar: form.avatar,
      gender: form.gender,
      birthday: form.birthday || null,
      hair_type: form.hair_type,
      scalp_type: form.scalp_type,
      bio: form.bio.trim(),
    })
    fillForm(data.user)
    toast(data.message || '个人资料已保存')
  } catch (e) {
    formError.value = errorText(e)
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <main class="page with-nav">
    <PageHeader title="个人资料" subtitle="完善资料，让护理建议更贴合你" :back="false" />

    <div class="body-pad">
      <ErrorBlock v-if="loadError" :message="loadError" @retry="load" />
      <div v-else-if="loading" class="stack">
        <div class="skeleton" style="height: 150px; border-radius: 24px" />
        <div class="skeleton" style="height: 290px; border-radius: 24px" />
        <div class="skeleton" style="height: 170px; border-radius: 24px" />
      </div>
      <template v-else>
        <section class="profile-preview">
          <div class="preview-avatar" :style="{ background: avatarStyle(form.avatar) }" data-testid="profile-avatar-preview">
            <AppIcon :name="form.avatar" :size="36" :stroke="1.6" />
          </div>
          <div class="grow">
            <div class="preview-name display-title">{{ form.nickname || '你的昵称' }}</div>
            <div class="preview-sub">@{{ original?.username }}</div>
            <div class="row wrap" style="gap: 5px; margin-top: 7px">
              <span class="tag tag-primary">{{ hairTypes.find((h) => h.value === form.hair_type)?.label }}发质</span>
              <span class="tag tag-success">{{ scalpTypes.find((s) => s.value === form.scalp_type)?.label }}头皮</span>
            </div>
          </div>
        </section>

        <section class="card" style="margin-top: 14px">
          <h2 class="block-title">选择头像</h2>
          <div class="avatar-picker">
            <button
              v-for="key in avatarKeys"
              :key="key"
              type="button"
              class="avatar-option"
              :class="{ active: form.avatar === key }"
              :aria-label="`选择${AVATARS[key].label}头像`"
              :aria-pressed="form.avatar === key"
              :data-testid="`profile-avatar-${key}`"
              @click="form.avatar = key"
            >
              <span class="avatar-option-inner" :style="{ background: AVATARS[key].bg }">
                <AppIcon :name="key" :size="22" :stroke="1.7" />
              </span>
              <span>{{ AVATARS[key].label }}</span>
            </button>
          </div>
        </section>

        <section class="card form-card">
          <h2 class="block-title">基础信息</h2>
          <div class="stack">
            <div class="field">
              <label for="profile-nickname">昵称</label>
              <input
                id="profile-nickname"
                v-model="form.nickname"
                class="input"
                maxlength="20"
                placeholder="请输入昵称"
                data-testid="profile-nickname"
              />
              <span class="form-hint">{{ form.nickname.length }}/20</span>
            </div>
            <div class="field">
              <label>性别</label>
              <div class="choice-row">
                <button
                  v-for="g in genders"
                  :key="g.value"
                  type="button"
                  class="choice"
                  :class="{ active: form.gender === g.value }"
                  :data-testid="`profile-gender-${g.value}`"
                  @click="form.gender = g.value"
                >
                  {{ g.label }}
                </button>
              </div>
            </div>
            <div class="field">
              <label for="profile-birthday">出生日期</label>
              <input
                id="profile-birthday"
                v-model="form.birthday"
                class="input"
                type="date"
                max="2026-12-23"
                data-testid="profile-birthday"
              />
              <span class="form-hint">用于计算年龄段建议，可留空</span>
            </div>
          </div>
        </section>

        <section class="card form-card">
          <h2 class="block-title">发质与头皮</h2>
          <div class="stack">
            <div class="field">
              <label>发质类型</label>
              <div class="choice-row">
                <button
                  v-for="item in hairTypes"
                  :key="item.value"
                  type="button"
                  class="choice"
                  :class="{ active: form.hair_type === item.value }"
                  :data-testid="`profile-hair-${item.value || 'none'}`"
                  @click="form.hair_type = item.value"
                >
                  {{ item.label }}
                </button>
              </div>
            </div>
            <div class="field">
              <label>头皮类型</label>
              <div class="choice-row">
                <button
                  v-for="item in scalpTypes"
                  :key="item.value"
                  type="button"
                  class="choice"
                  :class="{ active: form.scalp_type === item.value }"
                  :data-testid="`profile-scalp-${item.value || 'none'}`"
                  @click="form.scalp_type = item.value"
                >
                  {{ item.label }}
                </button>
              </div>
            </div>
            <div class="field">
              <label for="profile-bio">个人简介</label>
              <textarea
                id="profile-bio"
                v-model="form.bio"
                class="textarea"
                maxlength="200"
                placeholder="记录你的护发目标或当前困扰（选填）"
                data-testid="profile-bio"
              />
              <span class="form-hint" style="text-align: right">{{ form.bio.length }}/200</span>
            </div>
          </div>
        </section>

        <button type="button" class="phone-entry" data-testid="profile-phone-link" @click="router.push('/phone')">
          <span class="icon-tile sage"><AppIcon name="phone" :size="19" /></span>
          <span class="grow" style="text-align: left">
            <span class="strong" style="display: block; font-size: 13.5px">手机号绑定</span>
            <span class="small muted">{{ phoneBound ? `已绑定 ${phoneMasked}` : '尚未绑定，绑定后可用于登录' }}</span>
          </span>
          <span class="tag" :class="phoneBound ? 'tag-success' : 'tag-warn'">{{ phoneBound ? '已绑定' : '去绑定' }}</span>
          <AppIcon name="chevron-right" :size="16" class="muted" />
        </button>

        <p v-if="formError" class="form-error" role="alert" style="margin-top: 14px" data-testid="profile-error">{{ formError }}</p>

        <div class="save-bar">
          <button type="button" class="btn btn-outline" data-testid="profile-reset" @click="resetForm">恢复原值</button>
          <button type="button" class="btn btn-primary grow" :disabled="saving" data-testid="profile-save" @click="save">
            <AppIcon name="check" :size="16" />{{ saving ? '保存中…' : '保存资料' }}
          </button>
        </div>
      </template>
    </div>
  </main>
</template>

<style scoped>
.profile-preview {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px;
  border-radius: 24px;
  background:
    radial-gradient(circle at 96% 0%, rgba(240, 187, 102, 0.24), transparent 50%),
    var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.85);
  box-shadow: var(--shadow-sm);
}

.preview-avatar {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 68px;
  height: 68px;
  flex-shrink: 0;
  border-radius: 50%;
  color: #fff9ef;
  border: 3px solid rgba(255, 255, 255, 0.7);
  box-shadow: 0 8px 20px rgba(78, 48, 22, 0.2);
}

.preview-name {
  font-size: 21px;
  font-weight: 700;
  line-height: 1.3;
}

.preview-sub {
  font-size: 11.5px;
  color: var(--muted);
}

.block-title {
  font-size: 14px;
  font-weight: 700;
  margin-bottom: 12px;
}

.avatar-picker {
  display: grid;
  grid-template-columns: repeat(6, 1fr);
  gap: 6px;
}

.avatar-option {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 5px;
  padding: 4px 0;
  border: none;
  background: none;
  color: var(--muted);
  font-size: 10.5px;
}

.avatar-option-inner {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border-radius: 50%;
  color: #fff8ec;
  opacity: 0.62;
  transition: transform 0.15s ease, opacity 0.15s ease, box-shadow 0.15s ease;
}

.avatar-option.active {
  color: var(--ink);
  font-weight: 600;
}

.avatar-option.active .avatar-option-inner {
  opacity: 1;
  transform: scale(1.08);
  box-shadow: 0 0 0 3px var(--surface), 0 0 0 5px var(--primary);
}

.form-card {
  margin-top: 14px;
}

.phone-entry {
  display: flex;
  align-items: center;
  gap: 11px;
  width: 100%;
  margin-top: 14px;
  padding: 13px 14px;
  border-radius: 20px;
  border: 1px solid rgba(255, 255, 255, 0.8);
  background: var(--surface);
  box-shadow: var(--shadow-sm);
}

.save-bar {
  display: flex;
  gap: 10px;
  margin-top: 18px;
  padding-bottom: 8px;
}
</style>
