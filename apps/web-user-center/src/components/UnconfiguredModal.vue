<script setup lang="ts">
import type { IntegrationStatus } from '../types'
import AppIcon from './AppIcon.vue'
import AppModal from './AppModal.vue'

defineProps<{ modelValue: boolean; status: IntegrationStatus | null }>()
const emit = defineEmits<{ (e: 'update:modelValue', value: boolean): void }>()
</script>

<template>
  <AppModal
    :model-value="modelValue"
    :title="status ? `${status.name}未配置` : '服务未配置'"
    subtitle="以下状态来自服务端实时返回"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div v-if="status" class="unconfigured-box" data-testid="unconfigured-box">
      <span class="icon-tile grey"><AppIcon name="wifi" :size="20" /></span>
      <div class="grow">
        <div class="row" style="gap: 6px; margin-bottom: 2px">
          <h4>{{ status.name }}</h4>
          <span class="tag tag-unconfigured">未配置</span>
        </div>
        <p>{{ status.message }}</p>
        <div class="row wrap" style="margin-top: 8px; gap: 6px">
          <span class="tag tag-muted">configured: {{ status.configured }}</span>
          <span class="tag tag-muted">status: {{ status.status }}</span>
          <span class="tag tag-muted">{{ status.code }}</span>
        </div>
      </div>
    </div>
    <p class="form-hint" style="margin-top: 12px">
      该服务尚未接入真实提供方，当前操作不会伪造成功结果，也不会产生扣款或奖励。接入后此处会自动展示真实状态。
    </p>
    <template #footer>
      <button type="button" class="btn btn-dark btn-block" @click="emit('update:modelValue', false)">我知道了</button>
    </template>
  </AppModal>
</template>
