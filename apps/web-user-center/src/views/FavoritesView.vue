<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import AppIcon from '../components/AppIcon.vue'
import AppModal from '../components/AppModal.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import LoadingBlock from '../components/LoadingBlock.vue'
import PageHeader from '../components/PageHeader.vue'
import { ucApi } from '../api'
import { errorText } from '../api/http'
import { toast } from '../stores/ui'
import type { Favorite } from '../types'
import { formatDateCN } from '../utils/format'

interface CatalogItem {
  item_type: 'tip' | 'product' | 'article'
  item_id: string
  title: string
  subtitle: string
  icon: string
  tone: string
}

const CATALOG: CatalogItem[] = [
  {
    item_type: 'tip',
    item_id: 'tip-1',
    title: '温水洗头',
    subtitle: '水温控制在 38℃ 左右，接近体温，减少对头皮屏障的刺激。',
    icon: 'wave',
    tone: 'blue',
  },
  {
    item_type: 'tip',
    item_id: 'tip-2',
    title: '护发素避开头皮',
    subtitle: '护发素只涂耳下到发尾，停留 2 分钟后彻底冲净。',
    icon: 'honey',
    tone: '',
  },
  {
    item_type: 'tip',
    item_id: 'tip-3',
    title: '指腹按摩头皮',
    subtitle: '洗发时用指腹画圈按摩约 1 分钟，不用指甲抓挠头皮。',
    icon: 'sparkle',
    tone: 'sage',
  },
  {
    item_type: 'product',
    item_id: 'product-1',
    title: '氨基酸温和洗发水',
    subtitle: '清洁力适中、易冲洗，适合油性头皮日常使用。',
    icon: 'sprout',
    tone: 'sage',
  },
  {
    item_type: 'product',
    item_id: 'product-2',
    title: '轻盈护发精油',
    subtitle: '细软发质只用在发尾，避免厚重油脂压塌发根。',
    icon: 'star',
    tone: '',
  },
  {
    item_type: 'article',
    item_id: 'article-1',
    title: '21 天养护计划怎么坚持',
    subtitle: '把养护拆成每天 5 分钟的小动作，比一次性下狠手更容易坚持。',
    icon: 'report',
    tone: 'plum',
  },
]

const loading = ref(true)
const error = ref('')
const items = ref<Favorite[]>([])
const filter = ref<'all' | 'tip' | 'product' | 'article'>('all')
const addOpen = ref(false)
const addingId = ref('')
const removingId = ref('')

const filters = [
  { value: 'all', label: '全部' },
  { value: 'tip', label: '护理贴士' },
  { value: 'product', label: '好物' },
  { value: 'article', label: '文章' },
] as const

const filtered = computed(() => (filter.value === 'all' ? items.value : items.value.filter((item) => item.item_type === filter.value)))
const favoriteKeys = computed(() => new Set(items.value.map((item) => `${item.item_type}:${item.item_id}`)))

function catalogAdded(item: CatalogItem): boolean {
  return favoriteKeys.value.has(`${item.item_type}:${item.item_id}`)
}

function catalogMeta(item: CatalogItem): string {
  return item.item_type === 'tip' ? '护理贴士' : item.item_type === 'product' ? '好物' : '文章'
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await ucApi.favorites()
    items.value = data.items
  } catch (e) {
    error.value = errorText(e)
  } finally {
    loading.value = false
  }
}

async function addFavorite(item: CatalogItem) {
  if (addingId.value) return
  if (catalogAdded(item)) {
    toast('这项内容已经在你的收藏里了', 'info')
    return
  }
  addingId.value = item.item_id
  try {
    await ucApi.addFavorite({
      item_type: item.item_type,
      item_id: item.item_id,
      title: item.title,
      subtitle: item.subtitle,
    })
    toast('已加入收藏')
    await load()
  } catch (e) {
    toast(errorText(e), 'error')
  } finally {
    addingId.value = ''
  }
}

async function removeFavorite(item: Favorite) {
  if (removingId.value) return
  removingId.value = item.id
  try {
    await ucApi.deleteFavorite(item.id)
    toast('已取消收藏')
    await load()
  } catch (e) {
    toast(errorText(e), 'error')
  } finally {
    removingId.value = ''
  }
}

onMounted(load)
</script>

