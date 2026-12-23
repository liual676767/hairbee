<script setup lang="ts">
import { onMounted, ref } from 'vue'
import AppIcon from '../components/AppIcon.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import LoadingBlock from '../components/LoadingBlock.vue'
import PageHeader from '../components/PageHeader.vue'
import { ucApi } from '../api'
import { errorText } from '../api/http'
import { toast } from '../stores/ui'
import type { FeedbackPayload } from '../types'
import { formatDateTime } from '../utils/format'

const loading = ref(true)
const error = ref('')
const data = ref<FeedbackPayload | null>(null)
const category = ref('suggestion')
const content = ref('')
const contact = ref('')
const submitting = ref(false)
const formError = ref('')

const categoryIcons: Record<string, string> = {
  suggestion: 'sparkle',
  report: 'report',
  checkin: 'check-circle',
  account: 'shield',
  other: 'message',
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await ucApi.feedback()
  } catch (e) {
    error.value = errorText(e)
  } finally {
    loading.value = false
  }
}

async function submit() {
  if (submitting.value) return
  formError.value = ''
  const text = content.value.trim()
  if (text.length < 10) {
    formError.value = '反馈内容至少需要 10 个字，方便我们准确理解你的问题'
    return
  }
  if (text.length > 1000) {
    formError.value = '反馈内容最多 1000 个字'
    return
  }
  if (contact.value.length > 60) {
    formError.value = '联系方式最多 60 个字'
    return
  }
  submitting.value = true
  try {
    const res = await ucApi.createFeedback({ category: category.value, content: text, contact: contact.value.trim() })
    toast(res.message)
    content.value = ''
    contact.value = ''
    await load()
  } catch (e) {
    formError.value = errorText(e)
  } finally {
    submitting.value = false
  }
}

onMounted(load)
</script>

<template>
  <main class="page">
    <PageHeader title="意见反馈" subtitle="你的每一条建议，都会让发小蜜更好用" />

    <div class="body-pad">
      <section class="card">
        <h2 class="block-title">提交新反馈</h2>
        <div class="field">
          <label>反馈类型</label>
          <div class="feedback-cats">
            <button
              v-for="cat in data?.categories || []"
              :key="cat.value"
              type="button"
              class="cat-btn"
              :class="{ active: category === cat.value }"
              :data-testid="`feedback-category-${cat.value}`"
              @click="category = cat.value"
            >
              <AppIcon :name="categoryIcons[cat.value] || 'message'" :size="15" />{{ cat.label }}
            </button>
          </div>
        </div>
        <div class="field" style="margin-top: 13px">
          <label for="feedback-content">反馈内容</label>
          <textarea
            id="feedback-content"
            v-model="content"
            class="textarea"
            maxlength="1000"
            placeholder="请描述你遇到的问题或希望增加的功能（至少 10 个字）…"
            data-testid="feedback-content"
          />
          <span class="form-hint" style="text-align: right">{{ content.trim().length }}/1000</span>
        </div>
        <div class="field" style="margin-top: 4px">
          <label for="feedback-contact">联系方式（选填）</label>
          <input
            id="feedback-contact"
            v-model="contact"
            class="input"
            maxlength="60"
            placeholder="微信号 / 邮箱 / 手机号，方便我们回复你"
            data-testid="feedback-contact"
          />
        </div>
        <p v-if="formError" class="form-error" role="alert" style="margin-top: 11px" data-testid="feedback-error">{{ formError }}</p>
        <button
          type="button"
          class="btn btn-primary btn-lg btn-block"
          style="margin-top: 13px"
          :disabled="submitting"
          data-testid="feedback-submit"
          @click="submit"
        >
          <AppIcon name="message" :size="17" />{{ submitting ? '正在提交…' : '提交反馈' }}
        </button>
        <p class="form-hint" style="margin-top: 10px">提交后会收到一条站内确认通知，处理结果与回复会展示在下方记录中。</p>
      </section>

      <section class="section">
        <div class="section-head"><h2>我的反馈记录</h2><span class="tiny muted">共 {{ data?.total || 0 }} 条</span></div>
        <LoadingBlock v-if="loading" variant="list" :rows="2" />
        <ErrorBlock v-else-if="error" :message="error" @retry="load" />
        <div v-else-if="!data || data.items.length === 0" class="card empty" data-testid="feedback-empty">
          <span class="empty-icon"><AppIcon name="message" :size="26" /></span>
          <h3>还没有提交过反馈</h3>
          <p>使用中遇到任何问题，或希望增加新的功能，都可以在上方告诉我们。</p>
        </div>
        <div v-else class="stack-sm">
          <article v-for="item in data.items" :key="item.id" class="fb-card" :data-testid="`feedback-item-${item.id}`">
            <div class="between" style="align-items: flex-start">
              <div class="row wrap" style="gap: 6px">
                <span class="tag tag-primary">{{ item.category_label }}</span>
                <span class="tag" :class="item.status === 'replied' ? 'tag-success' : item.status === 'open' ? 'tag-warn' : 'tag-muted'">{{ item.status_label }}</span>
              </div>
              <span class="tiny muted">{{ formatDateTime(item.created_at) }}</span>
            </div>
            <p class="fb-content">{{ item.content }}</p>
            <div v-if="item.contact" class="tiny muted">联系方式：{{ item.contact }}</div>
            <div v-if="item.reply" class="fb-reply">
              <div class="row" style="gap: 5px; margin-bottom: 3px">
                <AppIcon name="message" :size="14" />
                <strong style="font-size: 12px">发小蜜回复</strong>
                <span class="tiny" style="opacity: 0.72">{{ formatDateTime(item.replied_at) }}</span>
              </div>
              <p>{{ item.reply }}</p>
            </div>
            <div v-else class="fb-wait">
              <AppIcon name="clock" :size="14" />已收到，我们会尽快处理并在这里回复你
            </div>
          </article>
        </div>
      </section>
    </div>
  </main>
</template>

<style scoped>
.block-title {
  font-size: 15px;
  font-weight: 700;
  margin-bottom: 12px;
}

.feedback-cats {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
}

.cat-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 7px 11px;
  border-radius: 999px;
  border: 1px solid var(--line-strong);
  background: var(--surface);
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-2);
}

.cat-btn.active {
  border-color: transparent;
  background: #3b2a21;
  color: #fff7ea;
  box-shadow: 0 5px 12px rgba(59, 42, 33, 0.2);
}

.fb-card {
  padding: 14px;
  border-radius: 20px;
  background: var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.85);
  box-shadow: var(--shadow-sm);
}

.fb-content {
  margin: 9px 0 6px;
  font-size: 13.5px;
  line-height: 1.7;
  color: var(--ink);
  white-space: pre-wrap;
  word-break: break-word;
}

.fb-reply {
  margin-top: 10px;
  padding: 10px 11px;
  border-radius: 14px;
  background: #edf5e9;
  border: 1px solid rgba(128, 167, 120, 0.24);
  color: #466a4d;
}

.fb-reply p {
  font-size: 12.5px;
  line-height: 1.68;
}

.fb-wait {
  display: flex;
  align-items: center;
  gap: 5px;
  margin-top: 10px;
  padding: 8px 10px;
  border-radius: 12px;
  background: var(--surface-2);
  font-size: 11.5px;
  color: var(--muted);
}
</style>
