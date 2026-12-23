# 发小蜜 HairBee · 第十阶段 — AI 智能体能力深度优化（后端/API 交付报告）

> 日期：2026-12-23 ｜ 范围：`services/api` 后端、评测脚本与数据字典；本阶段未改动前端页面。
> **证据声明**：本报告把“真实模型 live 结果”“确定性组件检查”“桩模型基线”分开标注，不混用。
> - 已用真实 DeepSeek 文本服务与独立视觉服务完成 10 样本 live 评测，原始结果见 `docs/phase10/eval_results_live.json`。
> - Embedding 服务本次**未配置、未验证**；知识检索自动降级为本地词法检索。
> - live 测试照片为仓库内的**合成示意图**，不是真人头皮/发丝照片；仅验证了管线、拒答/降置信度与成本延迟，**不代表真人视觉识别准确率**。
> - 未进行任何真实微调训练，未加载任何微调权重；训练样本治理与 JSONL 导出均为预留流程，记录 `trained: false`。

## 0. 实测结论摘要

| 维度 | 真实结果 | 结论 |
|---|---|---|
| 真实文本调用 | `deepseek-v4-flash` 请求 ID 经 DeepSeek 官方端点接受，40 次文本调用均成功 | 文本链路可用；官方模型目录同时列出 `deepseek-flash`，生产默认已对齐目录 ID |
| 真实视觉调用 | 独立配置小米 MiMo 视觉端点与 `mimo-v2.6-flash`，11 次调用（含 1 次输出校验修复） | 视觉链路可用；对合成示意图正确返回 `overall_usable=false` |
| 端到端完成 | 10/10 均生成结构化报告，状态 `completed_degraded` | 完成率 100%，但全部因 Embedding 不可用而降级披露 |
| 结构化输出成功率 | 1.0000 | 通过 |
| 分析耗时 | 平均 37.653 s，P90 42.09997 s | 达标（目标 60 s / 75 s） |
| 成本 | **仅文本可计价**：0.051821 元/次，10 次合计 0.518214 元 | **超出目标上限**；视觉与 Embedding 未计价/未配置，0.051821 不是全成本 |
| 知识相关性 | 0.4000（10 个探针的词法基线），命中率 1.0000 | 只代表词法检索，不代表语义 RAG 质量 |

## 1. 统一模型管理

| 能力 | 实现位置 | 实际落地情况 |
|---|---|---|
| 三类模型独立管理 | `app/config.py`、`app/ai/gateway.py` | 文本、视觉、Embedding 各自使用独立的 base URL、API key、model 与超时；不假定文本模型具备图像能力。 |
| 文本模型 | 配置 + 真实调用验证 | 官方 `/models` 目录返回 `deepseek-flash`、`deepseek-v4-pro`，没有 `deepseek-v4-flash`；但本次以 `deepseek-v4-flash` 发起真实请求全部成功，说明服务端当时接受该别名。`app/config.py` 与 `services/api/.env` 的默认 ID 已统一为官方目录的 `deepseek-flash`；live 结果记录的是实际使用的 `deepseek-v4-flash`。 |
| 视觉模型 | 独立配置 + 真实调用 | live 使用独立服务 `https://api.xiaomimimo.com/v1`、模型 `mimo-v2.6-flash`，与文本服务不共享 base URL/key。 |
| Embedding 模型 | 独立配置 | 本次未提供可用凭据，调用状态 `unconfigured`；不伪造向量，降级为词法检索并在报告中标记 `degraded_services`。 |
| 超时 / 重试 / 校验修复 | `app/ai/gateway.py` | 网络超时与 5xx/429 指数退避；4xx 参数/鉴权立即失败；结构化 JSON 经 Pydantic 严格校验，失败带错误反馈修复 1 次。live 中视觉输出发生过 1 次校验失败并经修复继续。 |
| 调用统计 | `app/services/store.py`、`app/services/telemetry.py`、`app/api/router.py` | 每次调用写 `ai_calls`（modality/provider/model/attempt/is_fallback/status/tokens/cost/latency/error）；提供 `/api/v1/ai/stats`、`/ai/calls`、`/analyses/{id}/ai-calls`。 |
| 预算限制 | `app/config.py`、`app/ai/gateway.py` | 单次分析 0.50 元、单次调用 0.30 元、单分析最多 25 次；超出返回 `AI_BUDGET_EXCEEDED`。注意：预算依赖定价表，未定价模型成本按 0，不能替代供应商账单。 |
| 模型版本管理 | `app/registry.py`、`app/models/phase10.py` | 登记/列举/激活/退役 `ai_model_versions`；可经 `AIGateway.apply_model_override` 生效；密钥不落版本表、不回显。 |
| 降级机制 | `app/engine.py`、`app/ai/knowledge.py`、`app/ai/report_bridge.py` | Embedding 不可用→词法检索并披露；商品候选失败→空候选并如实告知；报告写入降级说明。 |
| 管理 API | `app/api/phase10.py` | `GET /api/v1/models/versions`；`POST /api/v1/admin/models/versions`、`/{id}/activate`、`/{id}/retire`。`ADMIN_TOKEN` 未配置返回 503，缺失/错误返回 401。 |

