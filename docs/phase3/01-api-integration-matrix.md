# 统一接口矩阵（集成增量与第二阶段基线）
|页面|业务|前端方法|接口|HTTP|请求字段或模型|响应字段或模型|表域|状态|Mock依赖|缺口|修复|验收|
|---|---|---|---|---|---|---|---|---|---|---|---|---|
|养护|记录分页|fetchEntries|/api/v1/user-center/care-journal|GET|page|items,today,has_more|uc_care_journals|✅ 已完成并验证|无|真机未验|跨上下文回读|200|
|养护|修改记录|saveDay|/api/v1/user-center/care-journal|PUT|day,washed,product,oil,experience|day,saved|uc_care_journals|✅ 已完成并验证|无|多时区未验|服务端日期|200/409|
|养护|删除记录|removeEntry|/api/v1/user-center/care-journal/{day}|DELETE|day|day,saved|uc_care_journals|✅ 已完成并验证|无|真机未验|仅本人|删除后打卡保留|
|顾问|会话目录|showSaved|/api/v1/advisor/sessions|GET|page|items,more|uc_advisor_sessions|🟡 部分完成|测试消息|无真实模型|按账号隔离|200|
|注册|注册|request|/api/v1/auth/register|POST|account,password,nickname,consent_privacy|token,user|users,refresh_tokens|✅ 已完成并验证|无|仅本地|隔离库回归|本地 200|
|登录|登录|request|/api/v1/auth/login|POST|account,password|token,user|refresh_tokens|✅ 已完成并验证|无|仅本地|隔离库回归|本地 200|
|资料|资料|save|/api/v1/user-center/profile|PATCH|nickname|user|uc_users|✅ 已完成并验证|无|仅本地|隔离库回归|本地 200|
|隐私|隐私|submitAnalysis|/api/v1/user-center/privacy/consents/{type}|PUT|granted|授权状态|uc_privacy_consents|✅ 已完成并验证|无|仅本地|隔离库回归|本地 200|
|分析|分析|submitAnalysis|/api/v1/user-center/analyses|POST|{}|id,state|analyses,integration_analysis_links|✅ 已完成并验证|无|仅本地|隔离库回归|本地 201|
|上传|上传|submitAnalysis|/api/v1/user-center/analyses/{id}/photos|POST|file,view_type,X-Photo-Consent|photos,quality_passed|photos|✅ 已完成并验证|无|仅本地|隔离库回归|本地 201|
|问卷|问卷|submitAnalysis|/api/v1/user-center/analyses/{id}/questionnaire|PUT|Questionnaire|state|analyses|✅ 已完成并验证|无|仅本地|隔离库回归|本地 200|
|分析|分析|submitAnalysis|/api/v1/user-center/analyses/{id}/start|POST|X-Photo-Consent（有图）|state,missing_services|analyses|🟡 部分完成|无|待完整正向联调|隔离库回归|本地 202 blocked_config|
|取消|取消|cancelAnalysis|/api/v1/user-center/analyses/{id}/cancel|POST|id|state|analyses|🟡 部分完成|无|待完整正向联调|隔离库回归|本地 跨账号404|
|删除照片|删除照片|remove|/api/v1/user-center/analyses/{id}/photos/{photo_id}|DELETE|id,photo_id|photos|photos|✅ 已完成并验证|无|仅本地|隔离库回归|本地 删除后列表回读|
|新建养护|新建养护|sync|/api/v1/user-center/plans|POST|title,goal|计划|uc_care_plans|✅ 已完成并验证|无|仅本地|隔离库回归|本地 201|
|调整养护|调整养护|sync|/api/v1/user-center/plans/{id}|PATCH|status|计划|uc_care_plans|✅ 已完成并验证|无|仅本地|隔离库回归|本地 200|
|任务|任务|toggleCareTask|/api/v1/user-center/checkins/tasks|PUT|done[]|done[]|uc_daily_tasks|✅ 已完成并验证|无|仅本地|隔离库回归|本地 200|
|任务|任务|readCareTasks|/api/v1/user-center/checkins/tasks|GET|无|done[]|uc_daily_tasks|✅ 已完成并验证|无|仅本地|隔离库回归|本地 200|
|打卡|打卡|checkIn|/api/v1/user-center/checkins|POST|note|checkin|uc_checkins|✅ 已完成并验证|无|仅本地|隔离库回归|本地 201 重复409|
|导出|导出|download|/api/v1/user-center/privacy/export|GET|page|daily_tasks,plans,has_more|uc_*|✅ 已完成并验证|无|仅本地|隔离库回归|本地 200|
|注销|注销|erase|/api/v1/user-center/account/delete|POST|password,confirmation|注销结果|uc_users,users|✅ 已完成并验证|无|仅本地|隔离库回归|本地 200|
|顾问|顾问|deleteRemoteChat|/api/v1/advisor/messages|DELETE|会话标识|清除结果|Redis|🟡 部分完成|无|待完整正向联调|隔离库回归|本地 未测|
|调整记录|调整记录|未接入页面|/api/v1/user-center/checkins/{id}|PATCH|note|记录|uc_checkins|🟡 部分完成|无|待完整正向联调|隔离库回归|本地 未测|

