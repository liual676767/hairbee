<script setup lang="ts">
import { onMounted, ref } from 'vue'
import AppIcon from '../components/AppIcon.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import LoadingBlock from '../components/LoadingBlock.vue'
import PageHeader from '../components/PageHeader.vue'
import UnconfiguredModal from '../components/UnconfiguredModal.vue'
import { ucApi } from '../api'
import { ApiError, errorText } from '../api/http'
import { toast } from '../stores/ui'
import type { IntegrationStatus, MembershipPayload } from '../types'
import { formatDateCN, formatYuan } from '../utils/format'

const loading = ref(true)
const error = ref('')
const data = ref<MembershipPayload | null>(null)
const subscribing = ref('')
const paymentOpen = ref(false)
const paymentStatus = ref<IntegrationStatus | null>(null)

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await ucApi.membership()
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

async function subscribe(planCode: string) {
  if (subscribing.value) return
  subscribing.value = planCode
  try {
    const res = await ucApi.subscribeMembership(planCode)
    toast(res.message || '会员方案已开通')
    await load()
  } catch (e) {
    if (e instanceof ApiError && e.code === 'PAYMENT_NOT_CONFIGURED') {
      paymentStatus.value = data.value?.payment || paymentStatus.value
      paymentOpen.value = true
    } else {
      toast(errorText(e), 'error')
    }
  } finally {
    subscribing.value = ''
  }
}

onMounted(load)
</script>

<template>
  <main class="page">
    <PageHeader title="会员权益" subtitle="了解当前方案与可升级的养护会员权益" />

    <div class="body-pad">
      <LoadingBlock v-if="loading" :rows="3" />
      <ErrorBlock v-else-if="error || !data" :message="error || '加载失败'" @retry="load" />
      <template v-else>
        <section class="member-hero" :class="{ free: !data.current.active }" data-testid="membership-current">
          <div class="between" style="align-items: flex-start">
            <div>
              <div class="hero-kicker">
                <AppIcon name="crown" :size="15" />
                {{ data.current.active ? '当前会员方案' : '当前方案' }}
              </div>
              <h1 class="member-name display-title">{{ data.current.plan_name }}</h1>
              <div v-if="data.current.active" class="member-expire" data-testid="membership-expire">
                有效期至 {{ formatDateCN(data.current.expires_at) }} · 剩余 {{ data.current.days_remaining }} 天
              </div>
              <div v-else class="member-expire">免费享受基础发质记录、21 天计划与每日打卡</div>
            </div>
            <span class="active-tag" :class="{ free: !data.current.active }" data-testid="membership-status">
              {{ data.current.active ? '生效中' : '免费版' }}
            </span>
          </div>
          <div v-if="data.current.active" class="member-foot">
            <span>自动续费：{{ data.current.auto_renew ? '已开启' : '未开启' }}</span>
            <span v-if="data.current.source === 'seed_demo'">演示账号预置权益</span>
          </div>
        </section>

        <button type="button" class="payment-banner" style="margin-top: 14px" data-testid="membership-payment-banner" @click="openPayment">
          <span class="icon-tile grey" style="width: 36px; height: 36px; border-radius: 12px"><AppIcon name="wifi" :size="18" /></span>
          <span class="grow" style="text-align: left">
            <span class="row" style="gap: 6px">
              <strong style="font-size: 13px">支付服务未配置</strong>
              <span class="tag tag-unconfigured">未接入</span>
            </span>
            <span class="tiny muted" style="display: block; margin-top: 1px">会员方案可查看，购买与续费需等支付服务接入后开放</span>
          </span>
          <AppIcon name="chevron-right" :size="16" class="muted" />
        </button>

        <section class="section">
          <div class="section-head"><h2>会员方案</h2><span class="tiny muted">价格单位：人民币</span></div>
          <div class="stack">
            <article
              v-for="plan in data.plans"
              :key="plan.code"
              class="plan-card"
              :class="{ current: plan.is_current, featured: plan.code === 'plus' }"
              :data-testid="`plan-card-${plan.code}`"
            >
              <div class="between" style="align-items: flex-start">
                <div>
                  <div class="row wrap" style="gap: 6px">
                    <h3 class="plan-name">{{ plan.name }}</h3>
                    <span v-if="plan.badge" class="tag" :class="plan.code === 'plus' ? 'tag-primary' : 'tag-purple'">{{ plan.badge }}</span>
                    <span v-if="plan.is_current" class="tag tag-success">当前方案</span>
                  </div>
                  <div class="plan-price-row">
                    <template v-if="plan.is_free">
                      <span class="price-main num">¥0</span>
                      <span class="price-unit">永久免费</span>
                    </template>
                    <template v-else>
                      <span class="price-main num">¥{{ formatYuan(plan.price_cents) }}</span>
                      <span class="price-unit">/ {{ plan.duration_days }} 天</span>
                      <span v-if="plan.original_price_cents > plan.price_cents" class="price-origin num">¥{{ formatYuan(plan.original_price_cents) }}</span>
                    </template>
                  </div>
                </div>
                <span class="plan-symbol" :class="plan.code">
                  <AppIcon :name="plan.code === 'free' ? 'sprout' : plan.code === 'plus' ? 'honey' : 'crown'" :size="22" />
                </span>
              </div>
              <ul class="benefit-list">
                <li v-for="benefit in plan.benefits" :key="benefit">
                  <AppIcon name="check" :size="14" :stroke="2.2" />
                  <span>{{ benefit }}</span>
                </li>
              </ul>
              <button
                type="button"
                class="btn btn-block"
                :class="plan.is_current || plan.is_free ? 'btn-soft' : plan.code === 'plus' ? 'btn-primary' : 'btn-dark'"
                :disabled="plan.is_current || plan.is_free || subscribing !== ''"
                :data-testid="`plan-subscribe-${plan.code}`"
                @click="subscribe(plan.code)"
              >
                <template v-if="plan.is_current">当前正在使用</template>
                <template v-else-if="plan.is_free">免费基础方案</template>
                <template v-else>{{ subscribing === plan.code ? '正在发起支付…' : data.current.active ? `升级 / 续费 ${plan.name}` : `开通${plan.name}` }}</template>
              </button>
            </article>
          </div>
        </section>

        <section class="unconfigured-box" style="margin-top: 14px">
          <span class="icon-tile grey"><AppIcon name="info" :size="19" /></span>
          <div>
            <h4>关于会员购买</h4>
            <p>当前未接入任何支付渠道，点击「开通」或「升级 / 续费」会请求服务端并明确返回「支付服务未配置」，不会跳转收款页、不会扣款、不会变更你的会员状态。</p>
          </div>
        </section>

        <p class="form-hint" style="margin-top: 12px; padding: 0 4px">
          演示账号的「养护会员」为初始演示数据；新注册账号默认为免费用户。会员权益与方案内容实时读取自数据库。
        </p>
      </template>
    </div>

    <UnconfiguredModal v-model="paymentOpen" :status="paymentStatus" />
  </main>