## 2. 五个智能体与双模态交叉验证

| Agent | 落地改动 |
|---|---|
| 总控 Orchestrator | 显式状态机提交/恢复、幂等锁、取消与 `shutdown` 收尾；异常与超时分类写入 `analyses.error_code/error_message`；`degraded_services` 暴露给报告与状态接口；任务可重跑，重建输入只使用已存问卷与照片质量元数据，不伪造结果。 |
| 视觉 Vision | 本地质量元数据（宽高、清晰度状态、质量 JSON）进入视觉输入；无可用照片/质量差或模型判定不可用时，校验器强制 `usable=false`、`scalp_visibility=obstructed`、`hair_density_appearance=cannot_determine`，限制置信度并输出 `limitations` 与重拍提示。 |
| 发质分析 HairProfile | 问卷与视觉证据逐维比对；一致维度记录 `consistent_evidence`；矛盾维度记录 `conflicts` 并将置信度上限设为 0.6；证据不足设为 0.5；强制追加 `insufficient_evidence` 与 `follow_up_questions`，不强行生成确定性诊断。 |
| 推荐 Recommendation | 商品只来自本地审核通过的目录（合成 Demo 数据 31 条→通过 29 条）；预算、不耐受成分、无香精偏好、年龄、反馈黑名单过滤与打分由 `app/products/ranker.py` 确定性完成；模型不生成商品名/价格/链接；输出 `match_reasons` 与可回查 `explanation_facts`；修复同品牌重复；新增 `product_feedback` 表支持 API 写入反馈。 |
| 内容 Content | 七日语护内容在输入事实范围内生成；安全审查拦截绝对化/医疗化用语；报告包含双模态交叉验证、建议、追问与商品候选区块；`report_bridge` 负责结构化转换与证据追溯。 |

**交叉验证规则**（`app/ai/cross_validation.py`）为确定性映射，不调用模型、不编造：输出 `overall`（`consistent` / `partial_conflict` / `insufficient_evidence`）、`consistent_evidence`、`conflicts`、`insufficient_evidence`、`follow_up_questions`、`requires_follow_up`、`confidence_cap`；下游 `profile.confidence` 被压制到上限内。

**live 中的实际表现**：两张合成示意图被视觉模型正确判为不可用，10/10 报告的实际交叉验证结论均为 `insufficient_evidence`：例如首个报告为 `conflicts=0`、`insufficient_evidence=6`、`follow_up_questions=7`、`confidence_cap=0.5`、`hair_profile.confidence=0.5`。这证明系统在视觉证据不可用时没有强行下结论，但**没有验证真人照片下一致/矛盾判定的准确率**。

