<script setup lang="ts">
import { reactive, ref } from 'vue'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import { STORAGE_KEYS, getStorage, setStorage } from '@/utils/storage'
import { go, ROUTES } from '@/router/navigation'

interface SubscribePrefs {
  reportReady: boolean
  careReminder: boolean
  membershipExpire: boolean
  marketing: boolean
}

const saved = getStorage<SubscribePrefs>(STORAGE_KEYS.modeNoticeDismissed + '_sub', {
  reportReady: true,
  careReminder: true,
  membershipExpire: false,
  marketing: false
})

const prefs = reactive<SubscribePrefs>({ ...saved })
const savedTip = ref(false)

const items = [
  { key: 'reportReady', title: '报告生成提醒', desc: '发质分析报告生成后提醒我查看' },
  { key: 'careReminder', title: '养护打卡提醒', desc: '每天提醒我完成养护计划打卡' },
  { key: 'membershipExpire', title: '会员到期提醒', desc: '会员权益到期前提醒（会员功能上线后生效）' },
  { key: 'marketing', title: '活动与优惠提醒', desc: '接收活动与优惠信息（默认关闭）' }
] as const

function toggle(key: keyof SubscribePrefs) {
  prefs[key] = !prefs[key]
  savedTip.value = false
}

function save() {
  setStorage(STORAGE_KEYS.modeNoticeDismissed + '_sub', { ...prefs })
  savedTip.value = true
  uni.showToast({ title: '提醒偏好已保存到本机', icon: 'none' })
}

function requestWechatSubscribe() {
  uni.showModal({
    title: '订阅消息模板尚未配置',
    content: '微信订阅消息需要在微信公众平台申请模板 ID，并在服务端配置模板与用户授权后启用。当前仅保存本机提醒偏好，不会发送真实订阅消息。',
    showCancel: false,
    confirmText: '我知道了'
  })
}
</script>

<template>
  <HbPage title="订阅提醒" :back="true">
    <view class="hb-notice">
      微信小程序订阅消息与短信提醒尚未配置，当前仅保存提醒偏好在本地，不会真实推送。配置模板 ID 并接入服务端后启用。
    </view>

    <HbCard class="hb-mt-4" padding="4px 16px">
      <view v-for="item in items" :key="item.key" class="sub-row hb-press" @click="toggle(item.key)">
        <view class="hb-flex-1">
          <text class="sub-title">{{ item.title }}</text>
          <text class="sub-desc">{{ item.desc }}</text>
        </view>
        <view class="sub-switch" :class="{ 'sub-switch--on': prefs[item.key] }">
          <view class="sub-switch__thumb" />
        </view>
      </view>
    </HbCard>

    <text v-if="savedTip" class="sub-saved">提醒偏好已保存在本机</text>

    <view class="sub-actions">
      <HbButton size="lg" @click="save">保存提醒偏好</HbButton>
      <HbButton variant="secondary" size="md" @click="requestWechatSubscribe">申请微信订阅消息授权</HbButton>
      <HbButton variant="ghost" size="md" @click="go(ROUTES.privacyAuth)">查看授权管理</HbButton>
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.sub-row {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 12px;
  padding: 14px 0;
  border-bottom: 1px solid var(--hb-line);
}

.sub-row:last-child {
  border-bottom: none;
}

.sub-title {
  display: block;
  font-size: 14px;
  font-weight: 500;
  color: var(--hb-text);
}

.sub-desc {
  display: block;
  margin-top: 2px;
  font-size: 11px;
  line-height: 1.5;
  color: var(--hb-text-3);
}

.sub-switch {
  width: 44px;
  height: 26px;
  border-radius: 999px;
  background: #e5d9d2;
  padding: 3px;
  flex-shrink: 0;
  transition: background 180ms ease;
}

.sub-switch--on {
  background: var(--hb-primary);
}

.sub-switch__thumb {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: #fff;
  transition: transform 180ms ease;
}

.sub-switch--on .sub-switch__thumb {
  transform: translateX(18px);
}

.sub-saved {
  display: block;
  margin-top: 10px;
  font-size: 12px;
  color: var(--hb-success);
}

.sub-actions {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
