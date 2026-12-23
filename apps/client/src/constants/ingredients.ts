/** 第一阶段基础成分科普条目（少量真实通用资料，待第三阶段知识库审核流程统一审核入库） */
export interface IngredientItem {
  id: string
  name: string
  enName: string
  inci: string
  aliases: string[]
  category: string
  functionDesc: string
  usage: string
  caution: string
  applicable: string
  source: string
  reviewStatus: string
}

export const INGREDIENTS: IngredientItem[] = [
  {
    id: 'water',
    name: '水',
    enName: 'Water',
    inci: 'Aqua',
    aliases: ['去离子水', '纯水'],
    category: '溶剂 / 基质',
    functionDesc: '作为洗发水的主要溶剂与基质，承载表面活性剂、调理剂等成分。',
    usage: '几乎所有水基洗护产品的基础成分。',
    caution: '常规用量下安全性良好，无需特别回避。',
    applicable: '通用',
    source: '通用化妆品成分基础资料（待审核入库）',
    reviewStatus: '基础科普条目 · 待知识库审核'
  },
  {
    id: 'sles',
    name: '月桂醇聚醚硫酸酯钠',
    enName: 'Sodium Laureth Sulfate',
    inci: 'Sodium Laureth Sulfate',
    aliases: ['SLES', '脂肪醇聚氧乙烯醚硫酸酯钠'],
    category: '阴离子表面活性剂',
    functionDesc: '常见清洁与起泡成分，去油能力较强，常与两性表活复配以降低刺激感。',
    usage: '常见于控油清洁型洗发水。',
    caution: '清洁力较强，干性或敏感头皮人群可关注配方复配与使用频率。',
    applicable: '偏油头皮、需要较强清洁力的场景',
    source: '通用化妆品成分基础资料（待审核入库）',
    reviewStatus: '基础科普条目 · 待知识库审核'
  },
  {
    id: 'sodium_cocoyl_glycinate',
    name: '椰油酰甘氨酸钠',
    enName: 'Sodium Cocoyl Glycinate',
    inci: 'Sodium Cocoyl Glycinate',
    aliases: ['氨基酸表活', '甘氨酸类氨基酸表面活性剂'],
    category: '氨基酸型表面活性剂',
    functionDesc: '温和清洁成分，泡沫细腻，洗后肤感相对柔和。',
    usage: '常见于温和清洁、敏感肌友好型洗护产品。',
    caution: '单一氨基酸表活去油力有限，重油头皮可能需要复配其他表活。',
    applicable: '中性、偏干或需要温和清洁的头皮',
    source: '通用化妆品成分基础资料（待审核入库）',
    reviewStatus: '基础科普条目 · 待知识库审核'
  },
  {
    id: 'dimethicone',
    name: '聚二甲基硅氧烷',
    enName: 'Dimethicone',
    inci: 'Dimethicone',
    aliases: ['硅油', '二甲基硅油'],
    category: '调理剂 / 柔顺剂',
    functionDesc: '在发丝表面形成轻薄保护膜，减少摩擦，改善毛躁与打结，提升顺滑感。',
    usage: '常见于滋润、柔顺、烫染修护型洗发水与护发素。',
    caution: '偏油或细软发质如感扁塌，可选择无硅油或低添加配方并注意冲洗干净。',
    applicable: '干枯毛躁、烫染受损发丝',
    source: '通用化妆品成分基础资料（待审核入库）',
    reviewStatus: '基础科普条目 · 待知识库审核'
  },
  {
    id: 'piroctone_olamine',
    name: '吡罗克酮乙醇胺盐',
    enName: 'Piroctone Olamine',
    inci: 'Piroctone Olamine',
    aliases: ['OCT', '吡罗克酮'],
    category: '去屑剂',
    functionDesc: '常见去屑成分，用于帮助改善头皮屑困扰。',
    usage: '常见于去屑型洗发水，按产品说明使用。',
    caution: '如头屑持续存在并伴明显不适，建议寻求专业帮助，不自行长期频繁使用。',
    applicable: '有头屑困扰的头皮',
    source: '通用化妆品成分基础资料（待审核入库）',
    reviewStatus: '基础科普条目 · 待知识库审核'
  },
  {
    id: 'salicylic_acid',
    name: '水杨酸',
    enName: 'Salicylic Acid',
    inci: 'Salicylic Acid',
    aliases: ['BHA', '邻羟基苯甲酸'],
    category: '角质调理 / 去屑辅助',
    functionDesc: '常用于帮助清理头皮老废角质，辅助改善头皮屑与头皮油腻感。',
    usage: '常见于去屑控油洗发水。',
    caution: '部分人群可能不耐受；如已明确不耐受请加入排除清单。特殊人群使用前请咨询专业人士。',
    applicable: '偏油、有头屑困扰的头皮',
    source: '通用化妆品成分基础资料（待审核入库）',
    reviewStatus: '基础科普条目 · 待知识库审核'
  },
  {
    id: 'panthenol',
    name: '泛醇',
    enName: 'Panthenol',
    inci: 'Panthenol',
    aliases: ['维生素原 B5', 'D-泛醇'],
    category: '保湿 / 修护剂',
    functionDesc: '具有吸湿保湿作用，常用于提升发丝柔软度与光泽感。',
    usage: '常见于保湿、修护型洗护产品。',
    caution: '常规用量下耐受性较好。',
    applicable: '干燥、毛躁发丝',
    source: '通用化妆品成分基础资料（待审核入库）',
    reviewStatus: '基础科普条目 · 待知识库审核'
  },
  {
    id: 'fragrance',
    name: '香精',
    enName: 'Fragrance',
    inci: 'Parfum / Fragrance',
    aliases: ['香料', '调香成分'],
    category: '香味成分',
    functionDesc: '为产品提供香气，掩盖原料气味。',
    usage: '常见于有香型洗护产品。',
    caution: '如明确对香精不耐受或偏好无香，请在偏好中开启“无香偏好”并在推荐时排除。',
    applicable: '通用',
    source: '通用化妆品成分基础资料（待审核入库）',
    reviewStatus: '基础科普条目 · 待知识库审核'
  }
]

export function findIngredient(id: string | undefined): IngredientItem | undefined {
  return INGREDIENTS.find((item) => item.id === id)
}
