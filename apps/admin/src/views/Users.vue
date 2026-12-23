<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { Refresh, Search } from '@element-plus/icons-vue'
import { fetchUserDetailApi, fetchUsersApi } from '@/api/users'
import type { AdminUserDetail, AdminUserItem } from '@/types'

const loading = ref(false)
const items = ref<AdminUserItem[]>([])
const total = ref(0)

const query = reactive({
  page: 1,
  page_size: 20,
  keyword: '',
  user_type: '',
  status: ''
})

const drawerVisible = ref(false)
const detailLoading = ref(false)
const detail = ref<AdminUserDetail | null>(null)

function formatBeijing(value: string | null | undefined): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false
  }).format(date)
}

const statusText: Record<string, string> = { active: '正常', disabled: '已停用', deleted: '已注销' }
const statusType: Record<string, 'success' | 'warning' | 'info' | 'danger'> = {
  active: 'success',
  disabled: 'warning',
  deleted: 'info'
}

const consentLabels: Record<string, string> = {
  privacy_policy: '隐私政策',
  terms_of_service: '用户协议',
  photo_processing: '照片分析处理',
  photo_retention: '照片保存授权',
  personalized_recommendation: '个性化推荐',
  data_sharing: '第三方数据共享',
  marketing: '营销信息'
}

async function load() {
  loading.value = true
  try {
    const data = await fetchUsersApi({
      page: query.page,
      page_size: query.page_size,
      keyword: query.keyword.trim() || undefined,
      user_type: query.user_type || undefined,
      status: query.status || undefined
    })
    items.value = data.items
    total.value = data.total
  } catch (e) {
    // 请求层统一提示
  } finally {
    loading.value = false
  }
}

function search() {
  query.page = 1
  load()
}

function reset() {
  query.page = 1
  query.keyword = ''
  query.user_type = ''
  query.status = ''
  load()
}

function onPageChange(page: number) {
  query.page = page
  load()
}

function onSizeChange(size: number) {
  query.page_size = size
  query.page = 1
  load()
}

