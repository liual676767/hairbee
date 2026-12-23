<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import { useAppStore } from '@/stores/app'
import { go, goTab, ROUTES } from '@/router/navigation'
import { STORAGE_KEYS, getStorage, setStorage } from '@/utils/storage'
import { ensureSessionForMode } from '@/utils/session'

interface DemoCheckinState {
  checked: boolean
  date: string
  note: string
}

const appStore = useAppStore()
const demo = computed(() => appStore.demoOverview)
const localCheckin = ref<DemoCheckinState>({ checked: false, date: '', note: '' })
const note = ref('')

const todayKey = computed(() => new Date().toLocaleDateString('zh-CN', { timeZone: 'Asia/Shanghai' }))
const checkedToday = computed(() => Boolean(demo.value?.care_plan.today_checked_in) || (localCheckin.value.checked && localCheckin.value.date === todayKey.value))

onShow(() => {
  ensureSessionForMode()
  localCheckin.value = getStorage<DemoCheckinState>(STORAGE_KEYS.demoCheckin, { checked: false, date: '', note: '' })
})

function checkin() {
  if (checkedToday.value) return
  localCheckin.value = { checked: true, date: todayKey.value, note: note.value.trim() }
  setStorage(STORAGE_KEYS.demoCheckin, localCheckin.value)
  uni.showModal({
    title: '演示打卡成功',
    content: '已记录为演示打卡（仅保存在本机）。蜜豆 +5 为演示数值；真实打卡、连续奖励与积分流水将在第四阶段接入。',
    showCancel: false,
    confirmText: '我知道了'
  })
}

function undoDemoCheckin() {
  localCheckin.value = { checked: false, date: '', note: '' }
  setStorage(STORAGE_KEYS.demoCheckin, localCheckin.value)
  uni.showToast({ title: '已撤销本机演示打卡', icon: 'none' })
}
</script>

<template>
  <HbPage title="每日打卡" :back="true">
    <template v-if="appStore.isDemoMode && demo">
      <view class="hb-notice hb-notice--info">
        演示数据：打卡状态仅保存在本机演示草稿，不会写入正式积分流水。
      </view>

      <view class="checkin-hero">
        <view class="hb-row hb-gap-2">
          <HbTag variant="gold">演示数据</HbTag>
          <text class="hb-muted">第 {{ demo.care_plan.current_day }} / {{ demo.care_plan.total_days }} 天</text>
        </view>
        <text class="checkin-hero__title">{{ demo.care_plan.today_task.title }}</text>
        <text class="checkin-hero__desc">{{ demo.care_plan.today_task.description }}</text>
        <view class="checkin-reward">
          <uni-icons type="medal" size="18" color="#B07A14" />
          <text class="checkin-reward__text">今日打卡可得 +{{ demo.care_plan.today_task.points_reward }} 蜜豆（演示）</text>
        </view>
      </view>

      <HbCard class="hb-mt-4">
        <text class="hb-label">今日感受与备注（选填）</text>
        <textarea v-model="note" class="hb-textarea" maxlength="200" placeholder="例如：今天洗完头感觉发根比较清爽，发尾还有一点干" />
        <view class="checkin-status">
          <uni-icons :type="checkedToday ? 'checkmarkempty' : 'info'" size="17" :color="checkedToday ? '#398F71' : '#8D837C'" />
          <text class="checkin-status__text">{{ checkedToday ? '今日已完成演示打卡' : '今日尚未打卡' }}</text>
        </view>
        <HbButton size="lg" :disabled="checkedToday" @click="checkin">{{ checkedToday ? '今日已打卡（演示）' : '完成今日打卡' }}</HbButton>
        <text v-if="checkedToday" class="hb-link checkin-undo hb-press" @click="undoDemoCheckin">撤销本机演示打卡</text>
      </HbCard>

      <view class="checkin-links">
        <HbButton variant="secondary" size="md" @click="go(ROUTES.calendar)">查看打卡日历</HbButton>
        <HbButton variant="ghost" size="md" @click="go(ROUTES.carePlan)">返回养护计划</HbButton>
      </view>
    </template>

    <template v-else>
      <HbCard class="hb-mt-3">
        <HbEmpty
          title="暂无可打卡的养护计划"
          desc="完成真实检测并生成养护计划后才能打卡。打卡与蜜豆积分系统将在第四阶段接入。"
          action-text="去了解检测流程"
          @action="goTab('detect')"
        />
      </HbCard>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.checkin-hero {
  margin-top: 14px;
  border-radius: 20px;
  padding: 18px 16px;
  background: linear-gradient(150deg, #fff2ec 0%, #fff6e6 100%);
}

.checkin-hero__title {
  display: block;
  margin-top: 10px;
  font-size: 22px;
  font-weight: 700;
  color: var(--hb-text);
  line-height: 1.4;
}

.checkin-hero__desc {
  display: block;
  margin-top: 8px;
  font-size: 13px;
  line-height: 1.7;
  color: var(--hb-text-2);
}

.checkin-reward {
  margin-top: 14px;
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 6px;
  padding: 9px 12px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.7);
}

.checkin-reward__text {
  font-size: 12px;
  color: #7c5206;
  font-weight: 500;
}

.checkin-status {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 6px;
  margin: 14px 0 12px;
}

.checkin-status__text {
  font-size: 13px;
  color: var(--hb-text-2);
}

.checkin-undo {
  display: block;
  text-align: center;
  margin-top: 12px;
}

.checkin-links {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
