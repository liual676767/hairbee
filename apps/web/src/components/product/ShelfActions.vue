<script setup lang="ts">
import { ref } from "vue";
import { Heart, Plus, Check } from "lucide-vue-next";
import { api } from "@/services";
import { store } from "@/store";
import { toast } from "@/composables/useToast";
import { selected, toggle } from "./shelf";
import type { ProductWithFit } from "@/types";
const props = defineProps<{ item: ProductWithFit }>();
const busy = ref(false),
  fav = ref(props.item.favorite);
async function save() {
  busy.value = true;
  try {
    const result = await api.toggleFavorite(props.item.product.id);
    store.favorites = result.favorites;
    fav.value = result.favorite;
    toast(fav.value ? "已收藏，可在个人中心查看" : "已取消收藏", "success");
  } catch {
    toast("收藏更新失败，请重试", "warn");
  } finally {
    busy.value = false;
  }
}
</script>
<template>
  <div class="actions">
    <button :disabled="busy" :aria-pressed="fav" @click="save">
      <Heart :size="17" :fill="fav ? 'currentColor' : 'none'" />{{
        busy ? "保存中" : fav ? "已收藏" : "收藏"
      }}
    </button>
    <button
      :aria-pressed="selected.includes(item.product.id)"
      @click="toggle(item.product.id)"
    >
      <component
        :is="selected.includes(item.product.id) ? Check : Plus"
        :size="17"
      />{{ selected.includes(item.product.id) ? "移出对比" : "加入对比" }}
    </button>
  </div>
</template>
<style scoped>
.actions {
  display: flex;
  border-block: 1px solid var(--bee-rule);
  margin-top: auto;
}
button {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  flex: 1;
  min-height: 48px;
  font-size: 14px;
}
button:hover,
button[aria-pressed="true"] {
  background: var(--bee-sand);
  color: var(--bee-bronze);
}
[aria-pressed="true"] svg {
  animation: pop 0.36s var(--bee-ease);
}
@keyframes pop {
  50% {
    transform: scale(1.35);
  }
}
</style>
