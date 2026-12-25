<script setup lang="ts">
import { useRouter } from "vue-router";
import { ChevronRight } from "lucide-vue-next";

const props = withDefaults(
  defineProps<{
    eyebrow?: string;
    title: string;
    sub?: string;
    /** 契约 §2.3：右侧文字 */
    actionText?: string;
    /** 契约 §2.3：右侧跳转（有值时渲染 RouterLink），保留 actionText 以兼容既有调用 */
    actionTo?: string;
    action?: string;
  }>(),
  { eyebrow: "", sub: "", actionText: "", actionTo: "", action: "" },
);
const emit = defineEmits<{ (e: "action"): void }>();

const router = useRouter();
const label = () => props.actionText || props.action || "";

const onAction = () => {
  if (props.actionTo) router.push(props.actionTo);
  emit("action");
};
</script>

<template>
  <div class="sec-head">
    <div class="sec-head__main">
      <span v-if="eyebrow" class="eyebrow sec-head__eyebrow">{{ eyebrow }}</span>
      <h2 class="sec-head__title">{{ title }}</h2>
      <p v-if="sub" class="sec-head__sub">{{ sub }}</p>
    </div>
    <RouterLink v-if="actionTo && label()" :to="actionTo" class="sec-head__action">
      {{ label() }}
      <ChevronRight :size="14" :stroke-width="2" />
    </RouterLink>
    <button v-else-if="label()" type="button" class="sec-head__action" @click="onAction">
      {{ label() }}
      <ChevronRight :size="14" :stroke-width="2" />
    </button>
    <slot name="right" />
  </div>
</template>

<style scoped>
.sec-head__eyebrow {
  margin-bottom: 6px;
}
</style>
