<script setup lang="ts">
import { reactive, ref } from 'vue'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbTag from '@/components/HbTag.vue'
import { STORAGE_KEYS, getStorage, setStorage } from '@/utils/storage'
import { go, ROUTES } from '@/router/navigation'

interface SubscribePrefs {
  reportReady: boolean
  careReminder: boolean
  membershipExpire: boolean
  marketing: boolean
}

const SUB_KEY = `${STORAGE_KEYS.modeNoticeDismissed}_sub`

const saved = getStorage<SubscribePrefs>(SUB_KEY, {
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
  setStorage(SUB_KEY, { ...prefs })
  savedTip.value = true
  uni.showToast({ title: '提醒偏好已保存到本机', icon: 'none' })
}

function requestWechatSubscribe() {
  uni.showToast({ title: '订阅消息模板尚未配置', icon: 'none' })
}
</script>

<template>
  <HbPage title="订阅提醒" :back="true">
    <view class="sb-banner">
      <view class="sb-banner__head">
        <uni-icons type="info" size="14" color="#7C5206" />
        <text class="sb-banner__title">订阅通道未配置</text>
        <HbTag variant="gold">未启用</HbTag>
      </view>
      <text class="sb-banner__text">
        微信订阅消息需要在微信公众平台申请模板 ID，并在服务端配置模板与用户授权后才能发送。当前只保存本机提醒偏好，不会真实推送。
      </text>
    </view>

    <view class="sb-rows">
      <view v-for="item in items" :key="item.key" class="sb-row" @click="toggle(item.key)">
        <view class="sb-row__main">
          <text class="sb-row__title">{{ item.title }}</text>
          <text class="sb-row__desc">{{ item.desc }}</text>
        </view>
        <view class="sb-switch" :class="{ 'sb-switch--on': prefs[item.key] }">
          <view class="sb-switch__thumb" />
        </view>
      </view>
    </view>

    <text v-if="savedTip" class="sb-saved">提醒偏好已保存在本机</text>

    <view class="sb-actions">
      <HbButton size="lg" @click="save">保存提醒偏好</HbButton>
      <HbButton variant="secondary" size="md" @click="requestWechatSubscribe">申请微信订阅消息授权</HbButton>
      <HbButton variant="ghost" size="md" @click="go(ROUTES.privacyAuth)">查看授权管理</HbButton>
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.sb-banner {
  padding: 12px 14px;
  border-radius: var(--hb-radius-card);
  background: var(--hb-warning-soft);
}

.sb-banner__head {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 5px;
}

.sb-banner__title {
  flex: 1;
  font-size: var(--hb-font-sm);
  font-weight: 600;
  color: var(--hb-warning-ink);
}

.sb-banner__text {
  display: block;
  margin-top: 5px;
  font-size: var(--hb-font-xs);
  line-height: 1.65;
  color: var(--hb-warning-ink);
}

.sb-rows {
  margin-top: 14px;
  background: var(--hb-surface);
  border-radius: var(--hb-radius-card);
  box-shadow: var(--hb-shadow-card);
  padding: 2px 14px;
}

.sb-row {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 12px;
  min-height: 56px;
  padding: 12px 0;
  border-bottom: 1px solid var(--hb-line);
}

.sb-row:last-child {
  border-bottom: none;
}

.sb-row__main {
  flex: 1;
  min-width: 0;
}

.sb-row__title {
  display: block;
  font-size: var(--hb-font-base);
  font-weight: 500;
  color: var(--hb-text);
}

.sb-row__desc {
  display: block;
  margin-top: 2px;
  font-size: var(--hb-font-xs);
  line-height: 1.5;
  color: var(--hb-text-3);
}

.sb-switch {
  width: 44px;
  height: 26px;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-neutral-soft);
  border: 1px solid var(--hb-line);
  padding: 3px;
  flex-shrink: 0;
  transition: background var(--hb-motion-fast) var(--hb-motion-ease);
}

.sb-switch--on {
  background: var(--hb-primary);
  border-color: var(--hb-primary);
}

.sb-switch__thumb {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: var(--hb-surface);
  transition: transform var(--hb-motion-fast) var(--hb-motion-ease);
}

.sb-switch--on .sb-switch__thumb {
  transform: translateX(18px);
}

.sb-saved {
  display: block;
  margin-top: 10px;
  font-size: var(--hb-font-xs);
  color: var(--hb-success);
}

.sb-actions {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
