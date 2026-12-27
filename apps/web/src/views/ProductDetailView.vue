<script setup lang="ts">
import { computed, onMounted, ref, onBeforeUnmount } from "vue";
import { useRoute } from "vue-router";
import { api } from "@/services";
import type { ProductDetailResult } from "@/services/types";
import { toast } from "@/composables/useToast";
import ShelfPhoto from "@/components/product/ShelfPhoto.vue";
import ShelfActions from "@/components/product/ShelfActions.vue";
import ShelfCompare from "@/components/product/ShelfCompare.vue";
import BeeAction from "@/components/atelier/BeeAction.vue";
import {
  money,
  source,
  cost,
  labels,
  score,
  f,
  hits,
  scent,
  demo,
  lite,
} from "@/components/product/shelf";
const id = String(useRoute().params.id);
const detail = ref<ProductDetailResult>(),
  p = computed(() => detail.value?.product);
const loading = ref(true);
let alive = true;
async function load() {
  loading.value = true;
  try {
    const result = await api.getProduct(id);
    if (alive) detail.value = result;
  } catch {
    detail.value = undefined;
  } finally {
    loading.value = false;
  }
}
onMounted(load);
onBeforeUnmount(() => (alive = false));
async function share() {
  try {
    await navigator.clipboard.writeText(location.href);
    toast("商品链接已复制", "success");
  } catch {
    toast("请复制地址栏链接");
  }
}
const link = computed(() => {
  const url = (p.value as { purchaseUrl?: string } | undefined)?.purchaseUrl;
  return !demo && url && /^https:\/\//i.test(url) ? url : "";
});
</script>
<template>
  <main class="atelier folio" :class="{ lite }">
    <nav>
      <RouterLink to="/products">← 洗护精选</RouterLink
      ><button @click="share">复制链接</button><ShelfCompare />
    </nav>
    <div v-if="loading" class="state">正在读取配方档案…</div>
    <div v-else-if="!detail || !p" class="state">
      商品暂时无法查看，可能已下架。 <button @click="load">重试</button>
    </div>
    <template v-else>
      <section class="spread">
        <div class="visual">
          <ShelfPhoto :p="p" gallery />
          <p>{{ source }}</p>
        </div>
        <div class="story">
          <small>{{ p.brand }}　/　{{ p.brandEn }}</small>
          <h1>{{ p.name }}</h1>
          <p>{{ p.series }} · {{ p.descriptor }}</p>
          <div>
            <em>{{ money(p) }}</em
            >　{{ p.capacity }}　·　{{ cost(p) }} / 100 ml
          </div>
          <p>价格来源　{{ source }}，未提供采价日期</p>
          <ShelfActions :item="detail" />
          <h2>{{ demo ? "问卷匹配（无报告时使用示例）" : "匿名推荐分" }}　{{ score(detail) }}</h2>
          <p>{{ labels(p) }}　·　香味 {{ scent(p) }}</p>
          <p v-for="r in detail.reasons" :key="r">{{ r }}</p>
          <p v-if="!detail.reasons.length">暂无个人匹配理由</p>
          <aside>
            <b>选用前留意</b>
            <p>{{ p.caution || "暂无注意事项资料" }}</p>
            <p v-if="f.avoid">
              避用词核对　{{
                hits(p, f.avoid, true).join("、") ||
                "已列资料未命中，仍需核对包装"
              }}
            </p>
          </aside>
          <h2>配方档案</h2>
          <p>以下为商品库提供的全部成分条目，未提供完整配方表。</p>
          <div v-for="a in p.ingredients" :key="a.name">
            <b>{{ a.name }}</b
            >　{{ a.inci }}
            <p>{{ a.benefit }}</p>
          </div>
          <p v-if="!p.ingredients.length">成分待补充</p>
          <details v-if="p.usage.length">
            <summary>使用方法</summary>
            <p v-for="(u, i) in p.usage" :key="i">{{ i + 1 }}. {{ u }}</p>
          </details>
          <details v-if="p.reviews.length">
            <summary>
              {{ demo ? "演示评价" : "商品评价" }} · {{ p.reviews.length }}
            </summary>
            <div v-for="r in p.reviews" :key="r.id">
              {{ r.author }}　{{ r.rating }} / 5　{{ r.date }}
              <p>{{ r.content }}</p>
            </div>
          </details>
          <details>
            <summary>购买说明</summary>
            <a
              v-if="link"
              :href="link"
              target="_blank"
              rel="noopener noreferrer"
              >前往购买 ↗</a
            >
            <p v-else>未接入购买链接，当前仅供比较。</p>
            <p v-if="p.commercial">商品带有商业标记，页面沿用推荐接口排序。</p>
          </details>
          <div class="links">
            <BeeAction to="/advisor">咨询小蜜</BeeAction
            ><RouterLink to="/ingredients">查看成分百科 →</RouterLink>
          </div>
        </div>
      </section>
      <h2>同类替代</h2>
      <section class="related">
        <RouterLink
          v-for="other in detail.related"
          :key="other.id"
          :to="'/product/' + other.id"
          ><ShelfPhoto :p="other" />
          <h3>{{ other.name }}</h3>
          <p>{{ other.brand }} · {{ money(other) }}</p></RouterLink
        >
        <p v-if="!detail.related.length">暂无同类推荐</p>
      </section>
    </template>
  </main>
</template>
<style scoped src="../components/product/shelf.css"></style>
<style scoped>
.folio {
  padding-inline: max(5vw, (100vw - 1280px)/2);
}
.spread {
  display: grid;
  grid-template-columns: 1fr 1fr;
  align-items: start;
  gap: 6vw;
  margin: 48px 0 80px;
}
.visual {
  position: sticky;
  top: calc(84px + var(--bee-sticky-offset, 0px));
}
.story {
  display: grid;
  gap: 14px;
  font-size: 15px;
}
.story h1 {
  font-size: clamp(30px, 3vw, 48px);
}
aside {
  background: var(--bee-sand);
  padding: 20px;
}
details {
  border-top: 1px solid var(--bee-rule);
  padding-top: 14px;
}
summary {
  cursor: pointer;
  min-height: 36px;
}
details div {
  margin-bottom: 14px;
}
.links {
  display: flex;
  align-items: center;
  gap: 22px;
}
.related {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 26px;
  margin-top: 20px;
}
@media (max-width: 800px) {
  .spread {
    grid-template-columns: 1fr;
    gap: 26px;
    margin: 22px 0 50px;
  }
  .visual {
    position: static;
    width: min(100%, 480px);
    margin: auto;
  }
  .related {
    grid-template-columns: 1fr 1fr;
    gap: 16px;
  }
  .related h3 {
    font-size: 17px;
  }
}
</style>
