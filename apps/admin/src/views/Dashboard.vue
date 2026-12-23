<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts/core'
import { BarChart, LineChart } from 'echarts/charts'
import { GridComponent, LegendComponent, TooltipComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import type { EChartsType } from 'echarts/core'
import { Refresh } from '@element-plus/icons-vue'

// 第十一阶段：按需注册图表模块（仅柱状图/折线图 + 网格/图例/提示），替代全量 echarts（约 1MB）
echarts.use([BarChart, LineChart, GridComponent, LegendComponent, TooltipComponent, CanvasRenderer])
import { ElMessage } from 'element-plus'
import { fetchDashboardApi } from '@/api/dashboard'
import type { DashboardOverview } from '@/types'

const loading = ref(false)
const rangeDays = ref(7)
const overview = ref<DashboardOverview | null>(null)
const chartRef = ref<HTMLDivElement | null>(null)
let chart: EChartsType | null = null

const stats = computed(() => overview.value?.stats)

const statCards = computed(() => {
  const s = stats.value
  if (!s) return []
  return [
    { label: '累计用户', value: s.total_users, note: '含演示账号与已注销账号', tone: 'rose' },
    { label: '正式用户', value: s.formal_users, note: '不含演示账号与已注销账号', tone: 'plain' },
    { label: '今日新增用户', value: s.today_new_users, note: '按北京时间自然日统计', tone: 'plain' },
    { label: '今日登录活跃', value: s.today_active_users, note: '正式用户最近一次登录在今日', tone: 'plain' },
    { label: '演示账号', value: s.demo_users, note: '与正式用户数据隔离', tone: 'gold' },
    { label: '有效授权记录', value: s.active_consents, note: '已授权且未撤回', tone: 'plain' },
    { label: '管理员账号', value: s.total_admins, note: 'admin_users 表', tone: 'plain' },
    { label: '审计日志', value: s.total_audit_logs, note: '登录、注册、授权、注销等操作', tone: 'plain' }
  ]
})

const pendingMetrics = [
  { name: '用户与授权：按数据库真实记录统计', phase: '真实口径' },
  { name: '模型调用与降级：见智能体监控中心', phase: '实时遥测' },
  { name: '演示账号与正式用户分开统计', phase: '已隔离' },
  { name: '最近登录按北京时间自然日聚合', phase: '北京时间' },
  { name: '未发生的调用不填充模拟数值', phase: '不虚构' }
]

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

function renderChart() {
  if (!chartRef.value || !overview.value) return
  if (!chart) chart = echarts.init(chartRef.value)
  const trend = overview.value.registration_trend
  chart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { data: ['新增用户', '登录活跃'], top: 0, right: 0, textStyle: { color: '#716963', fontSize: 12 } },
    grid: { left: 8, right: 12, top: 38, bottom: 4, containLabel: true },
    xAxis: {
      type: 'category',
      data: trend.map((item) => item.date.slice(5)),
      axisLine: { lineStyle: { color: '#eee7e2' } },
      axisLabel: { color: '#8d837c', fontSize: 11 },
      axisTick: { show: false }
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
      splitLine: { lineStyle: { color: '#f3ece7' } },
      axisLabel: { color: '#8d837c', fontSize: 11 }
    },
    series: [
      {
        name: '新增用户',
        type: 'bar',
        barWidth: 18,
        data: trend.map((item) => item.new_users),
        itemStyle: { color: '#ef627d', borderRadius: [6, 6, 0, 0] }
      },
      {
        name: '登录活跃',
        type: 'line',
        smooth: true,
        symbolSize: 7,
        data: trend.map((item) => item.logins),
        lineStyle: { color: '#f3b84b', width: 3 },
        itemStyle: { color: '#f3b84b' }
      }
    ]
  })
}

async function load(showTip = false) {
  loading.value = true
  try {
    overview.value = await fetchDashboardApi(rangeDays.value)
    await nextTick()
    renderChart()
    if (showTip) ElMessage.success('看板数据已刷新')
  } catch (e) {
    // 错误提示由请求拦截器统一处理
  } finally {
    loading.value = false
  }
}