## 原始 135 路径（前端方法按模块列示，逐项结果以上表为准）

|页面|业务|前端方法|接口|HTTP|请求字段或模型|响应字段或模型|表域|状态|Mock依赖|缺口|修复|验收|
|---|---|---|---|---|---|---|---|---|---|---|---|---|
|其他/后台|获取客户端运行配置|待逐项映射|/api/v1/meta/config|GET| |ApiResponse_MetaConfig_|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|获取演示数据快照（仅演示账号）|待逐项映射|/api/v1/demo/overview|GET| |ApiResponse_DemoOverview_|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|登录|注册账号|request|/api/v1/auth/register|POST| RegisterRequest|ApiResponse_AuthResult_|users/refresh_tokens|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|登录|账号密码登录|request|/api/v1/auth/login|POST| LoginRequest|ApiResponse_AuthResult_|users/refresh_tokens|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|登录|刷新访问令牌（自动轮换）|request|/api/v1/auth/refresh|POST| RefreshRequest|ApiResponse_AuthResult_|users/refresh_tokens|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|登录|退出登录|request|/api/v1/auth/logout|POST| LogoutRequest|ApiResponse_LogoutResult_|users/refresh_tokens|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|登录|微信小程序登录（需配置 AppID/Secret）|request|/api/v1/auth/wechat|POST| WechatLoginRequest|ApiResponse_AuthResult_|users/refresh_tokens|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|登录|演示模式一键登录（仅 DEMO_MODE 开启时可用）|request|/api/v1/auth/demo|POST| |ApiResponse_AuthResult_|users/refresh_tokens|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|获取当前用户资料|待逐项映射|/api/v1/users/me|GET| |ApiResponse_MeOut_|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|更新当前用户资料（PUT，小程序端兼容）|待逐项映射|/api/v1/users/me|PUT| UserUpdate|ApiResponse_MeOut_|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|注销账号|待逐项映射|/api/v1/users/me|DELETE| AccountDeleteRequest|ApiResponse_MessageResult_|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|更新当前用户资料（PATCH）|待逐项映射|/api/v1/users/me|PATCH| UserUpdate|ApiResponse_MeOut_|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|获取洗护偏好|待逐项映射|/api/v1/users/me/preferences|GET| |ApiResponse_PreferenceOut_|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|更新洗护偏好|待逐项映射|/api/v1/users/me/preferences|PUT| PreferenceUpdate|ApiResponse_PreferenceOut_|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|查看授权记录|待逐项映射|/api/v1/users/me/consents|GET| |ApiResponse_list_ConsentOut__|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|记录或撤回授权|待逐项映射|/api/v1/users/me/consents|POST| ConsentCreate|ApiResponse_ConsentOut_|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|登录|管理员登录|request|/api/v1/admin/auth/login|POST| AdminLoginRequest|ApiResponse_AdminAuthResult_|users/refresh_tokens|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|登录|刷新管理员令牌|request|/api/v1/admin/auth/refresh|POST| RefreshRequest|ApiResponse_TokenPair_|users/refresh_tokens|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|登录|当前管理员信息|request|/api/v1/admin/auth/me|GET| |ApiResponse_AdminOut_|users/refresh_tokens|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|登录|管理员退出|request|/api/v1/admin/auth/logout|POST| |ApiResponse_MessageResult_|users/refresh_tokens|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|运营数据看板|待逐项映射|/api/v1/admin/dashboard/overview|GET|range_days |ApiResponse_DashboardOverview_|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|用户列表（脱敏）|待逐项映射|/api/v1/admin/users|GET|page,page_size,keyword,status,user_type |ApiResponse_PageData_AdminUserItem__|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|用户详情（脱敏）|待逐项映射|/api/v1/admin/users/{user_id}|GET|user_id |ApiResponse_AdminUserDetail_|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|问卷|八题发质问卷（Web remote 模式）|getQuestionnaire|/api/v1/questionnaire|GET| |object|静态配置|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|首页聚合（Web remote 模式，Bearer 可选）|待逐项映射|/api/v1/home/overview|GET| |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|存活检查|待逐项映射|/health/live|GET| |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|就绪检查（数据库/pgvector/Redis）|待逐项映射|/health/ready|GET| |统一信封或无内容|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|模型版本登记列表（只读，不含密钥）|待逐项映射|/api/v1/models/versions|GET|modality |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|登记模型版本（候选）|待逐项映射|/api/v1/admin/models/versions|POST|X-Admin-Token ModelRegisterIn|统一信封或无内容|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|把指定版本设为该模态当前默认版本（即时生效）|待逐项映射|/api/v1/admin/models/versions/{version_id}/activate|POST|version_id,X-Admin-Token |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|停用模型版本（当前默认版本不可停用）|待逐项映射|/api/v1/admin/models/versions/{version_id}/retire|POST|version_id,X-Admin-Token |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|商品|提交商品推荐反馈（喜欢/不适合/刺激/购买等），写入推荐反馈表|listProducts|/api/v1/product-feedback|POST| ProductFeedbackIn|统一信封或无内容|reco_products|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|商品|查询商品推荐反馈列表|listProducts|/api/v1/product-feedback|GET|product_uid,limit |object|reco_products|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|幂等写入内置评测样本（不覆盖已有样本）|待逐项映射|/api/v1/admin/eval/samples/seed|POST|X-Admin-Token |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|列出评测样本（含完整 payload，便于审核）|待逐项映射|/api/v1/admin/eval/samples|GET|include_inactive,version,X-Admin-Token |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|新增评测样本（校验问卷与视觉 schema）|待逐项映射|/api/v1/admin/eval/samples|POST|X-Admin-Token EvalSampleIn|统一信封或无内容|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|启停/改名评测样本|待逐项映射|/api/v1/admin/eval/samples/{sample_id}|PATCH|sample_id,X-Admin-Token EvalSamplePatchIn|object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|执行一轮评测并落库（需已配置文本+视觉模型才允许 live 模式）|待逐项映射|/api/v1/admin/eval/runs|POST|X-Admin-Token EvalRunIn|统一信封或无内容|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|查询历史评测运行（摘要）|待逐项映射|/api/v1/admin/eval/runs|GET|limit,X-Admin-Token |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|获取单次评测运行完整结果（含 11 项指标、差距与明细）|待逐项映射|/api/v1/admin/eval/runs/{run_id}|GET|run_id,X-Admin-Token |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|导入经授权、脱敏、质检的训练样本（进入 pending 审核）|待逐项映射|/api/v1/admin/tuning/samples|POST|X-Admin-Token TuningIngestIn|统一信封或无内容|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|列出训练样本（可按审核状态/任务类型/数据集版本过滤）|待逐项映射|/api/v1/admin/tuning/samples|GET|status,task_type,dataset_version,X-Admin-Token |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|审核训练样本（approve/reject；approve 要求质检通过且脱敏后无 PII）|待逐项映射|/api/v1/admin/tuning/samples/{sample_id}/review|POST|sample_id,X-Admin-Token TuningReviewIn|object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|划分训练集/验证集并固化数据集版本（仅用已审核样本）|待逐项映射|/api/v1/admin/tuning/datasets|POST|X-Admin-Token TuningDatasetIn|统一信封或无内容|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|列出数据集版本|待逐项映射|/api/v1/admin/tuning/datasets|GET|X-Admin-Token |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|导出 JSONL（train/validation + manifest），并记录导出时间|待逐项映射|/api/v1/admin/tuning/datasets/{version}/export|POST|version,X-Admin-Token |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|记录评测结果对比（仅记录；未真实训练不得声明 trained=true）|待逐项映射|/api/v1/admin/tuning/datasets/{version}/comparison|POST|version,X-Admin-Token TuningCompareIn|object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|健康检查（数据库 / Redis / AI 就绪概览）|待逐项映射|/api/v1/health|GET| |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|AI 服务接入状态（不泄露密钥）|待逐项映射|/api/v1/ai/status|GET| |AIStatusOut|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|模型调用日志聚合与费用统计|待逐项映射|/api/v1/ai/stats|GET|analysis_id |AIStatsOut|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|最近模型调用明细（脱敏，不含提示词正文 / 密钥）|待逐项映射|/api/v1/ai/calls|GET|analysis_id,limit |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|检测|创建分析任务（初始状态 draft）|submitAnalysis|/api/v1/analyses|POST| AnalysisCreate|统一信封或无内容|integration_analysis_links|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|检测|获取分析快照（真实状态机进度，供前端轮询）|submitAnalysis|/api/v1/analyses/{analysis_id}|GET|analysis_id |AnalysisSnapshot|integration_analysis_links|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|检测|上传单张照片并执行本地技术质检（multipart: file + view_type）|submitAnalysis|/api/v1/analyses/{analysis_id}/photos|POST|analysis_id,view_type Body_upload_api_v1_analyses__analysis_id__photos_post|统一信封或无内容|integration_analysis_links|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|检测|删除照片（仅分析开始前；状态机会重算照片就绪状态）|submitAnalysis|/api/v1/analyses/{analysis_id}/photos/{photo_id}|DELETE|analysis_id,photo_id |AnalysisSnapshot|integration_analysis_links|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|检测|读取已重编码的照片文件|submitAnalysis|/api/v1/analyses/{analysis_id}/photos/{photo_id}/file|GET|analysis_id,photo_id |统一信封或无内容|integration_analysis_links|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|检测|提交 / 更新问卷（照片齐全时状态自动进入 ready）|submitAnalysis|/api/v1/analyses/{analysis_id}/questionnaire|PUT|analysis_id Questionnaire|AnalysisSnapshot|integration_analysis_links|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|检测|开始多智能体分析（先检查模型配置；缺失时进入 blocked_config，绝不伪造结果）|submitAnalysis|/api/v1/analyses/{analysis_id}/start|POST|analysis_id |统一信封或无内容|integration_analysis_links|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|检测|重试失败任务或重新检查模型配置（blocked_config / failed）|submitAnalysis|/api/v1/analyses/{analysis_id}/retry|POST|analysis_id |统一信封或无内容|integration_analysis_links|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|检测|获取已保存的报告|submitAnalysis|/api/v1/analyses/{analysis_id}/report|GET|analysis_id |ReportOut|integration_analysis_links|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|历史|按报告 ID 获取报告|getReport|/api/v1/reports/{report_id}|GET|report_id |ReportOut|uc_reports|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|检测|导出报告（md 或 json 附件）|submitAnalysis|/api/v1/analyses/{analysis_id}/report/export|GET|analysis_id,format |统一信封或无内容|integration_analysis_links|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|检测|智能体运行日志（输入 / 输出 / 耗时 / 错误）|submitAnalysis|/api/v1/analyses/{analysis_id}/runs|GET|analysis_id |object|integration_analysis_links|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|检测|显式状态机迁移审计事件|submitAnalysis|/api/v1/analyses/{analysis_id}/events|GET|analysis_id |object|integration_analysis_links|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|检测|该分析的模型调用明细（含失败 / 重试 / 降级 / 费用）|submitAnalysis|/api/v1/analyses/{analysis_id}/ai-calls|GET|analysis_id,limit |object|integration_analysis_links|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|推荐引擎与数据集状态|待逐项映射|/api/v1/recommendation/meta/status|GET| |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|评分维度与默认权重|待逐项映射|/api/v1/recommendation/meta/dimensions|GET| |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|生成个性化商品推荐（含完整匹配过程）|待逐项映射|/api/v1/recommendations|POST| RecommendationRequest|统一信封或无内容|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|查询历史推荐记录|待逐项映射|/api/v1/recommendations|GET|user_key,limit |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|按 ID 获取推荐快照|待逐项映射|/api/v1/recommendations/{recommendation_id}|GET|recommendation_id |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|商品|商品列表（分页 + 基础筛选，仅审核通过商品）|listProducts|/api/v1/products|GET|category,brand_code,efficacy,free_from,min_price,max_price,keyword,page,page_size |object|reco_products|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|商品|商品对比（2–4 款，可选按画像加权）|listProducts|/api/v1/products/compare|POST| CompareRequest|object|reco_products|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|商品|商品详情（UUID 或 product_uid）|listProducts|/api/v1/products/{product_id}|GET|product_id |object|reco_products|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|记录用户反馈（喜欢/不适合/刺激/购买等）|待逐项映射|/api/v1/feedback|POST| FeedbackCreate|统一信封或无内容|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|查询用户反馈列表与统计|待逐项映射|/api/v1/feedback|GET|user_key,limit |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|四大专业知识库概览|待逐项映射|/api/v1/knowledge/bases|GET| |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|知识库混合检索（pgvector 向量 + 词法 RRF）|待逐项映射|/api/v1/knowledge/search|GET|q,kb_code,top_k |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|导入数据集（清洗→分块→向量化→自动审核建议）|待逐项映射|/api/v1/admin/recommendation/datasets/import|POST|X-Admin-Token ImportDatasetRequest|统一信封或无内容|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|数据集版本列表|待逐项映射|/api/v1/admin/recommendation/datasets|GET|dataset_type,X-Admin-Token |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|数据集版本详情（统计/审核汇总/索引）|待逐项映射|/api/v1/admin/recommendation/datasets/{version_id}|GET|version_id,X-Admin-Token |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|审核队列（含自动检查问题与建议）|待逐项映射|/api/v1/admin/recommendation/datasets/{version_id}/reviews|GET|version_id,decision,X-Admin-Token |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|单条审核决策（approved / rejected / needs_changes）|待逐项映射|/api/v1/admin/recommendation/reviews/{record_id}/decision|POST|record_id,X-Admin-Token ReviewDecisionRequest|object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|按自动审核建议批量确认（记录审核人）|待逐项映射|/api/v1/admin/recommendation/datasets/{version_id}/reviews/apply-suggestions|POST|version_id,X-Admin-Token ApplySuggestionsRequest|object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|发布版本（全部已审核 + 索引重建在同一事务）|待逐项映射|/api/v1/admin/recommendation/datasets/{version_id}/publish|POST|version_id,X-Admin-Token ActorRequest|object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|回滚到曾发布过的版本（不删除任何数据）|待逐项映射|/api/v1/admin/recommendation/datasets/{version_id}/rollback|POST|version_id,X-Admin-Token ActorRequest|object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|重建当前已发布版本的检索索引|待逐项映射|/api/v1/admin/recommendation/indexes/rebuild|POST|dataset_type,actor,X-Admin-Token |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|数据管道运行记录|待逐项映射|/api/v1/admin/recommendation/pipeline-runs|GET|dataset_type,limit,X-Admin-Token |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|登录|当前登录用户（个人中心 DTO）|request|/api/v1/auth/me|GET| |object|users/refresh_tokens|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|个人|个人中心首页聚合（实时数据库统计）|getProfileOverview|/api/v1/user-center/overview|GET| |object|uc_users|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|个人|获取个人资料|getProfileOverview|/api/v1/user-center/profile|GET| |object|uc_users|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|个人|更新个人资料|getProfileOverview|/api/v1/user-center/profile|PATCH| ProfileUpdateIn|object|uc_users|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|个人|发送手机号绑定验证码（适配器）|getProfileOverview|/api/v1/user-center/phone/send-code|POST| PhoneSendIn|object|uc_users|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|个人|校验验证码并绑定/更换手机号|getProfileOverview|/api/v1/user-center/phone/bind|POST| PhoneBindIn|object|uc_users|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|收藏|我的收藏列表|toggleFavorite|/api/v1/user-center/favorites|GET|item_type |object|uc_favorites|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|收藏|添加收藏|toggleFavorite|/api/v1/user-center/favorites|POST| FavoriteCreateIn|统一信封或无内容|uc_favorites|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|收藏|取消收藏|toggleFavorite|/api/v1/user-center/favorites/{favorite_id}|DELETE|favorite_id |object|uc_favorites|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|历史|我的报告列表|getReport|/api/v1/user-center/reports|GET| |object|uc_reports|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|历史|历史报告对比|getReport|/api/v1/user-center/reports/compare|GET|base_id,target_id |object|uc_reports|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|历史|报告详情|getReport|/api/v1/user-center/reports/{report_id}|GET|report_id |object|uc_reports|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|历史|删除我的单条报告（含派生数据）|getReport|/api/v1/user-center/reports/{report_id}|DELETE|report_id |object|uc_reports|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|个人|发质趋势分析|getProfileOverview|/api/v1/user-center/hair-trends|GET|metric |object|uc_users|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|个人|蜜豆积分账户与流水|getProfileOverview|/api/v1/user-center/points|GET| |object|uc_users|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|个人|我的优惠券与领券中心|getProfileOverview|/api/v1/user-center/coupons|GET| |object|uc_users|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|个人|领取优惠券|getProfileOverview|/api/v1/user-center/coupons/{template_id}/claim|POST|template_id |统一信封或无内容|uc_users|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|养护|当前计划与历史计划|request|/api/v1/user-center/plans|GET| |object|uc_care_plans|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|养护|开启 21 天养护计划|request|/api/v1/user-center/plans|POST| PlanCreateIn|统一信封或无内容|uc_care_plans|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|养护|计划详情|request|/api/v1/user-center/plans/{plan_id}|GET|plan_id |object|uc_care_plans|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|打卡|今日打卡状态|checkIn|/api/v1/user-center/checkins/today|GET| |object|uc_checkins|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|打卡|每日打卡（每自然日一次，幂等入账）|checkIn|/api/v1/user-center/checkins|POST| CheckinCreateIn|统一信封或无内容|uc_checkins|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|打卡|打卡日历|checkIn|/api/v1/user-center/checkins/calendar|GET|year,month |object|uc_checkins|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|打卡|连续打卡奖励档位|checkIn|/api/v1/user-center/checkins/rewards|GET| |object|uc_checkins|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|打卡|领取连续打卡奖励（幂等防重）|checkIn|/api/v1/user-center/checkins/rewards/claim|POST| RewardClaimIn|object|uc_checkins|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|个人|会员权益与方案|getProfileOverview|/api/v1/user-center/membership|GET| |object|uc_users|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|个人|会员购买（支付未配置，返回 503）|getProfileOverview|/api/v1/user-center/membership/subscribe|POST| MembershipSubscribeIn|object|uc_users|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|个人|邀请记录与邀请奖励状态|getProfileOverview|/api/v1/user-center/invites|GET| |object|uc_users|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|个人|领取邀请奖励（奖励服务未配置，返回 503）|getProfileOverview|/api/v1/user-center/invites/claim|POST| |object|uc_users|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|个人|通知提醒列表|getProfileOverview|/api/v1/user-center/notifications|GET|filter |object|uc_users|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|个人|全部标记已读|getProfileOverview|/api/v1/user-center/notifications/read-all|POST| |object|uc_users|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|个人|单条通知标记已读|getProfileOverview|/api/v1/user-center/notifications/{notification_id}/read|POST|notification_id |object|uc_users|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|个人|我的反馈列表|getProfileOverview|/api/v1/user-center/feedback|GET| |object|uc_users|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|个人|提交意见反馈|getProfileOverview|/api/v1/user-center/feedback|POST| FeedbackCreateIn|统一信封或无内容|uc_users|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|隐私|隐私授权列表|request|/api/v1/user-center/privacy/consents|GET| |object|uc_privacy_consents|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|隐私|更新隐私授权|request|/api/v1/user-center/privacy/consents/{consent_type}|PUT|consent_type ConsentUpdateIn|object|uc_privacy_consents|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|隐私|可删除数据统计|request|/api/v1/user-center/privacy/data-summary|GET| |object|uc_privacy_consents|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|隐私|删除指定个人数据（立即生效）|request|/api/v1/user-center/privacy/data-deletion|POST| DataDeletionIn|object|uc_privacy_consents|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|个人|注销账号（删除全部个人数据）|getProfileOverview|/api/v1/user-center/account/delete|POST| AccountDeleteIn|object|uc_users|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|个人|外部服务接入状态（微信/支付/邀请奖励/短信）|getProfileOverview|/api/v1/user-center/integrations/status|GET| |object|uc_users|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|个人|微信绑定（微信服务未配置，返回 503）|getProfileOverview|/api/v1/user-center/integrations/wechat/bind|POST| |object|uc_users|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|检测|创建分析任务并绑定到当前账号|submitAnalysis|/api/v1/user-center/analyses|POST| AnalysisCreate|统一信封或无内容|integration_analysis_links|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|检测|我的分析任务列表|submitAnalysis|/api/v1/user-center/analyses|GET|limit |统一信封或无内容|integration_analysis_links|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|检测|分析任务快照|submitAnalysis|/api/v1/user-center/analyses/{analysis_id}|GET|analysis_id |统一信封或无内容|integration_analysis_links|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|检测|上传照片（multipart: file + view_type）|submitAnalysis|/api/v1/user-center/analyses/{analysis_id}/photos|POST|analysis_id,view_type Body_upload_api_v1_user_center_analyses__analysis_id__photos_post|统一信封或无内容|integration_analysis_links|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|检测|删除照片|submitAnalysis|/api/v1/user-center/analyses/{analysis_id}/photos/{photo_id}|DELETE|analysis_id,photo_id |统一信封或无内容|integration_analysis_links|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|检测|提交 / 更新问卷|submitAnalysis|/api/v1/user-center/analyses/{analysis_id}/questionnaire|PUT|analysis_id Questionnaire|统一信封或无内容|integration_analysis_links|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|检测|启动分析（模型未配置时进入 blocked_config）|submitAnalysis|/api/v1/user-center/analyses/{analysis_id}/start|POST|analysis_id |统一信封或无内容|integration_analysis_links|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|检测|分析报告（并同步到个人中心历史）|submitAnalysis|/api/v1/user-center/analyses/{analysis_id}/report|GET|analysis_id |统一信封或无内容|integration_analysis_links|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|Ops Nav|待逐项映射|/api/v1/ops/nav|GET| |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|Ops Catalog|待逐项映射|/api/v1/ops/catalog|GET| |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|Ops Overview|待逐项映射|/api/v1/ops/overview|GET| |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|Ops Cost|待逐项映射|/api/v1/ops/cost|GET| |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|Ops Assistant|待逐项映射|/api/v1/ops/assistant|GET| |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|Ops Assistant Generate|待逐项映射|/api/v1/ops/assistant/generate|POST| object|object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|Ops Monitor|待逐项映射|/api/v1/ops/monitor|GET| |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|Ops Monitor Task|待逐项映射|/api/v1/ops/monitor/tasks/{analysis_id}|GET|analysis_id |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|Ops Point Ledger|待逐项映射|/api/v1/ops/points/{user_id}/ledger|GET|user_id,page,page_size |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|Ops Knowledge Revectorize|待逐项映射|/api/v1/ops/knowledge/{rid}/revectorize|POST|rid |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|问卷|Ops Questionnaire Publish|getQuestionnaire|/api/v1/ops/questionnaires/{rid}/publish|POST|rid |object|静态配置|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|问卷|Ops Questionnaire Clone|getQuestionnaire|/api/v1/ops/questionnaires/{rid}/clone|POST|rid |统一信封或无内容|静态配置|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|Ops Points Adjust|待逐项映射|/api/v1/ops/points/{rid}/adjust|POST|rid object|object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|Ops Content Review|待逐项映射|/api/v1/ops/content/{rid}/review|POST|rid object|object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|Ops List|待逐项映射|/api/v1/ops/{resource}|GET|resource,page,page_size,q,sort |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|Ops Create|待逐项映射|/api/v1/ops/{resource}|POST|resource object|统一信封或无内容|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|Ops Get|待逐项映射|/api/v1/ops/{resource}/{rid}|GET|resource,rid |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|Ops Update|待逐项映射|/api/v1/ops/{resource}/{rid}|PUT|resource,rid object|object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|其他/后台|Ops Delete|待逐项映射|/api/v1/ops/{resource}/{rid}|DELETE|resource,rid |object|待核|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|顾问|读取顾问会话历史与默认追问建议|sendMessage|/api/v1/advisor/messages|GET| |object|ai_calls|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
|顾问|向顾问发送一条消息（真实模型优先，失败降级规则回复）|sendMessage|/api/v1/advisor/messages|POST| AdvisorMessageIn|统一信封或无内容|ai_calls|🟡 部分完成|Pages独立|未逐条实测|校验鉴权与字段|HTTP+数据库回读|