</template>

<style scoped>
.member-hero {
  padding: 18px 16px 15px;
  border-radius: 26px;
  background:
    radial-gradient(circle at 92% 6%, rgba(245, 190, 100, 0.5), transparent 42%),
    linear-gradient(148deg, #35251d, #5a3a26);
  color: #fff4e3;
  box-shadow: var(--shadow-md);
}

.member-hero.free {
  background:
    radial-gradient(circle at 92% 6%, rgba(240, 187, 102, 0.24), transparent 46%),
    linear-gradient(148deg, #fffaf2, #fdf2e2);
  color: var(--ink);
  border: 1px solid rgba(222, 175, 103, 0.3);
}

.hero-kicker {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11.5px;
  color: rgba(255, 232, 200, 0.74);
}

.member-hero.free .hero-kicker {
  color: var(--primary-deep);
}

.member-name {
  margin-top: 5px;
  font-size: 25px;
  font-weight: 700;
  line-height: 1.3;
}

.member-expire {
  margin-top: 7px;
  font-size: 11.5px;
  color: rgba(255, 236, 209, 0.7);
}

.member-hero.free .member-expire {
  color: var(--muted);
}

.active-tag {
  flex-shrink: 0;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 700;
  background: linear-gradient(135deg, #ffe1a6, #f1b552);
  color: #654012;
}

.active-tag.free {
  background: #f3e8d8;
  color: #8a6a49;
}

.member-foot {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 6px;
  margin-top: 14px;
  padding-top: 11px;
  border-top: 1px dashed rgba(255, 231, 195, 0.22);
  font-size: 11px;
  color: rgba(255, 235, 206, 0.68);
}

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

.plan-card {
  padding: 16px;
  border-radius: 24px;
  background: var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.85);
  box-shadow: var(--shadow-sm);
}

.plan-card.featured {
  background:
    radial-gradient(circle at 100% 0%, rgba(244, 189, 103, 0.24), transparent 44%),
    var(--surface);
  border-color: rgba(220, 171, 97, 0.4);
}

.plan-card.current {
  box-shadow: 0 0 0 1.5px rgba(212, 147, 47, 0.55), var(--shadow-sm);
}

.plan-name {
  font-size: 17px;
  font-weight: 700;
  line-height: 1.35;
}

.plan-price-row {
  display: flex;
  align-items: baseline;
  gap: 5px;
  margin-top: 7px;
}

.price-main {
  font-size: 28px;
  font-weight: 700;
  line-height: 1.1;
  color: var(--ink);
}

.price-unit {
  font-size: 11.5px;
  color: var(--muted);
}

.price-origin {
  font-size: 12px;
  color: #b3a193;
  text-decoration: line-through;
}

.plan-symbol {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  flex-shrink: 0;
  border-radius: 15px;
  background: #f3ede5;
  color: #887668;
}

.plan-symbol.plus {
  background: linear-gradient(140deg, #ffe3ad, #f1b95d);
  color: #84531a;
}

.plan-symbol.pro {
  background: linear-gradient(140deg, #eee2f2, #d5b9e0);
  color: #6b4d7a;
}

.benefit-list {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin: 13px 0 14px;
}

.benefit-list li {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  font-size: 12.5px;
  line-height: 1.55;
  color: var(--ink-2);
}

.benefit-list .app-icon {
  margin-top: 2px;
  color: var(--success);
}
</style>
