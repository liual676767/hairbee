<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import AppIcon from '../components/AppIcon.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import LoadingBlock from '../components/LoadingBlock.vue'
import PageHeader from '../components/PageHeader.vue'
import UnconfiguredModal from '../components/UnconfiguredModal.vue'
import { ucApi } from '../api'
import { errorText } from '../api/http'
import { toast } from '../stores/ui'
import type { CouponsPayload, IntegrationStatus } from '../types'
import { formatDateCN, formatYuan } from '../utils/format'

const loading = ref(true)
const error = ref('')
const data = ref<CouponsPayload | null>(null)
const tab = ref<'mine' | 'center'>('mine')
const claimingCode = ref('')
const paymentOpen = ref(false)
const paymentStatus = ref<IntegrationStatus | null>(null)

const usable = computed(() => data.value?.usable_count || 0)

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await ucApi.coupons()
    paymentStatus.value = data.value.payment
  } catch (e) {
    error.value = errorText(e)
  } finally {
    loading.value = false
  }
}

function openPayment() {
  paymentStatus.value = data.value?.payment || paymentStatus.value
  paymentOpen.value = true
}

async function claim(templateId: string, code: string) {
  if (claimingCode.value) return
  claimingCode.value = code
  try {
    const res = await ucApi.claimCoupon(templateId)
    toast(res.message)
    await load()
  } catch (e) {
    toast(errorText(e), 'error')
    await load()
  } finally {
    claimingCode.value = ''
  }
}

onMounted(load)
</script>

<template>
  <main class="page">
    <PageHeader title="优惠券" :subtitle="data ? `卡包里有 ${usable} 张可用优惠券` : '我的优惠券与领券中心'" />

    <div class="body-pad">
      <LoadingBlock v-if="loading" :rows="3" />
      <ErrorBlock v-else-if="error || !data" :message="error || '加载失败'" @retry="load" />
      <template v-else>
        <button type="button" class="payment-banner" data-testid="coupon-payment-banner" @click="openPayment">
          <span class="icon-tile grey" style="width: 36px; height: 36px; border-radius: 12px"><AppIcon name="wifi" :size="18" /></span>
          <span class="grow" style="text-align: left">
            <span class="row" style="gap: 6px">
              <strong style="font-size: 13px">支付服务未配置</strong>
              <span class="tag tag-unconfigured">未接入</span>
            </span>
            <span class="tiny muted" style="display: block; margin-top: 1px">优惠券可正常领取与查看，下单核销需等支付服务接入</span>
          </span>
          <AppIcon name="chevron-right" :size="16" class="muted" />
        </button>

        <div class="pill-tabs" style="margin-top: 14px">
          <button type="button" :class="{ active: tab === 'mine' }" data-testid="coupon-tab-mine" @click="tab = 'mine'">
            我的卡包（{{ data.my_coupons.length }}）
          </button>
          <button type="button" :class="{ active: tab === 'center' }" data-testid="coupon-tab-center" @click="tab = 'center'">
            领券中心
          </button>
        </div>

        <template v-if="tab === 'mine'">
          <div v-if="data.my_coupons.length === 0" class="card empty" style="margin-top: 14px" data-testid="coupon-empty">
            <span class="empty-icon"><AppIcon name="ticket" :size="26" /></span>
            <h3>卡包还是空的</h3>
            <p>去领券中心看看，领取后的优惠券会实时出现在这里。</p>
            <button type="button" class="btn btn-primary btn-sm" style="margin-top: 6px" @click="tab = 'center'">去领券</button>
          </div>
          <div v-else class="stack" style="margin-top: 14px">
            <article
              v-for="coupon in data.my_coupons"
              :key="coupon.id"
              class="coupon-card"
              :class="{ disabled: coupon.status !== 'unused' }"
              :data-testid="`coupon-card-${coupon.id}`"
            >
              <div class="coupon-value">
                <div class="value-line">
                  <span class="yen">¥</span>
                  <span class="value-num num">{{ formatYuan(coupon.amount_cents) }}</span>
                </div>
                <span class="value-cond">{{ coupon.min_spend_cents > 0 ? `满 ${formatYuan(coupon.min_spend_cents)} 元可用` : '无门槛使用' }}</span>
              </div>
              <div class="coupon-body">
                <div class="between" style="align-items: flex-start; gap: 6px">
                  <h3>{{ coupon.title }}</h3>
                  <span class="tag" :class="coupon.status === 'unused' ? 'tag-success' : 'tag-muted'">{{ coupon.status_label }}</span>
                </div>
                <p class="tiny muted" style="margin-top: 3px">{{ coupon.description }}</p>
                <div class="between" style="margin-top: 8px">
                  <span class="tiny muted">有效期至 {{ formatDateCN(coupon.expires_at, false) }}</span>
                  <button
                    v-if="coupon.status === 'unused'"
                    type="button"
                    class="btn btn-primary btn-xs"
                    :data-testid="`coupon-use-${coupon.id}`"
                    @click="openPayment"
                  >
                    去使用
                  </button>
                  <span v-else class="tiny muted">{{ coupon.status === 'used' ? '已核销' : '已失效' }}</span>
                </div>
              </div>
            </article>
          </div>
        </template>

        <template v-else>
          <div class="stack" style="margin-top: 14px">
            <article v-for="template in data.available_templates" :key="template.id" class="coupon-card center-card" :data-testid="`coupon-template-${template.code}`">
              <div class="coupon-value">
                <div class="value-line">
                  <span class="yen">¥</span>
                  <span class="value-num num">{{ formatYuan(template.amount_cents) }}</span>
                </div>
                <span class="value-cond">{{ template.min_spend_cents > 0 ? `满 ${formatYuan(template.min_spend_cents)} 元可用` : '无门槛使用' }}</span>
              </div>
              <div class="coupon-body">
                <h3>{{ template.title }}</h3>
                <p class="tiny muted" style="margin-top: 3px; line-height: 1.55">{{ template.description }}</p>
                <div class="between" style="margin-top: 8px">
                  <span class="tiny muted">领取后 {{ template.valid_days }} 天内有效 · 剩余 {{ template.stock }} 张</span>
                  <button
                    type="button"
                    class="btn btn-xs"
                    :class="template.can_claim ? 'btn-dark' : 'btn-soft'"
                    :disabled="!template.can_claim || claimingCode === template.code"
                    :data-testid="`coupon-claim-${template.code}`"
                    @click="claim(template.id, template.code)"
                  >
                    {{ claimingCode === template.code ? '领取中…' : template.status_label }}
                  </button>
                </div>
              </div>
            </article>
          </div>
        </template>

        <p class="form-hint" style="margin-top: 14px; padding: 0 4px">
          优惠券领取后立即写入你的卡包并扣减库存；同一种优惠券每个账号仅可领取一张。当前支付服务尚未接入，暂不支持下单与核销。
        </p>
      </template>
    </div>

    <UnconfiguredModal v-model="paymentOpen" :status="paymentStatus" />
  </main>