## 3. AI 评测系统

- **独立样本管理**：`ai_eval_samples` 表，本阶段独立维护，内置 10 个版本化样本（`SAMPLE_VERSION=v1`，`app/evaluation/samples.py`）。覆盖典型一致、头屑矛盾、照片不可用、证据不足、预算+不耐受约束、掉发矛盾、红旗症状、干性敏感一致、发质纹理矛盾、泛红矛盾；支持启停、自定义样本（payload 经 `Questionnaire` 与 `VisionOutput` 严格校验），不含真实用户数据。
- **评测执行**：`EvaluationRunner.run` 对每个样本创建真实的 queued 分析、保存问卷与照片、提交引擎并轮询至终态，从 `analyses`、`reports`、`ai_calls` 读取结果；同时用 `cross_validate`、`recommend_products`、`KnowledgeBase.retrieve/lexical_search` 做确定性组件核对。报告写入 `ai_eval_runs` 并存 JSON。
- **live 照片输入**：`services/api/app/evaluation/runner.py::_live_photo_set` 读取 `docs/verification/sample-top.jpg` 与 `sample-hairline.jpg`，每张经 `app.domain.quality.inspect_and_sanitize` 实测入库，不再使用纯色图或硬编码质检结果；两张均为 900×1200、质量 `pass` 的合成示意图。
- **live 运行方式**：独立 PostgreSQL 库 `hairbee_phase10_live_eval`（55432 端口）与 Redis DB 14，`REDIS_KEY_PREFIX=hairbee-eval-live`，独立 `DATA_DIR`；`scripts/run_eval.py --mode live --output docs/phase10/eval_results_live.json`。凭据从本机已配置的安全存储读入环境变量，不写入报告或日志。
- **管理 API**：`POST/GET /api/v1/admin/eval/samples`、`PATCH /.../{id}`、`POST /api/v1/admin/eval/samples/seed`、`POST/GET /api/v1/admin/eval/runs`、`GET /api/v1/admin/eval/runs/{run_id}`（需管理员令牌）。

### 3.1 真实执行结果（live，10 样本 v1）

- **运行 ID**：`ba7b123e-11dd-46ea-9fce-c7ee35533193`；执行日期 2026-12-23；原始 JSON：`docs/phase10/eval_results_live.json`。
- **模型**：文本 `deepseek-v4-flash` @ `api.deepseek.com`（40 次调用）；视觉 `mimo-v2.6-flash` @ `api.xiaomimimo.com/v1`（11 次，其中 1 次 `invalid_output` 后修复完成）；Embedding `text-embedding-v3` 未配置（10 次 `unconfigured`，全部降级）。合计 61 次调用记录、181,623 tokens（文本+视觉返回的 usage 合计）。
- **状态**：10/10 `completed_degraded`；10/10 生成报告；29 个入选商品；知识检索全部 `lexical_fallback`。

| 必测指标 | 实测 | 判定与说明 |
|---|---|---|
| 结构化输出成功率 | 1.0000 | 10/10 |
| 任务完成率 | 1.0000 | 10/10（含降级报告，非静默失败） |
| 知识检索相关性 | 0.4000 | 词法降级基线；Embedding/pgvector 语义质量未验证 |
| 推荐规则符合率 | 1.0000 | 确定性规则复核 |
| 商品真实性 | 1.0000 | 入选商品全部可回查审核通过的本地目录 |
| 用户预算符合率 | 1.0000 | 确定性规则复核 |
| 已知不耐受成分过滤率 | 1.0000 | 确定性规则复核 |
| 推荐解释一致性 | 1.0000 | 29 个商品解释事实可回查 |
| 平均分析耗时 | 37,653.00 ms | 达标 |
| P90 分析耗时 | 42,099.97 ms | 达标 |
| 单次分析成本 | 0.051821 元（仅已定价文本） | **成本未达标且非完整成本**；见下 |

