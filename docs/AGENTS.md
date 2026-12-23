# 智能体与 AI Gateway 设计（AGENTS）

> 状态说明：本文档为第三阶段的架构契约与设计基线。**第一阶段尚未实现任何真实 AI 推理、视觉识别或 RAG 检索**，仅在配置中预留了模型网关环境变量，前端 `/meta/config` 的 `ai_analysis` 与 `knowledge_base` 特性开关保持 `false`。

## 1. 设计原则（总指令约束）

1. **能力分离，绝不虚构**：文本大模型、多模态视觉模型、Embedding 向量模型分别配置、分别鉴权、分别超时。不得默认 DeepSeek 文本模型具备图像理解能力。
2. **禁止伪造结果**：禁止随机数生成发质评分，禁止把演示固定报告当作正式用户分析结果返回。模型失败/超时/返回非法 JSON 时必须进入明确的降级或失败状态并如实告知用户。
3. **知识优先于自由生成**：洗护原理、成分功效与风险必须优先引用经审核的知识库来源（RAG）与专家规则；引用需记录 `evidence` 依据。
4. **商品信息防幻觉**：严禁模型自行编造商品名称、价格、规格和购买链接。推荐商品只能来自商品库候选集，模型仅负责解释与匹配理由。
5. **隐私与合规**：头发/头皮照片与问卷属于敏感个人信息，第三方模型处理范围必须在授权协议中明确告知（`data_sharing`、`photo_processing` 等 `user_consents` 记录）。默认不将用户资料用于模型训练。

## 2. AI Gateway 分层设计（第三阶段落地）

预留目录：`app/providers/`（外部模型适配器）、`app/agents/`（角色智能体）、`app/workflows/`（状态机编排）、`app/knowledge/`（RAG 检索）、`app/tasks/`（异步任务与队列）。

```text
业务接口 / 分析任务
    │
    ▼
Workflow 显式状态机（queued → image_check → vision → retrieval → report → rule_check → done / failed）
    │
    ├─► VisionProvider     （VISION_API_BASE_URL / VISION_API_KEY / VISION_MODEL，独立多模态适配）
    ├─► TextProvider       （AI_GATEWAY_BASE_URL / DEEPSEEK_API_KEY / DEEPSEEK_TEXT_MODEL，默认优先 deepseek-v4-flash，以实际服务配置为准）
    ├─► EmbeddingProvider  （EMBEDDING_API_BASE_URL / EMBEDDING_API_KEY / EMBEDDING_MODEL / EMBEDDING_DIMENSION）
    └─► RAG Retriever      （PostgreSQL + pgvector，余弦距离 top-k + 元数据过滤 + 审核状态过滤）
```

### 适配器接口契约（建议）

- 每个 Provider 必须实现：`health_check() -> bool`、`invoke(request, timeout_s, retry_policy)`，返回结构化结果 `{content, model_id, prompt_tokens, completion_tokens, latency_ms, cost_cents, raw_id}`。
- 重试策略：仅对网络超时、5xx 和限流重试（指数退避，最多 2–3 次）；对 4xx 参数/鉴权错误立即失败。
- 输出校验：所有模型 JSON 输出使用 Pydantic Schema 严格解析；解析失败先执行一次带错误反馈的修复重试，仍失败则标记任务失败，不返回半截假数据。
- 成本与预算：每次调用写入未来的 `model_call_logs` 与 `ai_cost_records`；单次分析设置 Token 与费用预算上限，超预算中止后续模型调用并降级到规则报告。

## 3. 多智能体角色划分（规划）

| 智能体 | 输入 | 输出（结构化 Schema） | 依赖与约束 |
|---|---|---|---|
| 图像质量与视觉特征 Agent | 用户授权后的私密图片引用 + 本地质量元数据 | 头皮油脂、头屑、发丝干枯/毛躁/分叉等视觉特征及置信度、可识别区域说明 | 仅调用 `VISION_MODEL`；低置信度字段输出 `unknown` 而非猜测；不写医学诊断 |
| 问卷画像 Agent | 9 步问卷答案（发质/烫染/洗护频率/头皮感受/预算/香型禁忌） | 结构化用户诉求与约束标签 | 纯规则提取，不调用视觉模型；与视觉结论冲突时记录矛盾标记并提示 |
| 知识检索 Agent | 特征标签 + 成分/禁忌约束 | 知识片段 ID 列表、来源文献、审核状态 | 只检索 `published`/审核通过的 chunk；无匹配时返回空集，不编造出处 |
| 洗护方案 Agent | 视觉特征 + 问卷画像 + RAG 证据 + 专家规则 | 洗护频次、水温、手法、成分建议/避雷清单（带来源与解释） | 不输出药品/医疗疗效承诺；避免「最」「根治」「医用」等绝对化违规词 |
| 商品解释 Agent（第四阶段协同） | 推荐算法筛选后的真实候选商品（含真实成分表/价格） | 每个入选商品的匹配点、注意点、使用建议 | **不能新增或修改商品列表、价格和链接**；无候选商品时返回空列表并解释 |
| 安全合规审核 Agent / 规则器 | 最终报告草稿 | 通过 / 驳回原因（绝对化用语、医疗宣称、无依据功效、矛盾建议） | 硬规则优先于大模型；不通过则退回修订或降级到安全模板 |

## 4. 模型配置环境变量（第一阶段已预留）

- 文本：`AI_GATEWAY_BASE_URL`、`DEEPSEEK_API_KEY`、`DEEPSEEK_TEXT_MODEL=deepseek-v4-flash`（模型 ID、接口能力与参数以实际服务商配置为准）。
- 视觉：`VISION_API_BASE_URL`、`VISION_API_KEY`、`VISION_MODEL`（默认空，未配置时视觉接口必须返回未配置错误）。
- Embedding：`EMBEDDING_API_BASE_URL`、`EMBEDDING_API_KEY`、`EMBEDDING_MODEL`、`EMBEDDING_DIMENSION=1024`。
- 后台模型管理（模型切换、预算、超时配置）属于后续阶段，届时配置存入数据库系统设置并由管理员权限 `agents:manage` / `settings:manage` 保护。