<template>
  <main class="page">
    <PageHeader title="我的收藏" :subtitle="`共 ${items.length} 项护理内容`">
      <template #right>
        <button type="button" class="btn btn-primary btn-sm" data-testid="favorites-add-btn" @click="addOpen = true">
          <AppIcon name="plus" :size="15" />添加收藏
        </button>
      </template>
    </PageHeader>

    <div class="body-pad">
      <div class="pill-tabs" style="margin-bottom: 14px">
        <button
          v-for="f in filters"
          :key="f.value"
          type="button"
          :class="{ active: filter === f.value }"
          :data-testid="`favorites-filter-${f.value}`"
          @click="filter = f.value"
        >
          {{ f.label }}
        </button>
      </div>

      <LoadingBlock v-if="loading" variant="list" :rows="4" />
      <ErrorBlock v-else-if="error" :message="error" @retry="load" />
      <template v-else>
        <div v-if="filtered.length === 0" class="card empty" data-testid="favorites-empty">
          <span class="empty-icon"><AppIcon name="heart" :size="26" /></span>
          <h3>{{ items.length === 0 ? '还没有收藏内容' : '该分类下暂无收藏' }}</h3>
          <p>把喜欢的护理贴士、好物和文章收藏起来，下次打开就能快速找到。</p>
          <button v-if="items.length === 0" type="button" class="btn btn-primary btn-sm" style="margin-top: 6px" @click="addOpen = true">
            <AppIcon name="plus" :size="15" />去添加第一条收藏
          </button>
        </div>
        <div v-else class="stack">
          <article v-for="item in filtered" :key="item.id" class="fav-card" :data-testid="`favorite-item-${item.id}`">
            <span class="icon-tile" :class="item.item_type === 'tip' ? 'blue' : item.item_type === 'product' ? 'sage' : 'plum'" style="width: 42px; height: 42px; border-radius: 14px">
              <AppIcon :name="item.item_type === 'article' ? 'report' : item.item_type === 'product' ? 'sprout' : 'heart'" :size="20" />
            </span>
            <div class="grow">
              <div class="row wrap" style="gap: 6px">
                <span class="tag tag-muted">{{ item.item_type_label }}</span>
                <span class="tiny muted">{{ formatDateCN(item.created_at, false) }} 收藏</span>
              </div>
              <h3 class="fav-title">{{ item.title }}</h3>
              <p v-if="item.subtitle" class="small muted" style="margin-top: 3px; line-height: 1.65">{{ item.subtitle }}</p>
            </div>
            <button
              type="button"
              class="remove-btn"
              :aria-label="`取消收藏${item.title}`"
              :disabled="removingId === item.id"
              :data-testid="`favorite-remove-${item.id}`"
              @click="removeFavorite(item)"
            >
              <AppIcon name="trash" :size="17" />
            </button>
          </article>
        </div>
      </template>
    </div>

    <AppModal v-model="addOpen" title="添加收藏" subtitle="从精选护理内容中选择，收藏后会实时保存到账号">
      <div class="stack-sm">
        <div v-for="item in CATALOG" :key="item.item_id" class="catalog-row">
          <span class="icon-tile" :class="item.tone"><AppIcon :name="item.icon" :size="19" /></span>
          <div class="grow">
            <div class="row" style="gap: 6px">
              <span class="strong" style="font-size: 13.5px">{{ item.title }}</span>
              <span class="tag tag-muted">{{ catalogMeta(item) }}</span>
            </div>
            <p class="tiny muted" style="margin-top: 2px; line-height: 1.55">{{ item.subtitle }}</p>
          </div>
          <button
            type="button"
            class="btn btn-xs"
            :class="catalogAdded(item) ? 'btn-soft' : 'btn-dark'"
            :disabled="addingId === item.item_id"
            :data-testid="`favorite-catalog-${item.item_id}`"
            @click="addFavorite(item)"
          >
            {{ catalogAdded(item) ? '已收藏' : addingId === item.item_id ? '添加中' : '收藏' }}
          </button>
        </div>
      </div>
      <template #footer>
        <button type="button" class="btn btn-dark btn-block" @click="addOpen = false">完成</button>
      </template>
    </AppModal>
  </main>
</template>

<style scoped>
.fav-card {
  display: flex;
  align-items: flex-start;
  gap: 11px;
  padding: 14px;
  border-radius: 20px;
  background: var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.8);
  box-shadow: var(--shadow-sm);
}

.fav-title {
  margin-top: 4px;
  font-size: 15px;
  font-weight: 700;
  line-height: 1.4;
}

.remove-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  flex-shrink: 0;
  border: none;
  border-radius: 12px;
  background: #faf0ed;
  color: #b85f50;
}

.remove-btn:disabled {
  opacity: 0.5;
}

.catalog-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 11px 0;
  border-bottom: 1px solid var(--line);
}

.catalog-row:last-child {
  border-bottom: none;
}
</style>