</template>

<style scoped>
.payment-banner {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 12px;
  border-radius: 19px;
  background: repeating-linear-gradient(-45deg, #fbf6ee, #fbf6ee 10px, #f7f1e7 10px, #f7f1e7 20px);
  border: 1px dashed rgba(122, 95, 68, 0.32);
}

.coupon-card {
  position: relative;
  display: flex;
  overflow: hidden;
  border-radius: 22px;
  background: var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.85);
  box-shadow: var(--shadow-sm);
}

.coupon-card.disabled {
  opacity: 0.72;
}

.coupon-value {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  width: 106px;
  flex-shrink: 0;
  padding: 15px 6px;
  color: #7f4f17;
  background: linear-gradient(160deg, #fbe7c2, #f4cf8c);
}

.coupon-card.center-card .coupon-value {
  background: linear-gradient(160deg, #fce4c0, #f3c77e);
}

.coupon-value::after {
  content: '';
  position: absolute;
  right: -7px;
  top: 0;
  bottom: 0;
  width: 14px;
  background: radial-gradient(circle at center, transparent 5px, transparent 5px);
  background-size: 14px 14px;
}

.value-line {
  display: flex;
  align-items: baseline;
  gap: 1px;
  line-height: 1;
}

.yen {
  font-size: 13px;
  font-weight: 700;
}

.value-num {
  font-size: 31px;
  font-weight: 700;
  line-height: 1;
}

.value-cond {
  margin-top: 7px;
  font-size: 10px;
  opacity: 0.82;
  text-align: center;
}

.coupon-body {
  flex: 1;
  min-width: 0;
  padding: 12px 13px;
}

.coupon-body h3 {
  font-size: 14.5px;
  font-weight: 700;
  line-height: 1.35;
}
</style>
