<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import HbModeBanner from '@/components/HbModeBanner.vue'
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
const checkedToday = computed(
  () => Boolean(demo.value?.care_plan.today_checked_in) || (localCheckin.value.checked && localCheckin.value.date === todayKey.value)
)

onShow(() => {
  ensureSessionForMode()
  localCheckin.value = getStorage<DemoCheckinState>(STORAGE_KEYS.demoCheckin, { checked: false, date: '', note: '' })
})

function checkin() {
  if (checkedToday.value) return
  localCheckin.value = { checked: true, date: todayKey.value, note: note.value.trim() }
  setStorage(STORAGE_KEYS.demoCheckin, localCheckin.value)
  uni.showToast({ title: '演示打卡已记录（本机）', icon: 'none' })
}

function undoDemoCheckin() {
  localCheckin.value = { checked: false, date: '', note: '' }
  setStorage(STORAGE_KEYS.demoCheckin, localCheckin.value)
  uni.showToast({ title: '已撤销本机演示打卡', icon: 'none' })
}

const milestones = [7, 14, 21]
</script>

<template>
  <HbPage title="每日打卡" :back="true">
    <template v-if="appStore.isDemoMode && demo">
      <HbModeBanner text="演示数据 · 打卡只保存在本机草稿，不写入正式积分流水" />

      <view class="ck-hero">
        <view class="hb-row hb-gap-2">
          <HbTag variant="gold">演示数据</HbTag>
          <text class="ck-hero__day">第 {{ demo.care_plan.current_day }} / {{ demo.care_plan.total_days }} 天</text>
        </view>
        <text class="ck-hero__title">{{ demo.care_plan.today_task.title }}</text>
        <text class="ck-hero__desc">{{ demo.care_plan.today_task.description }}</text>

        <view class="ck-reward">
          <uni-icons type="medal" size="16" color="#9A681C" />
          <text class="ck-reward__text">今日打卡 +{{ demo.care_plan.today_task.points_reward }} 蜜豆（演示）</text>
        </view>

        <view class="ck-track">
          <view v-for="day in 21" :key="day" class="ck-cell" :class="{ 'ck-cell--done': day <= demo.care_plan.completed_days, 'ck-cell--flag': milestones.includes(day) }" />
        </view>
      </view>

      <HbCard class="hb-mt-4">
        <text class="ck-label">今日感受与备注（选填）</text>
        <textarea v-model="note" class="hb-textarea" maxlength="200" placeholder="例如：今天洗完头感觉发根比较清爽，发尾还有一点干" />

        <view class="ck-status" :class="{ 'ck-status--done': checkedToday }">
          <uni-icons :type="checkedToday ? 'checkmarkempty' : 'info'" size="15" :color="checkedToday ? '#398F71' : '#8D837C'" />
          <text class="ck-status__text">{{ checkedToday ? '今日已完成演示打卡' : '今日尚未打卡' }}</text>
        </view>

        <!-- 状态差异：未打卡 = primary；已打卡 = soft + 禁用 -->
        <HbButton
          v-if="!checkedToday"
          variant="primary"
          size="lg"
          icon="checkmarkempty"
          @click="checkin"
        >
          完成今日打卡
        </HbButton>
        <HbButton v-else variant="soft" size="lg" icon="checkmarkempty" disabled>今日已打卡</HbButton>
        <text v-if="checkedToday" class="ck-undo" @click="undoDemoCheckin">撤销本机演示打卡</text>
      </HbCard>

      <view class="ck-links">
        <HbButton variant="secondary" size="md" @click="go(ROUTES.calendar)">查看打卡日历</HbButton>
        <HbButton variant="ghost" size="md" @click="go(ROUTES.carePlan)">返回养护计划</HbButton>
      </view>
    </template>

    <template v-else>
      <HbCard class="hb-mt-3">
        <HbEmpty
          title="暂无可打卡的养护计划"
          desc="完成真实检测并生成养护计划后才能打卡。打卡与蜜豆积分系统尚未接入真实账户。"
          action-text="去了解检测流程"
          @action="goTab('detect')"
        />
      </HbCard>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>


.ck-hero {
  margin-top: 12px;
  border-radius: var(--hb-radius-lg);
  padding: 18px 16px;
  background: var(--hb-gradient-warm);
}

.ck-hero__day {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-2);
}

.ck-hero__title {
  display: block;
  margin-top: 10px;
  font-size: var(--hb-font-xl);
  font-weight: 700;
  color: var(--hb-text);
  line-height: 1.4;
}

.ck-hero__desc {
  display: block;
  margin-top: 6px;
  font-size: var(--hb-font-sm);
  line-height: 1.7;
  color: var(--hb-text-2);
}

.ck-reward {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 6px;
  margin-top: 12px;
  padding: 8px 11px;
  border-radius: var(--hb-radius-md);
  background: rgba(255, 255, 255, 0.75);
}

.ck-reward__text {
  font-size: var(--hb-font-xs);
  font-weight: 500;
  color: var(--hb-warning-ink);
}

.ck-track {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 14px;
}

.ck-cell {
  width: calc((100% - 60px) / 21);
  min-width: 8px;
  height: 8px;
  border-radius: 2px;
  background: rgba(255, 255, 255, 0.8);
}

.ck-cell--done {
  background: var(--hb-primary);
}

.ck-cell--flag {
  background: var(--hb-accent);
}

.ck-label {
  display: block;
  font-size: var(--hb-font-xs);
  font-weight: 600;
  color: var(--hb-text-2);
  margin-bottom: 6px;
}

.ck-status {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 6px;
  margin: 14px 0 12px;
  padding: 8px 11px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-neutral-soft);
}

.ck-status--done {
  background: rgba(57, 143, 113, 0.08);
}

.ck-status__text {
  font-size: var(--hb-font-sm);
  color: var(--hb-text-2);
}

.ck-status--done .ck-status__text {
  color: var(--hb-success);
  font-weight: 600;
}

.ck-undo {
  display: block;
  text-align: center;
  margin-top: 12px;
  font-size: var(--hb-font-sm);
  color: var(--hb-primary-dark);
}

.ck-links {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
