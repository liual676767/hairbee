<template>
  <div ref="el" class="echart" :style="{ height }"></div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts/core'
import { BarChart, LineChart, PieChart } from 'echarts/charts'
import {
  AxisPointerComponent,
  GridComponent,
  LegendComponent,
  TitleComponent,
  TooltipComponent
} from 'echarts/components'
import { LabelLayout } from 'echarts/features'
import { CanvasRenderer } from 'echarts/renderers'
import type { EChartsType } from 'echarts/core'

// 第十一阶段：运营治理后台图表按需注册（柱状图/折线图/饼图），避免整包引入 echarts
echarts.use([
  BarChart,
  LineChart,
  PieChart,
  AxisPointerComponent,
  GridComponent,
  LegendComponent,
  TitleComponent,
  TooltipComponent,
  LabelLayout,
  CanvasRenderer
])

const props = withDefaults(defineProps<{ option: any; height?: string }>(), { height: '280px' })
const el = ref<HTMLDivElement>()
let chart: EChartsType | null = null
let observer: ResizeObserver | null = null

function render() {
  if (!chart) return
  chart.setOption(props.option || {}, true)
}
onMounted(() => {
  if (!el.value) return
  // 防御：容器尺寸为 0（隐藏 tab）时跳过初始化，避免 echarts 报 width/height 为 0 的告警
  if (!el.value.clientWidth || !el.value.clientHeight) {
    observer = new ResizeObserver(() => {
      if (!el.value || !el.value.clientWidth || !el.value.clientHeight) return
      if (!chart) {
        chart = echarts.init(el.value, undefined, { renderer: 'canvas' })
        render()
      } else {
        chart.resize()
      }
    })
    observer.observe(el.value)
    return
  }
  chart = echarts.init(el.value, undefined, { renderer: 'canvas' })
  render()
  observer = new ResizeObserver(() => chart?.resize())
  observer.observe(el.value)
})
watch(() => props.option, render, { deep: true })
onBeforeUnmount(() => {
  observer?.disconnect()
  chart?.dispose()
  chart = null
})
</script>

<style scoped>
.echart { width: 100%; min-width: 0; }
</style>