function resizeChart() {
  chart?.resize()
}

onMounted(() => {
  load()
  window.addEventListener('resize', resizeChart)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeChart)
  chart?.dispose()
  chart = null
})

watch(rangeDays, () => load())
</script>

<template>
  <div class="dashboard" v-loading="loading">
    <div class="toolbar">
      <div>
        <h2 class="page-title">运营数据看板</h2>
        <p class="page-subtitle">
          所有指标均来自真实数据库统计
          <template v-if="overview"> · 统计时间 {{ formatBeijing(overview.generated_at) }}（北京时间）</template>
        </p>
      </div>
      <div class="toolbar__right">
        <el-radio-group v-model="rangeDays" size="default">
          <el-radio-button :value="7">近 7 天</el-radio-button>
          <el-radio-button :value="14">近 14 天</el-radio-button>
          <el-radio-button :value="30">近 30 天</el-radio-button>
        </el-radio-group>
        <el-button :icon="Refresh" @click="load(true)">刷新数据</el-button>
      </div>
    </div>

    <div class="stat-grid">
      <div v-for="card in statCards" :key="card.label" class="stat-card" :class="`stat-card--${card.tone}`">
        <span class="stat-card__label">{{ card.label }}</span>
        <span class="stat-card__value">{{ card.value }}</span>
        <span class="stat-card__note">{{ card.note }}</span>
      </div>
    </div>

    <div class="main-grid">
      <div class="page-card chart-card">
        <div class="card-head">
          <div>
            <h3 class="section-title">用户增长与登录活跃</h3>
            <p class="muted">登录活跃按 users.last_login_at（最近一次登录时间）聚合，仅统计正式用户；演示账号单独统计。</p>
          </div>
        </div>
        <div ref="chartRef" class="chart" />
      </div>

      <div class="page-card system-card">
        <h3 class="section-title">系统运行状态</h3>
        <div v-if="overview" class="system-list">
          <div class="system-row"><span>运行环境</span><el-tag size="small" effect="plain">{{ overview.system.app_env }}</el-tag></div>
          <div class="system-row"><span>服务版本</span><strong>v{{ overview.system.version }}</strong></div>
          <div class="system-row">
            <span>演示模式</span>
            <el-tag size="small" :type="overview.system.demo_mode ? 'warning' : 'success'" effect="light">
              {{ overview.system.demo_mode ? '已开启（演示入口可用）' : '已关闭（正式环境）' }}
            </el-tag>
          </div>
          <div class="system-row"><span>PostgreSQL</span><el-tag size="small" type="success" effect="light">已连接</el-tag></div>
          <div class="system-row">
            <span>pgvector 扩展</span>
            <el-tag size="small" :type="overview.system.pgvector_version ? 'success' : 'danger'" effect="light">
              {{ overview.system.pgvector_version ? 'v' + overview.system.pgvector_version : '未启用' }}
            </el-tag>
          </div>
          <div class="system-row">
            <span>Redis</span>
            <el-tag size="small" :type="overview.system.redis === 'connected' ? 'success' : 'danger'" effect="light">
              {{ overview.system.redis === 'connected' ? 'PONG 正常' : '连接异常' }}
            </el-tag>
          </div>
          <div class="system-row"><span>服务器时间（北京）</span><strong>{{ overview.system.server_time_beijing }}</strong></div>
        </div>
        <el-skeleton v-else :rows="5" animated />
      </div>
    </div>

    <div class="second-grid">
      <div class="page-card">
        <h3 class="section-title">最近注册用户</h3>
        <el-table :data="overview?.recent_users || []" size="default" stripe>
          <el-table-column prop="user_no" label="小蜜号" width="130" />
          <el-table-column prop="nickname" label="昵称" min-width="110" show-overflow-tooltip />
          <el-table-column prop="account_masked" label="账号（已脱敏）" min-width="150" />
          <el-table-column label="类型" width="90">
            <template #default="{ row }">
              <el-tag size="small" :type="row.is_demo ? 'warning' : 'info'" effect="light">{{ row.is_demo ? '演示账号' : '正式用户' }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="注册时间（北京）" width="160">
            <template #default="{ row }">{{ formatBeijing(row.created_at) }}</template>
          </el-table-column>
        </el-table>
      </div>

      <div class="page-card">
        <h3 class="section-title">模块上线状态</h3>
        <div class="module-list">
          <div v-for="mod in overview?.module_status || []" :key="mod.key" class="module-row">
            <div class="module-row__main">
              <span class="module-row__name">{{ mod.name }}</span>
              <span class="module-row__note">{{ mod.note }}</span>
            </div>
            <el-tag size="small" :type="mod.status === 'online' ? 'success' : 'info'" effect="light">
              {{ mod.status === 'online' ? '已上线' : '待建设' }}
            </el-tag>
          </div>
        </div>
      </div>
    </div>

    <div class="page-card pending-card">
      <h3 class="section-title">数据口径与边界</h3>
      <p class="muted">看板仅展示当前真实可核验的数据；模型调用的就绪状态、Token、耗时与降级记录统一在「智能体监控中心」查看。</p>
      <div class="pending-grid">
        <div v-for="item in pendingMetrics" :key="item.name" class="pending-item">
          <span>{{ item.name }}</span>
          <el-tag size="small" type="info" effect="plain">{{ item.phase }}</el-tag>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.dashboard {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.toolbar {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.toolbar__right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.stat-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}

.stat-card {
  background: #fff;
  border-radius: 16px;
  padding: 16px 18px;
  box-shadow: var(--hb-shadow-card);
  display: flex;
  flex-direction: column;
  gap: 4px;
  border: 1px solid transparent;
}

.stat-card--rose {
  background: linear-gradient(150deg, #fff1f3 0%, #ffe7e4 100%);
  border-color: rgba(239, 98, 125, 0.15);
}

.stat-card--gold {
  background: linear-gradient(150deg, #fff8e8 0%, #fdecc8 100%);
  border-color: rgba(243, 184, 75, 0.25);
}

.stat-card__label {
  font-size: 12px;
  color: var(--hb-text-2);
}

.stat-card__value {
  font-size: 30px;
  font-weight: 700;
  color: var(--hb-text);
  line-height: 1.2;
  font-variant-numeric: tabular-nums;
}

.stat-card__note {
  font-size: 11px;
  color: var(--hb-text-3);
  line-height: 1.45;
}

.main-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.8fr) minmax(260px, 1fr);
  gap: 14px;
}

.chart-card {
  display: flex;
  flex-direction: column;
}

.chart {
  width: 100%;
  height: 290px;
  margin-top: 8px;
}

.system-list {
  display: flex;
  flex-direction: column;
}

.system-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 9px 0;
  border-bottom: 1px solid var(--hb-line);
  font-size: 13px;
  color: var(--hb-text-2);
}

.system-row:last-child {
  border-bottom: none;
}

.system-row strong {
  color: var(--hb-text);
  font-weight: 600;
  font-size: 12px;
}

.second-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.4fr) minmax(260px, 1fr);
  gap: 14px;
}

.module-list {
  display: flex;
  flex-direction: column;
}

.module-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 9px 0;
  border-bottom: 1px solid var(--hb-line);
}

.module-row:last-child {
  border-bottom: none;
}

.module-row__main {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.module-row__name {
  font-size: 13px;
  font-weight: 500;
  color: var(--hb-text);
}

.module-row__note {
  font-size: 11px;
  color: var(--hb-text-3);
  margin-top: 1px;
}

.pending-card .muted {
  margin: 0 0 12px;
  line-height: 1.6;
}

.pending-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.pending-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 12px;
  border-radius: 10px;
  background: #faf6f3;
  font-size: 12px;
  color: var(--hb-text-2);
}

@media (max-width: 1200px) {
  .stat-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .main-grid,
  .second-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 640px) {
  .pending-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
