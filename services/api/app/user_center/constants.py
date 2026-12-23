"""个人中心业务常量：报告指标、连续打卡奖励、隐私授权项、21 天任务模板。"""
from __future__ import annotations

REPORT_METRICS: dict[str, str] = {
    "moisture": "水润度",
    "elasticity": "强韧度",
    "density": "丰盈度",
    "scalp_health": "头皮健康",
    "shine": "光泽度",
    "frizz_control": "防毛躁",
}

STREAK_REWARDS: dict[int, int] = {3: 10, 7: 20, 14: 40, 21: 80}
CHECKIN_BASE_POINTS = 5
PLAN_DAYS = 21

PLAN_GOALS: dict[str, str] = {
    "oil_control": "控油清爽",
    "anti_dandruff": "去屑舒缓",
    "hair_loss_care": "减少掉发",
    "repair_damage": "修护受损",
    "scalp_soothing": "敏感头皮维稳",
    "hairline": "发际线养护",
}

FEEDBACK_CATEGORIES: dict[str, str] = {
    "suggestion": "功能建议",
    "report": "报告问题",
    "checkin": "打卡与积分",
    "account": "账号与隐私",
    "other": "其他",
}

FAVORITE_TYPES: dict[str, str] = {"tip": "护理贴士", "product": "好物", "article": "文章"}

CONSENT_DEFS: list[dict[str, object]] = [
    {
        "type": "privacy_policy",
        "title": "隐私政策",
        "version": "2026-12-01",
        "required": True,
        "description": "说明发小蜜如何收集、使用、存储与保护你的个人信息，包括账号资料、发质报告与打卡记录。",
    },
    {
        "type": "terms_of_service",
        "title": "用户协议",
        "version": "2026-12-01",
        "required": True,
        "description": "使用本服务即代表你已阅读并同意服务范围、使用规范与责任边界。",
    },
    {
        "type": "sensitive_personal_info",
        "title": "敏感个人信息处理授权",
        "version": "2026-12-01",
        "required": False,
        "description": "头皮照片、脱发情况等属于敏感个人信息，仅在为你生成发质分析时处理，可随时撤回。",
    },
    {
        "type": "marketing_messages",
        "title": "营销消息推送",
        "version": "2026-12-01",
        "required": False,
        "description": "用于向你发送优惠券、会员活动等消息；关闭后不影响打卡与报告通知。",
    },
    {
        "type": "analytics_cookies",
        "title": "匿名统计分析",
        "version": "2026-12-01",
        "required": False,
        "description": "用于统计页面使用情况以改进产品体验，不用于识别个人身份。",
    },
]

DATA_SCOPES: dict[str, str] = {
    "reports": "我的发质报告",
    "favorites": "我的收藏",
    "checkins": "打卡记录与养护计划",
    "notifications": "通知提醒",
    "feedback": "意见反馈",
}

# 21 天任务模板：(分类, 标题, 说明)
PLAN_TASK_TEMPLATE: list[tuple[str, str, str]] = [
    ("cleanse", "温和清洁第一天", "洗前温水预湿 30 秒，洗发水在手心乳化后再上头。"),
    ("cleanse", "指腹按摩头皮", "用指腹画圈按摩头皮约 1 分钟，不用指甲抓挠。"),
    ("cleanse", "水温控制在 38℃ 左右", "接近体温的温水冲洗，避免过热刺激头皮。"),
    ("cleanse", "护发素避开头皮", "护发素只涂耳下到发尾，停留 2 分钟后彻底冲净。"),
    ("cleanse", "毛巾按压吸水", "洗后用干发帽或毛巾按压吸水，不来回搓揉湿发。"),
    ("cleanse", "吹干发根", "先用中温风吹干发根，再顺着毛鳞片方向吹发尾。"),
    ("cleanse", "清洁枕套", "更换或清洗枕套，减少油脂与皮屑在夜间回沾。"),
    ("soothe", "头皮防晒", "外出戴透气帽或打伞，避免头皮长时间暴晒。"),
    ("soothe", "减少摸发与抓挠", "今天有意识地减少用手摸头发和抓挠头皮的次数。"),
    ("soothe", "23 点前入睡", "保证 7 小时以上睡眠，让头皮与毛囊得到充分休息。"),
    ("soothe", "少糖少油饮食", "减少奶茶、甜点与油炸食物，多喝温水。"),
    ("soothe", "补充优质蛋白", "鸡蛋、豆制品、鱼肉等优质蛋白有助于毛发角蛋白合成。"),
    ("soothe", "舒缓头皮精华", "按产品说明在头皮局部使用舒缓类精华，避开破损处。"),
    ("soothe", "两分钟头皮放松", "用指腹从发际线向头顶轻柔按压放松，力度以不痛为准。"),
    ("strengthen", "发尾重点护理", "护发素或发油重点涂抹发中到发尾，减少干枯分叉。"),
    ("strengthen", "减少高温造型", "今天暂停卷发棒、直板夹等高温造型工具。"),
    ("strengthen", "宽齿梳分段梳发", "从发尾开始分段向上梳开打结，不硬拉湿发。"),
    ("strengthen", "每周一次发膜", "洗后使用发膜 5–10 分钟并冲净，重点修护受损发丝。"),
    ("strengthen", "清洁梳子", "清除梳子上的头发与油脂，用温水冲洗后晾干。"),
    ("strengthen", "记录今日掉发量", "观察并记录洗头或梳头时的掉发数量，不制造焦虑。"),
    ("strengthen", "复盘与拍照记录", "在相同光线下拍一张发根/发缝照片，对比 21 天前的状态。"),
]
