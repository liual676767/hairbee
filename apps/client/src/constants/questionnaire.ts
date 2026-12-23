/** 发质问卷 v1.0（与产品需求第八章一致；后续阶段改为后台动态配置下发） */
import type { QuestionnaireAnswers } from '@/types'

export const QUESTIONNAIRE_VERSION = 'v1.0'

export interface QuestionOption {
  label: string
  value: string
}

export interface QuestionDef {
  key: keyof QuestionnaireAnswers
  title: string
  hint?: string
  type: 'single' | 'multi'
  options: QuestionOption[]
}

const opts = (...labels: string[]): QuestionOption[] => labels.map((label) => ({ label, value: label }))

export const QUESTIONS: QuestionDef[] = [
  {
    key: 'oil_time',
    title: '通常洗完头多久会感觉发根油腻？',
    type: 'single',
    options: opts('12 小时以内', '12 至 24 小时', '1 至 2 天', '2 至 3 天', '3 天以上', '不确定')
  },
  {
    key: 'scalp_state',
    title: '你的头皮平时更接近以下哪种状态？',
    type: 'single',
    options: opts('容易出油', '干燥紧绷', '状态比较稳定', '部分区域油，部分区域干', '容易出现不适', '不确定')
  },
  {
    key: 'hair_state',
    title: '你的发丝通常是什么状态？',
    type: 'single',
    options: opts('柔顺有光泽', '干枯毛躁', '容易打结', '容易扁塌', '发尾分叉明显', '不确定')
  },
  {
    key: 'dandruff',
    title: '近期是否有头屑困扰？',
    type: 'single',
    options: opts('几乎没有', '偶尔出现', '经常出现', '持续存在并伴明显不适', '不确定')
  },
  {
    key: 'dye_history',
    title: '过去半年是否进行过烫染？',
    type: 'single',
    options: opts('没有', '染发', '烫发', '漂发', '多次烫染')
  },
  {
    key: 'wash_frequency',
    title: '日常洗头频率是多少？',
    type: 'single',
    options: opts('每天多次', '每天一次', '两天一次', '三天一次', '每周一至两次')
  },
  {
    key: 'pain_points',
    title: '当前最希望改善哪些问题？',
    hint: '可多选，最多选择 4 项',
    type: 'multi',
    options: opts('发根油腻', '发丝干燥', '头屑困扰', '毛躁打结', '发根扁塌', '烫染后护理', '温和清洁', '其他')
  },
  {
    key: 'budget',
    title: '你能接受的单瓶洗发水价格是多少？',
    type: 'single',
    options: opts('20 至 50 元', '50 至 100 元', '100 至 150 元', '150 至 200 元', '不限预算')
  }
]

export const FRAGRANCE_OPTIONS = ['无香偏好', '清淡花香', '果香调', '木质调', '不在意']
