<script setup lang="ts">
import SheetModal from "../SheetModal.vue";
import BeeAction from "./BeeAction.vue";
const open = defineModel<boolean>({ required: true });
defineProps<{
  title: string;
  message: string;
  confirmText?: string;
  cancelText?: string;
}>();
const emit = defineEmits<{ confirm: []; cancel: [] }>();
function finish(ok: boolean) {
  open.value = false;
  if (ok) emit("confirm");
  else emit("cancel");
}
</script>
<template>
  <SheetModal
    :model-value="open"
    :title="title"
    @update:model-value="finish(false)"
  >
    <p>{{ message }}</p>
    <template #footer
      ><div class="choices">
        <BeeAction type="button" secondary @click="finish(false)">{{
          cancelText || "取消"
        }}</BeeAction>
        <BeeAction type="button" @click="finish(true)">{{
          confirmText || "确认"
        }}</BeeAction>
      </div></template
    >
  </SheetModal>
</template>
<style scoped>
.choices {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  flex-wrap: wrap;
}
</style>