async function openDetail(row: AdminUserItem) {
  drawerVisible.value = true
  detailLoading.value = true
  detail.value = null
  try {
    detail.value = await fetchUserDetailApi(row.id)
  } catch (e) {
    drawerVisible.value = false
  } finally {
    detailLoading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="users-page">
    <div class="page-head">
      <div>
        <h2 class="page-title">用户管理</h2>
        <p class="page-subtitle">账号、手机号与邮箱默认脱敏展示；当前阶段提供只读查询与授权记录查看，用户状态修改将在用户管理模块完善后开放。</p>
      </div>
      <el-button :icon="Refresh" @click="load">刷新</el-button>
    </div>

    <div class="page-card filter-card">
      <el-form :inline="true" @submit.prevent="search">
        <el-form-item label="关键词">
          <el-input v-model="query.keyword" placeholder="昵称 / 小蜜号 / 手机号 / 邮箱" clearable style="width: 240px" @keyup.enter="search" />
        </el-form-item>
        <el-form-item label="用户类型">
          <el-select v-model="query.user_type" placeholder="全部" clearable style="width: 130px">
            <el-option label="正式用户" value="formal" />
            <el-option label="演示账号" value="demo" />
          </el-select>
        </el-form-item>
        <el-form-item label="账号状态">
          <el-select v-model="query.status" placeholder="全部" clearable style="width: 130px">
            <el-option label="正常" value="active" />
            <el-option label="已停用" value="disabled" />
            <el-option label="已注销" value="deleted" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :icon="Search" @click="search">查询</el-button>
          <el-button @click="reset">重置</el-button>
        </el-form-item>
      </el-form>
    </div>

    <div class="page-card table-card">
      <el-table v-loading="loading" :data="items" stripe empty-text="暂无符合条件的用户">
        <el-table-column prop="user_no" label="小蜜号" width="130" />
        <el-table-column prop="nickname" label="昵称" min-width="120" show-overflow-tooltip />
        <el-table-column prop="account" label="账号（脱敏）" min-width="170">
          <template #default="{ row }">
            <span>{{ row.account || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="类型" width="100">
          <template #default="{ row }">
            <el-tag size="small" :type="row.is_demo ? 'warning' : 'info'" effect="light">{{ row.is_demo ? '演示账号' : '正式用户' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="96">
          <template #default="{ row }">
            <el-tag size="small" :type="statusType[row.status] || 'info'" effect="light">{{ statusText[row.status] || row.status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="会员等级" width="110">
          <template #default="{ row }">
            {{ row.membership_level === 'normal' ? '普通用户' : row.membership_level === 'annual_member' ? '年度会员' : row.membership_level === 'honey_member' ? '小蜜会员' : row.membership_level }}
          </template>
        </el-table-column>
        <el-table-column label="最近登录（北京）" width="165">
          <template #default="{ row }">{{ formatBeijing(row.last_login_at) }}</template>
        </el-table-column>
        <el-table-column label="注册时间（北京）" width="165">
          <template #default="{ row }">{{ formatBeijing(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="90" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openDetail(row)">查看详情</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pager">
        <el-pagination
          :current-page="query.page"
          :page-size="query.page_size"
          :total="total"
          :page-sizes="[10, 20, 50]"
          layout="total, sizes, prev, pager, next"
          background
          @current-change="onPageChange"
          @size-change="onSizeChange"
        />
      </div>
    </div>

    <el-drawer v-model="drawerVisible" title="用户详情（敏感信息已脱敏）" size="440px">
      <div v-loading="detailLoading" class="detail-body">
        <template v-if="detail">
          <el-descriptions :column="1" border>
            <el-descriptions-item label="小蜜号">{{ detail.user_no }}</el-descriptions-item>
            <el-descriptions-item label="昵称">{{ detail.nickname }}</el-descriptions-item>
            <el-descriptions-item label="账号（脱敏）">{{ detail.account || '—' }}</el-descriptions-item>
            <el-descriptions-item label="用户类型">
              <el-tag size="small" :type="detail.is_demo ? 'warning' : 'info'" effect="light">{{ detail.is_demo ? '演示账号' : '正式用户' }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="账号状态">{{ statusText[detail.status] || detail.status }}</el-descriptions-item>
            <el-descriptions-item label="会员等级">{{ detail.membership_level }}</el-descriptions-item>
            <el-descriptions-item label="最近登录（北京）">{{ formatBeijing(detail.last_login_at) }}</el-descriptions-item>
            <el-descriptions-item label="注册时间（北京）">{{ formatBeijing(detail.created_at) }}</el-descriptions-item>
          </el-descriptions>

          <h4 class="detail-title">授权记录（{{ detail.consents.length }}）</h4>
          <div v-if="detail.consents.length" class="consent-list">
            <div v-for="(c, index) in detail.consents" :key="index" class="consent-item">
              <div class="consent-item__top">
                <span class="consent-item__name">{{ consentLabels[c.consent_type] || c.consent_type }}</span>
                <el-tag size="small" :type="c.granted && !c.revoked_at ? 'success' : 'info'" effect="light">
                  {{ c.granted && !c.revoked_at ? '已授权' : '已撤回' }}
                </el-tag>
              </div>
              <span class="muted">版本 {{ c.version }} · {{ c.granted && !c.revoked_at ? '授权于 ' : '撤回于 ' }}{{ c.revoked_at || c.granted_at || '—' }}</span>
            </div>
          </div>
          <el-empty v-else description="暂无授权记录" :image-size="72" />
        </template>
      </div>
    </el-drawer>
  </div>
</template>

<style scoped lang="scss">
.users-page {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.page-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
}

.filter-card {
  padding: 16px 20px 2px;
}

.filter-card :deep(.el-form-item) {
  margin-bottom: 14px;
}

.table-card {
  padding: 8px 16px 16px;
}

.pager {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}

.detail-body {
  min-height: 200px;
}

.detail-title {
  margin: 20px 0 10px;
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.consent-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.consent-item {
  border: 1px solid var(--hb-line);
  border-radius: 10px;
  padding: 10px 12px;
  background: #fcfaf8;
}

.consent-item__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 4px;
}

.consent-item__name {
  font-size: 13px;
  font-weight: 500;
  color: var(--hb-text);
}
</style>
