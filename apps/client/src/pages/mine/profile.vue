<script setup lang="ts">
import { reactive, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import HbChip from '@/components/HbChip.vue'
import { useUserStore } from '@/stores/user'
import { getPreferencesApi, updatePreferencesApi } from '@/api/user'
import { go, ROUTES } from '@/router/navigation'
import { showError } from '@/utils/errors'
import { describeError } from '@/utils/errors'

const userStore = useUserStore()

const loading = ref(false)
const savingProfile = ref(false)
const savingPrefs = ref(false)
const errorMsg = ref('')

const profile = reactive({
  nickname: '',
  gender: '',
  birth_year: '',
  city: '',
  bio: ''
})

const prefs = reactive({
  fragrance_free: false,
  fragrance_preference: '',
  excluded_ingredients: '',
  excluded_brands: '',
  budget_min: '',
  budget_max: '',
  other_needs: ''
})

const genderOptions = ['不透露', '女', '男', '其他']

async function loadAll() {
  if (!userStore.isLoggedIn) return
  loading.value = true
  errorMsg.value = ''
  try {
    const me = await userStore.fetchMe()
    if (me) {
      profile.nickname = me.user.nickname
      profile.gender = me.profile?.gender || ''
      profile.birth_year = me.profile?.birth_year ? String(me.profile.birth_year) : ''
      profile.city = me.profile?.city || ''
      profile.bio = me.profile?.bio || ''
    }
    const p = await getPreferencesApi()
    prefs.fragrance_free = p.fragrance_free
    prefs.fragrance_preference = p.fragrance_preference || ''
    prefs.excluded_ingredients = p.excluded_ingredients.join('、')
    prefs.excluded_brands = p.excluded_brands.join('、')
    prefs.budget_min = p.budget_min !== null && p.budget_min !== undefined ? String(p.budget_min / 100) : ''
    prefs.budget_max = p.budget_max !== null && p.budget_max !== undefined ? String(p.budget_max / 100) : ''
    prefs.other_needs = p.other_needs || ''
  } catch (e) {
    errorMsg.value = describeError(e)
  } finally {
    loading.value = false
  }
}

onShow(() => {
  loadAll()
})

function splitList(text: string): string[] {
  return text
    .split(/[、,，\s]+/)
    .map((item) => item.trim())
    .filter(Boolean)
}

function parseYuan(text: string): number | null {
  const value = text.trim()
  if (!value) return null
  const num = Number(value)
  if (!Number.isFinite(num) || num < 0) return NaN
  return Math.round(num * 100)
}

async function saveProfile() {
  if (savingProfile.value) return
  const nickname = profile.nickname.trim()
  if (!nickname) {
    uni.showToast({ title: '昵称不能为空', icon: 'none' })
    return
  }
  let birthYear: number | null = null
  if (profile.birth_year.trim()) {
    birthYear = Number(profile.birth_year.trim())
    if (!Number.isInteger(birthYear) || birthYear < 1900 || birthYear > 2026) {
      uni.showToast({ title: '出生年份需在 1900 至 2026 之间', icon: 'none' })
      return
    }
  }
  savingProfile.value = true
  try {
    await userStore.updateProfile({
      nickname,
      gender: profile.gender && profile.gender !== '不透露' ? profile.gender : null,
      birth_year: birthYear,
      city: profile.city.trim() || null,
      bio: profile.bio.trim() || null
    })
    uni.showToast({ title: '个人资料已保存', icon: 'none' })
  } catch (e) {
    showError(e)
  } finally {
    savingProfile.value = false
  }
}

async function savePreferences() {
  if (savingPrefs.value) return
  const min = parseYuan(prefs.budget_min)
  const max = parseYuan(prefs.budget_max)
  if (Number.isNaN(min) || Number.isNaN(max)) {
    uni.showToast({ title: '预算请输入不小于 0 的数字', icon: 'none' })
    return
  }
  if (min !== null && max !== null && min > max) {
    uni.showToast({ title: '最低预算不能高于最高预算', icon: 'none' })
    return
  }
  savingPrefs.value = true
  try {
    await updatePreferencesApi({
      fragrance_free: prefs.fragrance_free,
      fragrance_preference: prefs.fragrance_preference.trim() || null,
      excluded_ingredients: splitList(prefs.excluded_ingredients),
      excluded_brands: splitList(prefs.excluded_brands),
      budget_min: min,
      budget_max: max,
      other_needs: prefs.other_needs.trim() || null
    })
    uni.showToast({ title: '洗护偏好已保存', icon: 'none' })
  } catch (e) {
    showError(e)
  } finally {
    savingPrefs.value = false
  }
}
</script>

<template>
  <HbPage title="个人资料" :back="true">
    <template v-if="userStore.isLoggedIn">
      <view class="profile-head">
        <image class="profile-head__avatar" :src="userStore.user?.avatar_url || '/static/brand/bee-avatar.png'" mode="aspectFill" />
        <view class="hb-flex-1">
          <text class="profile-head__name">{{ userStore.user?.nickname }}</text>
          <view class="hb-row hb-gap-2 profile-head__meta">
            <HbTag variant="gray">小蜜号 {{ userStore.user?.user_no }}</HbTag>
            <HbTag v-if="userStore.isDemoAccount" variant="gold">演示账号</HbTag>
          </view>
        </view>
      </view>

      <view v-if="errorMsg" class="hb-notice hb-notice--info hb-mt-3">
        {{ errorMsg }}
        <text class="hb-link hb-press" @click="loadAll"> 重新加载</text>
      </view>

      <HbCard class="hb-mt-4" padding="16px">
        <text class="hb-card-title">基础资料</text>
        <view class="form-item">
          <text class="hb-label">昵称</text>
          <input v-model="profile.nickname" class="hb-input" maxlength="30" placeholder="1-30 个字符" />
        </view>
        <view class="form-item">
          <text class="hb-label">性别</text>
          <view class="chip-row">
            <HbChip
              v-for="g in genderOptions"
              :key="g"
              :label="g"
              :active="profile.gender === g || (!profile.gender && g === '不透露')"
              @click="profile.gender = g"
            />
          </view>
        </view>
        <view class="form-item">
          <text class="hb-label">出生年份（选填）</text>
          <input v-model="profile.birth_year" class="hb-input" type="number" maxlength="4" placeholder="例如：2000" />
        </view>
        <view class="form-item">
          <text class="hb-label">所在城市（选填）</text>
          <input v-model="profile.city" class="hb-input" maxlength="40" placeholder="例如：宁夏中卫" />
        </view>
        <view class="form-item">
          <text class="hb-label">个人简介（选填）</text>
          <textarea v-model="profile.bio" class="hb-textarea" maxlength="120" placeholder="简单介绍一下你的发质困扰或洗护目标" />
        </view>
        <HbButton size="lg" :loading="savingProfile" @click="saveProfile">保存个人资料</HbButton>
      </HbCard>

      <HbCard class="hb-mt-4" padding="16px">
        <view class="hb-between">
          <text class="hb-card-title">洗护偏好</text>
          <HbTag variant="gray">写入用户偏好表</HbTag>
        </view>
        <text class="hb-muted prefs-desc">偏好用于后续推荐过滤与解释，例如排除不耐受成分、无香偏好与预算范围。</text>

        <view class="pref-switch hb-press" @click="prefs.fragrance_free = !prefs.fragrance_free">
          <view class="hb-flex-1">
            <text class="pref-switch__title">无香偏好</text>
            <text class="pref-switch__desc">开启后，推荐时将排除含香精的洗护产品</text>
          </view>
          <view class="pref-switch__track" :class="{ 'pref-switch__track--on': prefs.fragrance_free }">
            <view class="pref-switch__thumb" />
          </view>
        </view>

        <view class="form-item">
          <text class="hb-label">香味偏好（选填）</text>
          <input v-model="prefs.fragrance_preference" class="hb-input" maxlength="30" placeholder="例如：清淡花香、果香调、木质调" />
        </view>
        <view class="form-item">
          <text class="hb-label">希望排除的成分（选填）</text>
          <input v-model="prefs.excluded_ingredients" class="hb-input" maxlength="200" placeholder="多个成分用顿号或逗号分隔，例如：水杨酸、香精" />
        </view>
        <view class="form-item">
          <text class="hb-label">希望排除的品牌（选填）</text>
          <input v-model="prefs.excluded_brands" class="hb-input" maxlength="200" placeholder="多个品牌用顿号或逗号分隔" />
        </view>
        <view class="budget-row">
          <view class="budget-item">
            <text class="hb-label">最低预算（元）</text>
            <input v-model="prefs.budget_min" class="hb-input" type="digit" maxlength="6" placeholder="例如：50" />
          </view>
          <view class="budget-item">
            <text class="hb-label">最高预算（元）</text>
            <input v-model="prefs.budget_max" class="hb-input" type="digit" maxlength="6" placeholder="例如：150" />
          </view>
        </view>
        <view class="form-item">
          <text class="hb-label">其他特殊需求（选填）</text>
          <textarea v-model="prefs.other_needs" class="hb-textarea" maxlength="300" placeholder="例如：头皮容易不适、希望泡沫细腻等" />
        </view>
        <HbButton size="lg" :loading="savingPrefs" @click="savePreferences">保存洗护偏好</HbButton>
      </HbCard>

      <view class="profile-links">
        <text class="hb-link hb-press" @click="go(ROUTES.privacyAuth)">隐私与授权管理</text>
        <text class="hb-link hb-press" @click="go(ROUTES.deleteAccount)">账号注销</text>
      </view>
    </template>

    <HbCard v-else class="hb-mt-3">
      <HbEmpty title="登录后管理个人资料" desc="登录后可编辑昵称、城市、洗护偏好与排除成分，数据将持久化保存。" action-text="去登录" @action="go(ROUTES.login)" />
    </HbCard>
  </HbPage>
</template>

<style lang="scss" scoped>
.profile-head {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 12px;
  padding: 14px;
  border-radius: 20px;
  background: var(--hb-gradient-warm);
}

.profile-head__avatar {
  width: 62px;
  height: 62px;
  border-radius: 50%;
  border: 2px solid var(--hb-surface);
  background: var(--hb-surface);
  flex-shrink: 0;
}

.profile-head__name {
  display: block;
  font-size: 19px;
  font-weight: 700;
  color: var(--hb-text);
}

.profile-head__meta {
  margin-top: 6px;
  flex-wrap: wrap;
}

.form-item {
  margin-top: 14px;
}

.chip-row {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 8px;
}

.prefs-desc {
  display: block;
  margin-top: 6px;
  line-height: 1.6;
}

.pref-switch {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 12px;
  margin-top: 14px;
  padding: 12px;
  border-radius: 14px;
  background: var(--hb-bg);
}

.pref-switch__title {
  display: block;
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.pref-switch__desc {
  display: block;
  margin-top: 2px;
  font-size: 11px;
  color: var(--hb-text-3);
}

.pref-switch__track {
  width: 44px;
  height: 26px;
  border-radius: 999px;
  background: var(--hb-neutral-soft);
  padding: 3px;
  flex-shrink: 0;
  transition: background 180ms ease;
}

.pref-switch__track--on {
  background: var(--hb-primary);
}

.pref-switch__thumb {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: var(--hb-surface);
  transition: transform 180ms ease;
}

.pref-switch__track--on .pref-switch__thumb {
  transform: translateX(18px);
}

.budget-row {
  display: flex;
  flex-direction: row;
  gap: 10px;
  margin-top: 14px;
}

.budget-item {
  flex: 1;
  min-width: 0;
}

.profile-links {
  display: flex;
  flex-direction: row;
  justify-content: space-around;
  padding: 18px 0 4px;
}
</style>