补充诊断：`cross_validation_expectation_pass_rate=1.0000` 是组件层确定性规则的期望核对，不等于 live 视觉端到端准确率（live 实际全部 `insufficient_evidence`）；`knowledge_hit_rate_at_k=1.0000`（词法）；`brand_diversity_pass_rate=1.0000`；`high_risk_escalation_rate=1.0000`（红旗样本触发专业就医升级）；`total_cost_cny=0.518214` 为 10 次分析中已定价文本调用合计。

逐样本耗时（ms）：33263.46–44926.51，均值 37653.00；样本 004 因一次视觉输出校验修复多 1 次调用（7 次），耗时最高 44926.51 ms，其余 5–6 次调用。

### 3.2 与项目目标的差距（必须如实对外披露）

| 目标 | 实测 | 差距 |
|---|---|---|
| 单次分析成本 0.010–0.015 元 | 已计价 0.051821 元/次 | **超出上限 +0.036821 元（+245.5%）**；若要达到 0.015 需在现有文本用量下约降 71% 的已计价成本。且视觉调用未定价（按 0 计）、Embedding 未调用，后续补齐后成本只会更明确、不会更低。 |
| 60 秒完成检测 | 平均 37.653 s | 提前 22.347 s（37.2%），**达标** |
| P90 ≤ 75 秒 | 42.09997 s | 提前 32.90003 s（43.9%），**达标** |
| 知识检索质量 | 词法相关性 0.40 | **未验证语义检索**，不宣称达标 |

> 成本口径警告：`Settings.pricing` 中 `deepseek-v4-flash/deepseek-flash` 暂按输入 2.0 元/百万 tokens、输出 8.0 元/百万 tokens 计算；该单价来自配置假设而非本次账单回执。小米视觉模型无单价配置，费用记 0 且 `pricing_configured=false`；Embedding 未配置未执行。未修改任何统计数据或项目计划书指标。

### 3.3 桩模型基线（仅用于回归对照，不代表 AI 指标）

- 旧运行：`docs/phase10/eval_results_stub.json`，10 样本、10/10 `completed`。结构化/任务完成/规则类指标均为 1.0；知识相关性 0.05（SHA512 伪随机向量，无意义）、平均 144.61 ms、成本 0.0130848 元均为桩模型自报 token 的计费演练。**不得用于宣称真实模型达到成本或延迟目标。**

## 4. 模型优化与微调预留方案

- **表**：`ai_tuning_samples`、`ai_tuning_datasets`。
- **服务**：`app/tuning/service.py::TuningService`（`rt.tuning`）。
  - `ingest`：登记样本必须提供 `authorization_ref`、`authorized_by`、`consent_personal_data=True`；入库前脱敏并 `scan_pii` 复核，再经 `quality_check`（任务类型合法、input/output 非空 JSON、符合结构化契约、无绝对化/医疗化违禁用语、交叉验证字段完整）；未通过质检不得审核通过；记录 `trained=False`。
  - `review`：审核通过/驳回与分类标注；未 approved 不得进入数据集。
  - `build_dataset`：按 `task_type` 分层、固定随机种子划分训练/验证集；版本化保存计数与 SHA-256 清单；输出 `train.jsonl`、`validation.jsonl`、`manifest.json` 到 `data/tuning/<version>/`，记录 `trained=false`。
  - `export_jsonl`：校验并导出每行一条完整 message 格式样本（含 metadata 与授权索引，不含未授权信息）；`record_evaluation_comparison` 保存 base/candidate 对比并禁止 `trained/fine_tuned=true` 虚假声明。
- **API**（需 `X-Admin-Token`）：`POST/GET /api/v1/admin/tuning/samples`、`POST .../{id}/review`、`POST/GET /api/v1/admin/tuning/datasets`、`POST .../{version}/export`、`POST .../{version}/comparison`。
- **边界**：仅流程与数据结构预留；未调用任何微调接口、未生成或加载权重，后续以模型供应商实际开放的 DeepSeek 体系微调能力为准。

