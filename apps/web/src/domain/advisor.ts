import { defaultAnswers } from "@/data/questionnaire";
import { ingredients } from "@/data/ingredients";
import { productMap, products } from "@/data/products";
import { analyzeHair } from "@/domain/recommendation";
import type { AnalysisReport } from "@/types";

export interface AdvisorReply {
  text: string;
  productIds?: string[];
  ingredientIds?: string[];
  chips?: string[];
  disclaimer?: boolean;
  link?: { label: string; to: string };
}

export const advisorSuggestions = [
  "为什么给我推荐这款？",
  "头皮出油快怎么办？",
  "洗头频率要调整吗？",
  "帮我安排这周的洗护",
];

const hasAny = (text: string, words: string[]) => words.some((word) => text.includes(word));

export const buildAdvisorReply = (input: string, report: AnalysisReport | null): AdvisorReply => {
  const text = input.trim().toLowerCase();
  const current = report ?? analyzeHair(defaultAnswers);
  const profile = current.profile;
  const top = current.recommendations[0];
  const second = current.recommendations[1];
  const third = current.recommendations[2];
  const oil = current.issues.find((item) => item.key === "oil")!;
  const sensitivity = current.issues.find((item) => item.key === "sensitivity")!;
  const flake = current.issues.find((item) => item.key === "flake")!;
  const damage = current.issues.find((item) => item.key === "damage")!;
  const density = current.issues.find((item) => item.key === "density")!;

  // 1. 成分问答
  const synonym = text.includes("香")
    ? "fragrance"
    : hasAny(text, ["硅油", "聚二甲基硅氧烷"])
      ? "silicone"
      : hasAny(text, ["酒精", "乙醇"])
        ? "alcohol"
        : hasAny(text, ["硫酸盐", "sls", "sles", "皂基"])
          ? "sulfate"
          : hasAny(text, ["泛醇", "b5", "维生素b"])
            ? "panthenol"
            : hasAny(text, ["神经酰胺"])
              ? "ceramide"
              : hasAny(text, ["积雪草"])
                ? "asiaticoside"
                : hasAny(text, ["咖啡因"])
                  ? "caffeine"
                  : hasAny(text, ["角蛋白"])
                    ? "keratin"
                    : hasAny(text, ["甘油"])
                      ? "glycerin"
                      : "";
  const ingredientHit =
    ingredients.find((item) => item.id === synonym) ??
    ingredients.find((item) => text.includes(item.name.replace("（", "").replace("）", "").slice(0, 3)));
  if (text.includes("成分") || ingredientHit) {
    if (ingredientHit) {
      const tone =
        ingredientHit.verdict === "good"
          ? "它属于比较温和、友好的成分，可以放心作为日常护理的一部分。"
          : "它不是“不能用”，而是要看你的发质与使用频率。";
      return {
        text: `你问的是「${ingredientHit.name}」。\n\n${ingredientHit.what}\n\n${tone}${ingredientHit.note}\n\n结合你目前的「${profile.shortName}」状态，我会把它放在“${ingredientHit.verdict === "good" ? "优先考虑" : "按频率使用"}”这一类。`,
        ingredientIds: [ingredientHit.id],
        productIds: ingredientHit.relatedProductIds.slice(0, 2),
        chips: ["看看成分速查", "那款产品适合我吗？"],
      };
    }
    return {
      text: `看成分时不用背名词，先抓住三件事：清洁表活温不温和、有没有匹配你「${profile.shortName}」的功效成分、以及需要留意的频率。\n\n你现在最值得关注的是：${current.ingredientGoals.slice(0, 3).join("、")}；需要控制的是：${current.avoidIngredients.slice(0, 2).join("、")}。\n\n我把这几个成分的解读整理在成分速查里，也可以直接点下面的成分看详情。`,
      ingredientIds: ["amino-acid", "panthenol", "salicylic"],
      chips: ["水杨酸安全吗？", "硅油会堵毛囊吗？"],
    };
  }

  // 2. 跳转打卡
  if (hasAny(text, ["带我去打卡", "去打卡", "打开打卡"])) {
    return {
      text: `好，这就带你去养护打卡。\n\n今天是连续第 ${Math.min(21, 7)} 天的节点，完成后可以领取阶段蜜豆与「屏障观察建议」。打卡只需 10 秒，清单是给自己的提醒，不影响蜜豆发放。`,
      link: { label: "打开 21 天养护打卡", to: "/checkin" },
      chips: ["第 7 天看什么？", "帮我安排这周的洗护"],
    };
  }

  // 3. 推荐理由
  if (hasAny(text, ["推荐", "哪款", "哪瓶", "买什么", "为什么", "首选", "适合我", "适合哪"])) {
    const avoid = current.avoidIngredients.slice(0, 2).join("、");
    return {
      text: `根据你的报告「${current.title}」，我把 ${top.product.name} 排在第一位，匹配度 ${top.fitScore}%。\n\n原因有三点：\n① ${top.reasons[0]}；\n② ${top.reasons[1] ?? "配方负担轻，适合日常长期使用"}；\n③ 避开了你当前需要留意的「${avoid}」。\n\n如果预算更轻，${second?.product.name}（${second?.fitScore}%）也很好；想加强发尾修护，可以看 ${third?.product.name}。排序依据是匹配度，不是广告出价。`,
      productIds: [top.product.id, second?.product.id, third?.product.id].filter(Boolean) as string[],
      disclaimer: true,
      chips: ["榜首这款怎么用？", "有更平价的吗？", "为什么不是最贵的那款？"],
    };
  }

  // 3. 出油
  if (hasAny(text, ["出油", "油", "控油", "油腻", "扁塌", "贴头皮"])) {
    return {
      text: `你的头皮出油信号目前是「${oil.level}」（${oil.score} 分）。出油快不等于要洗得更狠，过度清洁反而会让头皮更紧绷。\n\n我会这样调：\n① 洗头频率先稳定在每 1–2 天一次，水温接近体温；\n② 洗发水只重点清洁头皮，发尾带过，护发素避开发根；\n③ 白天尽量少摸头发，枕套 3–4 天换一次。\n\n${top.product.name} 的 ${top.matchedIngredients[0]?.name ?? "温和清洁体系"} 比较贴合你现在的状态，先连续用 2 周观察。`,
      productIds: [top.product.id, second?.product.id].filter(Boolean) as string[],
      chips: ["这款怎么用？", "需要每天洗头吗？"],
    };
  }

  // 4. 头屑 / 瘙痒
  if (hasAny(text, ["头屑", "屑", "发痒", "痒"])) {
    const isFlakeProfile = profile.id === "anti_dandruff" || flake.score >= 58;
    return {
      text: `你的头屑信号是「${flake.level}」（${flake.score} 分），头皮敏感信号是「${sensitivity.level}」。\n\n${isFlakeProfile ? "如果确实有反复头屑，可以考虑周期性使用功效成分，但不要每天高频叠加。每周 2–3 次，与温和洗发水交替，泡沫在头皮停留 2–3 分钟就冲净。" : "目前头屑信号不高，我不建议你急着上强效去屑产品，先把清洁和作息稳定下来更重要。"}\n\n提醒一句：如果出现明显红斑、厚痂、渗液或突然大量脱发，洗护产品帮不上忙，请及时去皮肤科。`,
      productIds: isFlakeProfile ? ["prod-003", "prod-006"] : [top.product.id],
      ingredientIds: isFlakeProfile ? ["piroctone", "selenium"] : ["panthenol"],
      disclaimer: true,
      chips: ["用多久能改善？", "可以每天用吗？"],
    };
  }

  // 5. 敏感 / 屏障
  if (hasAny(text, ["敏感", "泛红", "刺痒", "紧绷", "刺痛", "屏障"])) {
    return {
      text: `头皮敏感时，护理原则是“先减负，再修护”。\n\n① 暂停去角质、强清洁和多款功效产品叠加；\n② 选低致敏香、含泛醇/神经酰胺/积雪草这类舒缓成分的洗发水；\n③ 新产品先在耳后做 24 小时局部测试，头皮上先小面积试用。\n\n你现在敏感信号是「${sensitivity.level}」、${sensitivity.score} 分。从配方看，${productMap["prod-002"].name} 会比强控油型更稳妥。若刺痒持续超过两周或出现明显红斑，请先就医。`,
      productIds: ["prod-002", top.product.id],
      ingredientIds: ["ceramide", "panthenol", "asiaticoside"],
      disclaimer: true,
      chips: ["敏感头皮怎么洗头？", "低致敏香是什么？"],
    };
  }

  // 6. 染烫受损
  if (hasAny(text, ["染", "烫", "受损", "干枯", "分叉", "毛躁", "漂", "发膜"])) {
    return {
      text: `你的发丝受损信号是「${damage.level}」（${damage.score} 分）。修护的重点不在头皮，而在发中到发尾。\n\n① 洗发后用毛巾按压吸水，不要来回搓；\n② 护发素/发膜只涂发中至发尾，停留 2 分钟再冲；\n③ 吹风机保持 15cm 距离，半干时切冷风，减少高温夹板。\n\n想加强发尾柔顺，可以看 ${productMap["prod-004"].name}，它含水解角蛋白与泛醇，同时不会让发根变厚重。`,
      productIds: ["prod-004", top.product.id],
      ingredientIds: ["keratin", "panthenol"],
      chips: ["发膜一周用几次？", "头皮油发尾干怎么办？"],
    };
  }

  // 7. 细软塌 / 蓬松
  if (hasAny(text, ["蓬松", "细软", "塌", "发量", "颅顶"])) {
    return {
      text: `细软发最怕“压”。你的发根支撑信号是「${density.level}」（${density.score} 分）。\n\n① 选轻量、无重硅油负担的洗发水；\n② 吹发时低头逆着发流吹发根，八成干后切冷风定型；\n③ 护发素只碰发尾，发根 3cm 内留白。\n\n${productMap["prod-005"].name} 和 ${productMap["prod-001"].name} 是演示商品库里的两种选择，前者偏蓬松、后者偏净澈平衡，可以按当天状态轮换。`,
      productIds: ["prod-005", "prod-001"],
      ingredientIds: ["caffeine", "silicone"],
      chips: ["可以两款交替用吗？", "为什么发根还是塌？"],
    };
  }

  // 8. 历史趋势
  if (hasAny(text, ["历史趋势", "历史报告", "趋势曲线", "看趋势", "看看趋势"])) {
    return {
      text: `你最新的综合状态是 ${current.score} 分，置信度 ${current.confidence}%。\n\n看趋势时别只盯单次涨跌：重点看“主要信号”有没有从偏重回到轻度，以及同样的产品用满 3–4 周后分数是否稳住。历史报告里可以按发质方向筛选，也能直接翻看旧报告。`,
      link: { label: "查看历史报告与趋势", to: "/history" },
      chips: ["多久复测一次？", "帮我安排这周的洗护"],
    };
  }

  // 9. 见效时间 / 复测节奏
  if (hasAny(text, ["多久", "见效", "改善", "复测", "几次才"])) {
    return {
      text: `头皮的代谢与适应大约以 4 周为一个观察单位，所以别用两三天就下结论。\n\n· 第 7 天：先看洗后紧绷、刺痒有没有减轻；\n· 第 14 天：看出油速度和头屑变化，做一次成分复盘；\n· 第 21–28 天：在相似光线下复测，看趋势曲线，而不是只盯单次分数。\n\n这期间尽量一次只换一个变量。如果出现明显红斑、渗液或突然大量脱发，请直接就医。`,
      chips: ["帮我安排这周的洗护", "看看我的历史趋势"],
      disclaimer: true,
    };
  }

  // 9. 阶段权益说明
  if (hasAny(text, ["第 7 天", "第7天", "屏障观察", "成分复盘", "趋势复盘", "勋章"])) {
    return {
      text: `21 天分成三个小阶段，每个阶段只做一件小事：\n\n· 第 7 天「屏障观察建议」：连续 7 天留意洗后紧绷、刺痒和泛红的变化，先不急着换产品。\n· 第 14 天「成分复盘」：把正在用的洗发水对照你的“宜 / 忌”清单，删掉一个不必要的强功效。\n· 第 21 天「趋势复盘」：复测后对比两次问卷，配合复测看整体走向。\n\n每个阶段都有蜜豆小礼：+20、+30、+100。`,
      link: { label: "打开 21 天养护打卡", to: "/checkin" },
      chips: ["帮我安排这周的洗护", "多久复测一次？"],
    };
  }

  // 10. 21 天计划 / 本周安排
  if (hasAny(text, ["打卡", "计划", "安排", "本周", "这周", "节奏", "怎么护", "日常"])) {
    return {
      text: `给你一份这周就能执行的「3 步养护节奏」：\n\n周一 / 周四 · 净澈日：用 ${top.product.name} 重点清洁头皮，指腹按摩 1 分钟。\n周三 / 周日 · 修护日：发尾用护发素或发膜，避开头皮，停留 2 分钟。\n每天 · 小习惯：23:30 前睡、枕套定期换、少用手摸头发。\n\n配合 21 天养护打卡，第 7 天会解锁「屏障观察建议」，第 14 天做一次成分复盘，第 21 天生成趋势复盘。今天先去打个卡吧。`,
      productIds: [top.product.id, "prod-004"],
      chips: ["带我去打卡", "第 7 天看什么？"],
    };
  }

  // 11. 具体用法 / 交替使用
  if (hasAny(text, ["怎么用", "用法", "怎么洗", "每天用", "交替", "轮换", "怎么选"])) {
    if (hasAny(text, ["交替", "轮换"])) {
      return {
        text: `可以交替，但要有主次。\n\n日常主力选一瓶最匹配你「${profile.shortName}」的温和款（比如 ${top.product.name}），占每周洗头次数的 2/3；另一瓶只在出油特别多或需要修护发尾时用。\n\n不建议同一晚叠加多款强功效产品，也不建议一周换三四种——头皮很难判断是哪一瓶在起作用。`,
        productIds: [top.product.id, second?.product.id].filter(Boolean) as string[],
        chips: ["榜首这款怎么用？", "帮我安排这周的洗护"],
      };
    }
    return {
      text: `以 ${top.product.name} 为例，这样用更合适：\n\n① ${top.product.usage[0]}\n② ${top.product.usage[1]}\n③ ${top.product.usage[2]}\n\n它是日常型配方，${hasAny(text, ["每天用"]) ? "出油多的日子可以每天或隔天使用；" : "按你的出油节奏隔天或每天使用都可以；"}真正需要严格控制频率的是含功效成分的去屑产品。`,
      productIds: [top.product.id],
      chips: ["需要每天洗头吗？", "可以两款交替用吗？"],
    };
  }

  // 12. 两款对比
  if (hasAny(text, ["差在哪", "区别", "对比", "哪款更"])) {
    const alt = current.recommendations.find((item) => item.product.id !== top.product.id) ?? second;
    return {
      text: `简单说，${top.product.name} 胜在「${top.reasons[0]}」，匹配度 ${top.fitScore}%，是你现在最稳妥的首选。\n\n${alt?.product.name} 的匹配度是 ${alt?.fitScore}%，差异主要在配方侧重：${alt?.product.descriptor}。\n\n如果预算有限，先买榜首小瓶装试 2 周；不要为了凑单同时开两三瓶，头皮会分不清是谁在起作用。`,
      productIds: [top.product.id, alt?.product.id].filter(Boolean) as string[],
      chips: ["有更平价的吗？", "榜首这款怎么用？"],
    };
  }

  // 13. 预算 / 价格
  if (hasAny(text, ["预算", "价格", "便宜", "平价", "性价比", "贵"])) {
    const affordable = current.recommendations.find((item) => item.product.price <= 90) ?? top;
    return {
      text: `按你填写的预算，我会优先看“同匹配度里价格更轻”的选项。\n\n目前最适合你、又不超过 90 元的是 ${affordable.product.name}，匹配度 ${affordable.fitScore}%，${affordable.product.capacity} 装约 ¥${affordable.product.price}。\n\n${top.product.price > 100 ? `榜首的 ${top.product.name} 贵在配方浓度与使用感，预算宽松时再考虑，不需要为了“更贵”而升级。` : "它也是当前匹配度最高的一款，可以先从它开始。"}`,
      productIds: [affordable.product.id, top.product.id],
      chips: ["它和榜首差在哪？", "怎么用更省？"],
    };
  }

  // 10. 报告 / 分数 / 置信度
  if (hasAny(text, ["报告", "得分", "分数", "置信", "准不准", "准吗", "怎么算", "依据"])) {
    return {
      text: `你的综合状态是 ${current.score} 分，置信度 ${current.confidence}%。\n\n分数来自八个维度的问卷信号，综合出油、敏感、头屑、受损、扁塌五个指标；置信度反映的是信息完整度——照片清晰、问卷完整时更高。\n\n它是一次“护理方向”的参考，不是医学诊断。建议每 3–4 周复测一次，看趋势比看单次分数更有意义。`,
      productIds: [],
      chips: ["那我现在最该注意什么？", "多久复测一次？"],
    };
  }

  // 14. 早晚洗头
  if (hasAny(text, ["早上洗", "晚上洗", "睡前洗", "几点洗"])) {
    return {
      text: `早晚都可以，关键只有一条：洗后把发根彻底吹干再睡。\n\n晚上洗：尽量在睡前 1 小时完成，湿着头发睡觉容易让头皮闷着，第二天更油、更痒。\n早上洗：水温接近体温，出门前一定吹干发根，别让冷风直吹头皮。\n\n你现在偏「${profile.shortName}」，如果早上时间紧，可以前一晚洗头，第二天只清水冲一下发根。`,
      productIds: [top.product.id],
      chips: ["洗头频率要调整吗？", "帮我安排这周的洗护"],
    };
  }

  // 15. 洗头频率 / 方法
  if (hasAny(text, ["洗头", "频率", "多久洗", "水温", "吹干", "怎么洗"])) {
    const oilHigh = oil.score >= 58;
    return {
      text: `你现在出油信号为「${oil.level}」，我建议把频率稳定在${oilHigh ? "每 1–2 天一次" : "每 2 天左右一次"}，不要因为一时油就一天洗两次。\n\n正确顺序：温水预洗 30 秒 → 洗发水在手心乳化后再上头 → 指腹按摩头皮（别用指甲）→ 温水冲净 30 秒以上 → 发尾护发素避开头皮 → 毛巾按压吸水后及时吹干发根。\n\n如果某天运动出汗多，可以只清水冲或只洗头皮一次。`,
      productIds: [top.product.id],
      chips: ["帮我安排这周的洗护", "早上洗还是晚上洗？"],
    };
  }

  // 12. 问候 / 其他
  if (hasAny(text, ["你好", "嗨", "在吗", "hi", "hello", "小蜜"])) {
    return {
      text: `我在的。我读过你最新的报告：「${current.title}」，综合状态 ${current.score} 分。\n\n今天想从哪儿聊起？可以问我为什么推荐某款、怎么调整洗头频率，或者让我帮你排一周的洗护节奏。`,
      chips: advisorSuggestions.slice(0, 3),
    };
  }

  return {
    text: `我记下你的问题了。为了给你更贴合「${profile.shortName}」的建议，可以再具体一点吗？比如是想问：\n\n· 某款产品适不适合你\n· 出油、头屑、敏感中的某个困扰\n· 洗头频率与日常护理节奏\n\n也可以直接点下面的快捷问题，我来展开说。`,
    chips: ["为什么给我推荐这款？", "头皮出油快怎么办？", "看看我的成分重点"],
  };
};

export const productKeywords = (query: string) => {
  const q = query.trim().toLowerCase();
  if (!q) return products.map((p) => p.id);
  return products
    .filter((p) => {
      const haystack = [
        p.name,
        p.brand,
        p.brandEn,
        p.descriptor,
        ...p.ingredients.map((i) => i.name),
        ...p.tags,
      ]
        .join(" ")
        .toLowerCase();
      return haystack.includes(q);
    })
    .map((p) => p.id);
};