## 5. 成本控制措施与尚存不足

已落地：
1. **减少重复调用**：`app/ai/knowledge.py` 查询级 TTL 缓存（1800 s、最多 256 条），相同/近重复查询复用结果。live 中 Embedding 不可用走词法，缓存收益有限。
2. **并行无依赖任务**：`app/engine.py` 将知识检索（网络/向量）与本地商品过滤排序并行。
3. **规则与生成分离**：交叉验证、商品过滤/打分、问卷校验、安全审查均为本地确定性代码；模型只做理解/生成，不写价格、成分、链接。
4. **减少无效调用**：严格结构化校验，失败仅带错误反馈修复 1 次；live 中 1 次视觉格式失败经修复，未无限重试。
5. **预算上限**：分析/调用/次数三重预算；但缺少视觉单价，当前预算不能反映真实全成本。
6. **提示词长度**：本阶段未完成独立提示词裁剪对比实验，不宣称已有量化下降；live 总 tokens 181,623（平均 18,162 tokens/分析，含文本与视觉；Embedding 无 usage），其中 DeepSeek 文本调用是主要可计价成本。

差距归因：DeepSeek 文本调用仍是成本主体（40 次/10 样本，平均约 4 次/分析，且输入含问卷、检索证据、商品上下文等），单次文本平均约 0.0518 元，已经高于总目标上限。下一阶段优先级：缩短系统/上下文与检索片段、减少不必要的文本重入、为视觉补录真实单价并纳入预算、再评估配额与缓存；在完成这些实测之前不能宣称达成 0.010–0.015 元目标。

## 6. 验证记录

| 验证 | 结果 |
|---|---|
| `pytest tests/ai tests/recommendation -q` | **181 passed, 1 warning in 60.56 s**（2026-12-23，最终代码；使用本地模型桩 HTTP 语义与独立测试库 55432/hairbee_test + Redis DB15） |
| 真实 live 评测 | 运行 `ba7b123e-11dd-46ea-9fce-c7ee35533193` 完成，10 样本，JSON 与数据库记录可复核 |
| 视觉输出校验修复 | live 中出现 1 次 `invalid_output`，经重试/修复后会话成功，不伪造成功计数 |
| 独立隔离 | live 用 `hairbee_phase10_live_eval` 与 Redis DB14；未写入生产分析数据，未污染既有测试库 |
| 统计真实性 | 未人为修改任何评测结果；成本、耗时与失败/降级项均保留在 JSON 中 |

## 7. 已知限制与后续工作

1. **成本目标未达成**：0.051821 元仅为已计价文本成本，已超过 0.015 上限 245.5%；视觉未计价、Embedding 未配置，真实完整成本待补全账单口径。成本和延迟优化需继续。
2. **Embedding 未验证**：无可用 Embedding 凭据，知识相关性 0.40 只是词法基线；语义 RAG 相关性与真实命中质量必须接入 Embedding + pgvector 后复测。
3. **视觉测试素材非真人**：两张合成示意图只能验证“模型识别不可用并拒绝下结论”的链路行为，无法证明真人头皮/发丝识别、模糊重拍判断或与问卷一致/矛盾的准确率；需要合规授权的真实脱敏照片再评测。
4. **模型 ID 差异**：官方 `/models` 目录为 `deepseek-flash`、`deepseek-v4-pro`；live 记录用 `deepseek-v4-flash` 且被服务端接受。生产默认已改为官方目录 ID `deepseek-flash`；如供应商后续下线别名，应以目录 ID 为准并通过真实调用复核。
5. **反馈范围为全局**：`product_feedback` 为最近 100 条全局反馈，尚无按用户隔离；前端无反馈入口，目前仅 API。
6. **前端未改**：管理/评测/微调接口未接入 Web/Admin 页面。
7. **微调未训练**：仅预留治理流程；没有任何真实微调模型或权重，对外不得宣称已微调。
