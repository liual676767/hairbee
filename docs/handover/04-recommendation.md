# 04-recommendation.md · 第四阶段（推荐引擎 / 四大专业知识库 / 商品数据库）交接文档

- 任务：发小蜜 HairBee 第四阶段 —— 四大专业知识库 + 商品数据库、PostgreSQL + pgvector 混合检索、完整数据管道、推荐引擎（硬规则过滤 / 向量召回 / 多维加权排序 / 多样性控制 / 个性化解释 / 成分排除 / 预算控制 / 商品对比 / 用户反馈）
- 对应建议分支：`feature/04-recommendation`（本任务在独立工作区执行，未创建 Git 分支，见第 14 节）
- 文档维护范围：仅本文件（`docs/handover/04-recommendation.md` 由第四阶段任务维护）

---

## 1. 已完成功能

### 1.1 双库建设
- **商品数据库**（`reco_products` 及关联表）：31 条演示商品（12 个虚构演示品牌、5 个品类：shampoo / conditioner / scalp_serum / hair_mask 等），每条包含价格（分）、净含量、适用发质/头皮、功效标签、free-from 声明、香精等级、刺激风险、注意事项标签、宣称类型、注册信息、使用方法、注意事项、全成分表（有序，含 INCI、功能标注、核心成分标记、规范成分组）。
- **四大专业知识库**（`reco_kb_documents` / `reco_kb_chunks`）：
  1. `ingredient` 成分知识库（20 篇）
  2. `scalp_hair` 头皮与发质护理知识库（11 篇）
  3. `regulation` 法规与合规知识库（10 篇）
  4. `care_routine` 洗护方法与功效证据知识库（12 篇）
  - 共 53 篇、95 个分块（180 字 / 重叠 40 字），每篇均带来源依据 `source_citation` 与核验说明。

### 1.2 PostgreSQL + pgvector 混合检索
- 向量召回：`reco_product_embeddings` / `reco_kb_chunk_embeddings` 使用 `vector(1024)` 列 + HNSW（`vector_cosine_ops`）索引，SQL 侧 `ORDER BY embedding <=> query::vector LIMIT k`。
- 词法召回：PostgreSQL 内置 `ILIKE` 子串匹配（参数化）+ `to_tsvector('simple')` / GIN 索引。
- 混合融合：RRF（k=60，`Σ 1/(60+rank)`），按本轮候选最高分归一化到 [0,1]。
- Embedding 适配器（`app/recommendation/embeddings.py`）：
  - `local_hash`：本地字符 n-gram 特征哈希向量（1024 维、确定性、**非语义**，`semantic=false`、`is_demo_vector=true`），用于离线演示与单元测试，所有响应与入库记录均带标注与 `LOCAL_HASH_DEMO_VECTOR_NON_SEMANTIC` 降级原因；
  - `openai_compatible`：真实 Embedding 模型适配器（OpenAI 兼容 `/embeddings`，默认阿里云百炼 `text-embedding-v3`），未配置 KEY 时抛 `RECO_EMBEDDING_NOT_CONFIGURED`，绝不伪造向量；
  - 未配置/调用失败/索引缺失时显式降级为词法召回（`degraded=true`）。

### 1.3 完整数据管道（`pipeline.py` / `cleaning.py` / `review.py` / `indexing.py`）
- **导入**：支持 `.jsonl/.json/.csv`，按批次记录 `reco_pipeline_runs`；相同 `version_tag` + 相同内容幂等重放，同标签不同内容报冲突（版本不可变）。
- **清洗**：去 HTML、全角数字/字母→半角（保留中文标点）、空白压缩、价格字符串→分、数组/字符串枚举归一化、成分字符串解析与去重、枚举校验、文本截断、内容哈希、`search_text` 生成；无法修复的记录带稳定错误码进入 `stats.cleaning.rejected`（不丢弃审计）。
- **分块**：句子感知贪心分块（默认 180 字 / 重叠 40 字，超长单句硬切，确定性输出），保存 `section_path`、`char_count`、`content_hash`。
- **向量化**：商品级向量（商品文档整体）+ 分块级向量（知识库），记录 `provider/model/dimension/semantic/is_demo_vector/content_hash`。
- **审核**：自动规则（违禁/绝对化用语、特殊化妆品宣称与注册核验、free-from 与成分表矛盾、香精等级矛盾、数据完整性警告、知识文档来源/分块检查）给出 `suggested_decision` 与 `issues`；审核记录 `pending → approved / rejected / needs_changes`，**必须审核人显式落库**（记录 reviewer、note、时间）；审核通过才会在发布后被检索/推荐。
- **版本管理**：`reco_dataset_versions`（product / knowledge 两条版本线）`draft → in_review → published → archived`；发布为原子操作（归档旧当前版本 + 切换当前版本 + 重建索引 + `index_version+1`）；`publish_gate` 要求无 pending 且至少 1 条 approved；支持回滚到曾发布版本（不删除任何数据）。
- **索引更新**：`IndexManager.rebuild()` 刷新 `search_vector`、`REINDEX`（GIN + HNSW）并更新 `reco_index_meta`（`index_version` 递增，用于缓存失效与可追溯）。

### 1.4 推荐引擎（`engine.py` 编排，全部特性均有实现与测试）
- **硬性规则过滤**（`filters.py`）：合规门禁（未审核/未上架/特殊宣称未核验）、品牌与品类排除、年龄限制（<18 排除 age_min≥18）、成分排除（支持俗称/INCI/别名组：硅油→聚二甲基硅氧烷类、香精/Parfum、酒精、硫酸盐、水杨酸、尼泊金酯、MIT/CMIT、OCT、咖啡因、神经酰胺、泛醇等 23 个规范组）、特殊人群保守规则（孕期/哺乳期自动排除水杨酸/酮康唑及 `pregnancy_consult` 产品；头皮损伤排除 `open_wound_avoid`）、高敏感排除高刺激/高香精、需就医信号仅保留温和低刺激产品、严格/弹性预算；每条排除带结构化 `code/message/detail` 写入 trace。
- **向量召回**（`recall.py`）：画像→查询关键词（目标标签扩展、头皮/发质/头屑/瘙痒/敏感/染烫/偏好成分/备注），在“通过硬过滤的 allowed_ids”内做 pgvector 余弦召回 + 词法召回 + RRF；记录向量/词法名次、相似度、命中关键词数、RRF 分与降级状态。
- **多维加权排序**（`scoring.py`）：9 个维度 —— 功效匹配 0.28、头皮适配 0.18、发质适配 0.10、安全与温和 0.12、成分偏好 0.08、预算匹配 0.08、历史反馈 0.03、语义/检索相关 0.08、信息完整度 0.05；每维输出 `score∈[0,1] / weight / weighted_score / reasons / evidence`，权重可请求级覆盖并自动归一化（非法权重报 `RECO_WEIGHTS_INVALID`）。
- **商品多样性控制**（`diversity.py`）：品牌上限（默认 1）、品类上限（默认 2）、成分 Jaccard 相似度抑制（默认 0.85）；候选不足时按轮次放宽并记录 `relaxed`，跳过项带原因写入 `diversity.skipped`。
- **个性化推荐解释**（`explainer.py`）：确定性模板，由数据库字段 + 维度证据 + 画像生成；每条推荐输出 `why_recommended`（功效/头皮与发质/成分偏好/安全与预算/混合检索/综合排序公式）、`matched_factors`、`cautions`、`demo_notice`；不调用文本大模型，不生成库外信息。
- **商品成分排除**：见硬过滤“成分排除”，并支持 `excluded_ingredients` 俗称别名解析；返回命中成分明细（如 `硅油→聚二甲基硅氧烷`）。
- **用户预算控制**：`budget_mode=strict`（默认）超上限硬排除；`flexible` 保留并在 `price_fit` 扣分；`budget_min` 用于区间匹配；`price_fit` 依据说明在预算内/低于区间/超出比例。
- **商品对比**（`comparison.py`）：2–4 款当前已发布且审核通过的商品（支持 UUID 或 product_uid），输出属性差异表、共有/独有效能与成分、成分两两 Jaccard、价格/每 100ml 价、温和度、功效数结论；传入 `profile` 时按 7 个可比维度加权给出 `profile_score`、各维度胜者与 `overall_winner`；对违反画像硬规则的商品给出 `hard_rule_warnings`；库外/未审核商品直接 404。
- **用户反馈记录**（`feedback.py`）：`like / dislike / not_suitable / irritation / purchased / would_repurchase / neutral` + 1–5 评分 + 原因标签 + 评论；可关联 `recommendation_id`（校验商品是否在该次推荐中、缺省 user_key 继承推荐归属）；反馈按特征（品牌/品类/功效/成分组）聚合为亲和度，仅通过 `feedback_affinity` 维度（默认权重 0.03）影响后续推荐。
- **推荐结果 100% 来自商品数据库**：查询强制 `当前已发布版本 + review_status='approved' + is_active=TRUE`；召回/评分/解释只操作该快照；写出前做不变量校验（任一推荐商品 ID 不在快照中即抛 `RuntimeError` 拒绝返回）；空库/未发布版本抛 `RECO_ENGINE_NOT_READY`，无符合条件商品时返回空推荐而非编造；`data_policy` 字段随响应返回。

### 1.5 独立演示商品数据集与演示标识
- 31 条演示商品（`data/demo/recommendation/products.v1.jsonl`），全部 `is_demo=true`、`data_source=synthetic_demo_dataset_v1`、品牌带“（虚构演示品牌）”、`purchase_url=NULL`（数据库 CHECK 约束 `ck_reco_demo_product_no_purchase_url`）。
- 其中 2 条为审核拦截样本：`DEMO-P-016`（“防脱”特殊化妆品宣称 + 占位注册号 → `SPECIAL_CLAIM_UNVERIFIED` 拒绝）、`DEMO-P-031`（“根治/国家级/100%”违禁文案 → `PROHIBITED_ADVERTISING_TERM` 拒绝）；均不进入推荐，但保留在库中可审计。
- 演示声明贯穿：商品 `demo_notice`、数据集 `DATASET_MANIFEST.json`、`DATASET_MANIFEST.json` 同级 `products_dirty_edgecases.jsonl`（10 条脏数据样例）、响应 `dataset.demo_banner`、`meta.embedding.notice`、状态接口 `demo_data_notice`、报告文档。
- **未生成任何真实品牌成分、价格、功效或购买链接**；成分表使用通用 INCI 名与通用功能标注，配方顺序/添加量均为虚构。

### 1.6 默认演示数据（已写入本地共享库 `hairbee`，见第 4 节）
- `knowledge-2026.12-v1`（published，53 文档 / 95 分块，53/53 approved，审核人 `demo-seed-reviewer`，发布人 `demo-seed`）。
- `demo-products-2026.12-v1`（published，31 商品：29 approved / 2 rejected，审核人/发布人同上）。
- 索引元数据：product `index_version=1`、knowledge `index_version=1`。

---

## 2. 新增文件清单

> 全部为本任务新增，未改动任何其他任务已有文件。路径相对工作区根 `hairbee/`。

### 2.1 业务代码（`services/api/app/recommendation/`，26 个文件）
| 文件 | 职责 |
|---|---|
| `__init__.py` | 包入口、导出 ENGINE_VERSION |
| `config.py` | `RecoSettings`（`RECO_*` 环境变量）、项目路径 |
| `constants.py` | 受控词表、23 个成分别名组、9 维度默认权重、禁止词/特殊宣称词、演示声明文案 |
| `errors.py` | 稳定业务错误码 431xx 与 `RecoError` 体系 |
| `utils.py` | 文本归一化、哈希、余弦/Jaccard、vector 字面量、价格转换、分块 `chunk_text` |
| `db.py` | `RecoDatabase`（SQLAlchemy 2.x + psycopg3）、增量迁移执行器（checksum 校验）、健康信息 |
| `cleaning.py` | 商品/知识文档清洗、成分解析、search_text 生成、clean 错误码 |
| `embeddings.py` | `LocalHashEmbedder`（非语义演示）/ `OpenAICompatibleEmbedder`（真实模型适配器）/ `build_embedder` |
| `review.py` | 自动审核规则、审核队列、决策落库、批量确认建议、发布门禁 |
| `indexing.py` | `IndexManager`：search_vector 刷新、REINDEX、`reco_index_meta` |
| `pipeline.py` | `PipelineService`：导入→清洗→分块→向量化→审核建议→发布/回滚→摘要与详情 |
| `repository.py` | `RecoRepository`：版本/商品/知识库向量与词法查询、反馈历史 |
| `filters.py` | 硬性规则过滤与排除原因、有效排除项解析（含俗称别名） |
| `recall.py` | 画像查询构造、向量+词法召回、RRF 融合与降级记录 |
| `scoring.py` | 权重归一化、画像上下文、9 维度评分与依据 |
| `diversity.py` | 多样性控制器（品牌/品类/成分 Jaccard 与放宽审计） |
| `explainer.py` | 商品公开视图、匹配点、`why_recommended` 解释生成 |
| `feedback.py` | 反馈落库、反馈统计、亲和度计算 |
| `comparison.py` | 商品对比与结论 |
| `knowledge_search.py` | 知识库概览与混合检索 |
| `engine.py` | `RecommendationEngine`：推荐编排、持久化、缓存、状态、不变量校验 |
| `cache.py` | Redis 缓存（protocol=2）、内存缓存、空缓存 |
| `schemas.py` | Pydantic 请求模型（`UserProfile` / `RecommendationOptions` / `RecommendationRequest` / `CompareRequest` / `FeedbackCreate` / 管理端请求） |
| `deps.py` | 运行期单例、`require_admin`（X-Admin-Token，fail-closed） |
| `api.py` | FastAPI 路由（`/api/v1` 用户端 + `/api/v1/admin/recommendation` 管理端） |
| `standalone.py` | 独立运行入口 `create_app()` / `app`，统一响应/异常/请求 ID 中间件 |

### 2.2 数据库迁移
- `services/api/migrations/reco/0001_reco_init.sql`

### 2.3 脚本（`services/api/scripts/`）
- `reco_migrate.py`：增量迁移（`--status` 可查看状态）
- `reco_build_demo_dataset.py`：生成演示商品与脏数据样例、`DATASET_MANIFEST.json`
- `reco_build_knowledge_dataset.py`：生成四大知识库 JSONL 与 `MANIFEST.json`
- `reco_seed_demo.py`：一键初始化（迁移→导入知识库→审核确认→发布→导入商品→审核确认→发布）
- `reco_persona_report.py`：生成 5 个用户画像的匹配过程/维度得分/推荐依据报告

### 2.4 数据集
- `data/demo/recommendation/products.v1.jsonl`（31 条）
- `data/demo/recommendation/products_dirty_edgecases.jsonl`（10 条脏数据样例）
- `data/demo/recommendation/DATASET_MANIFEST.json`
- `data/knowledge/recommendation/ingredients.jsonl`（20）/ `scalp_hair.jsonl`（11）/ `regulation.jsonl`（10）/ `care_routine.jsonl`（12）/ `MANIFEST.json`

### 2.5 测试（`services/api/tests/recommendation/`，13 个文件，124 个用例）
`conftest.py`、`test_cleaning.py`(16)、`test_embeddings.py`(8)、`test_pipeline.py`(11)、`test_recall.py`(7)、`test_filters.py`(11)、`test_scoring.py`(13)、`test_diversity.py`(7)、`test_engine.py`(20)、`test_comparison.py`(6)、`test_feedback.py`(6)、`test_knowledge_search.py`(7)、`test_api.py`(12)

### 2.6 配置 / 交付文档
- `services/api/requirements-recommendation.txt`
- `services/api/.env.recommendation.example`
- `docs/recommendation/phase4_persona_match_report.md`（画像匹配过程与依据报告）
- `docs/recommendation/phase4_persona_traces.json`（5 个画像完整 trace）
- `docs/recommendation/phase4_test_results.txt`（pytest `-v` 原始输出）
- `docs/handover/04-recommendation.md`（本文件）

---

## 3. 修改文件清单

### 3.1 共享文件修改记录：**无**
本任务**未修改**任何已有共享文件，具体包括但不限于：
- 未修改 `services/api/app/config.py`、`models.py`、`db.py`、`errors.py`、`main.py`、`api/router.py`、`runtime.py`（第四阶段配置与错误码均在独立包 `app/recommendation/` 内实现，表模型以独立 SQL 迁移维护，不写入共享 `Base.metadata`）
- 未修改 `services/api/requirements.lock.txt`（新增依赖单独列于 `requirements-recommendation.txt`）
- 未修改 `.env` / `.env.example`（新增变量列于 `.env.recommendation.example`，均为 `RECO_` 前缀）
- 未修改 `app/ai/*`（第三阶段）、`app/user_center/*`（第五阶段）、`apps/web/*`（前端）等任何其他任务文件

### 3.2 环境级变更（非源码文件）
- 在工作区 `.venv` 安装：`psycopg[binary]==3.3.10`、`pgvector==0.5.1`、`redis==8.2.1`（及其传递依赖 `tzdata==2026.6`）。
- 在共享开发库 `hairbee` 的 `public` schema 增量创建 `reco_*` 表/索引并写入演示数据（详见第 4 节，均为增量、无破坏性操作）。

---

## 4. 数据库变更清单

### 4.1 迁移脚本
- `services/api/migrations/reco/0001_reco_init.sql`（checksum 记录在 `reco_schema_migrations`，禁止篡改历史脚本）
- 依赖扩展：`vector`（pgvector 0.6.2，已在 `hairbee` 库中存在）；**不依赖 `pg_trgm`**（当前嵌入式 PostgreSQL 实例 `C:/Users/18718/AppData/Local/HairBee/pg` 的 extension 目录仅提供 `vector`，未包含 `pg_trgm`；词法召回改用内置 `ILIKE` 参数化匹配 + `to_tsvector('simple')`/GIN）。
- 仅执行 `CREATE EXTENSION IF NOT EXISTS vector`、`CREATE TABLE IF NOT EXISTS`、`CREATE INDEX IF NOT EXISTS`；无 `DROP/ALTER/DELETE` 其他模块对象。

### 4.2 新增表（13 张 `reco_*`，全部位于 `hairbee.public`）
| 表 | 用途 | 关键约束/索引 |
|---|---|---|
| `reco_schema_migrations` | 迁移版本与校验和 | PK version |
| `reco_dataset_versions` | 数据集版本（product/knowledge） | UNIQUE(dataset_type, version_tag)；部分唯一索引 `uq_reco_dataset_versions_current`（每类型仅一个 current） |
| `reco_products` | 商品主表（每版本快照） | UNIQUE(dataset_version_id, product_uid)；CHECK 演示商品 `purchase_url IS NULL`；索引 version/status、brand_code、category、price、`search_text` GIN(tsvector) |
| `reco_product_ingredients` | 有序成分表 | UNIQUE(product_id, position)；canonical_group、lower(inci_name) 索引；ON DELETE CASCADE |
| `reco_product_embeddings` | 商品级向量 `vector(1024)` | UNIQUE(product_id, provider, model)；HNSW `ix_reco_product_embeddings_hnsw`（vector_cosine_ops） |
| `reco_kb_documents` | 知识库文档 | UNIQUE(dataset_version_id, doc_uid)；kb_code CHECK（4 个库） |
| `reco_kb_chunks` | 知识库分块 | UNIQUE(document_id, chunk_index)；`search_vector` GIN |
| `reco_kb_chunk_embeddings` | 分块向量 `vector(1024)` | UNIQUE(chunk_id, provider, model)；HNSW `ix_reco_kb_chunk_embeddings_hnsw` |
| `reco_review_records` | 审核记录 | UNIQUE(dataset_version_id, target_type, target_ref)；decision/建议/问题/审核人/时间 |
| `reco_index_meta` | 索引元数据（每类型一行） | UNIQUE(dataset_type)；index_version/detail |
| `reco_pipeline_runs` | 管道运行日志 | (dataset_type, started_at desc) 索引 |
| `reco_recommendations` | 推荐请求/响应快照 | user_key+created_at、request_hash 索引 |
| `reco_feedback` | 用户反馈 | user_key+created_at、product_id 索引；action/rating CHECK |

### 4.3 当前开发库数据状态（`hairbee`，已由 `reco_seed_demo.py` 初始化）
| 项 | 值 |
|---|---|
| 版本 | `knowledge-2026.12-v1`（id=5, published, current）；`demo-products-2026.12-v1`（id=6, published, current） |
| 商品 | 31 条（approved 29 / rejected 2），成分 366 条，商品向量 31 条 |
| 知识库 | 53 篇文档（ingredient 20 / scalp_hair 11 / regulation 10 / care_routine 12），95 个分块，95 条分块向量 |
| 审核记录 | 84 条 = 商品 29 approved + 2 rejected（DEMO-P-016 / DEMO-P-031）+ 知识文档 53 approved；`pending=0` |
| 索引 | product `index_version=1`、knowledge `index_version=1`，41 个含 `reco` 的索引 |
| 推荐快照 | 6 条（5 条来自画像报告 + 1 条联调） |
| 其他模块表 | 未改动（`hairbee` 库内非 `reco_*` 表数量保持不变，如 Phase1 的 users 等 14 张表） |

### 4.4 测试数据库隔离
- 测试使用既有独立库 `hairbee_test`（不触碰 `hairbee`）：每个 pytest 会话创建随机 schema `reco_test_<8hex>`，连接参数 `options=-csearch_path=<schema>,public`，在该 schema 内执行同一份迁移并完成全部测试，会话结束仅 `DROP SCHEMA ... CASCADE` 清理本会话 schema（已验证运行后 `hairbee_test` 中无 `reco_*` 表与 schema 残留）。
- 若需重建演示库：`reco_seed_demo.py` 对已发布同标签版本幂等跳过；如需从零开始，仅可清理本模块自有 `reco_*` 表数据后重新执行（勿删除其他模块表）。

---

## 5. API 接口清单

- 统一前缀：`/api/v1`；统一响应：`{"code": 0, "message": "ok", "data": ..., "request_id": "..."}`；失败：`{"code": <431xx>, "message": "...", "data": null, "request_id": "...", "detail": {"error_key": "...", ...}}`；响应头回写 `X-Request-Id`。
- 身份认证：
  - 用户端接口：本阶段**匿名可用**（`user_key` 由请求体/查询参数提供，默认 `anonymous`）；合并后接入基础域/用户中心 JWT，并由网关注入真实用户标识。
  - 管理端接口（`/api/v1/admin/recommendation/*`）：**必须**携带 `X-Admin-Token` 请求头，与环境变量 `RECO_ADMIN_TOKEN` 恒定时间比对；未配置时 fail-closed 返回 503（`43112 / RECO_ADMIN_TOKEN_NOT_CONFIGURED`），缺失/错误返回 401（`43113 / RECO_ADMIN_UNAUTHORIZED`）。
- 错误码：`43101` 参数/业务校验失败（含 `RECO_VALIDATION_FAILED`、`RECO_WEIGHTS_INVALID`、`RECO_COMPARE_INVALID_ARGS`、`RECO_SOURCE_*`、`RECO_KB_QUERY_INVALID`、`RECO_KB_CODE_INVALID` 等）；`43102` 引擎未就绪（`RECO_ENGINE_NOT_READY`）；`43103` 资源不存在；`43106` Embedding 未配置；`43108` 状态冲突（含 `RECO_VERSION_TAG_CONFLICT`、`RECO_VERSION_LOCKED`、`RECO_VERSION_STATE_INVALID`）；`43109` 发布被阻断；`43112/43113` 管理鉴权；`43404/43405` 路由不存在/方法不允许；`43999` 未捕获异常。

### 5.1 用户端 / 元信息
| 方法 | 路径 | 鉴权 | 输入参数 | 输出 data（摘要） | 异常状态 |
|---|---|---|---|---|---|
| GET | `/api/v1/recommendation/meta/status` | 无 | — | 模块/引擎版本、数据库与 pgvector 信息、缓存状态、Embedding 模式与降级说明、商品/知识库当前版本与计数、9 维度默认权重、演示声明、data_policy | 200（DB 异常时 `database.connected=false` 仍在 data 中） |
| GET | `/api/v1/recommendation/meta/dimensions` | 无 | — | `dimensions[]`、权重公式、多样性默认参数 | — |
| POST | `/api/v1/recommendations` | 无（user_key） | JSON `RecommendationRequest`：`user_key`(≤80)、`profile`（兼容第三阶段问卷字段 + `budget_min/budget_max/excluded_ingredients/preferred_ingredients/excluded_brands/excluded_categories/free_from_preferences/diagnosis_notes/notes`）、`options{limit 1–10, budget_mode strict\|flexible, weights{}, max_per_brand, max_per_category, similarity_threshold, include_trace, use_cache}` | `recommendation_id`、`recommendations[]`（rank、product（含 ingredients、demo_notice、purchase_url=null）、final_score、`dimension_scores[9]`（key/label/weight/score/weighted_score/reasons/evidence）、`top_dimensions`、`matched_factors`、`why_recommended`、`cautions`、`recall`、`demo_notice`）、`trace{request, profile_effective, hard_filter{...,exclusions[]}, recall{...}, scoring{candidates[]}, diversity{...}, notices}`、`data_policy`、`dataset`、`profile_summary`、`meta{latency_ms, cache, embedding, vector_mode, degraded, degraded_reasons, weights_normalized}` | 201；422 `43101`（`RECO_VALIDATION_FAILED` / `RECO_WEIGHTS_INVALID`）；409 `43102`（`RECO_ENGINE_NOT_READY`，商品库未发布） |
| GET | `/api/v1/recommendations` | 无 | `user_key?`、`limit?`(1–100, 默认 20) | `{items:[{recommendation_id,user_key,dataset_version_id,index_version,created_at,top_products[]}], total}` | 422（参数） |
| GET | `/api/v1/recommendations/{recommendation_id}` | 无 | 路径 UUID | `{recommendation_id,user_key,dataset_version_id,index_version,engine_version,created_at,response}`（完整快照） | 404 `43103 RECO_RECOMMENDATION_NOT_FOUND`；404 `RECO_ROUTE_NOT_FOUND`(非 UUID 路径不匹配时) |
| GET | `/api/v1/products` | 无 | `category, brand_code, efficacy, free_from, min_price, max_price, keyword, page(≥1), page_size(1–100)` | `{items:[public_product 摘要（不含成分明细）], page, page_size, total, has_more, dataset, demo_notice, data_policy}`；仅当前已发布且 approved | 422（参数） |
| GET | `/api/v1/products/{product_id}` | 无 | 路径：UUID 或 `product_uid`（如 `DEMO-P-001`） | `{product（完整公开视图，含 ingredients、cautions_tag_labels、demo_notice、purchase_url:null）, dataset, demo_notice}` | 404 `43103 RECO_PRODUCT_NOT_FOUND`（不存在/未审核/已拒绝均不可见） |
| POST | `/api/v1/products/compare` | 无 | `{product_ids:[2–4 个 UUID 或 product_uid], profile?, user_key?}` | `{compared, products[]（{public_product, profile_score?, profile_dimension_scores?, profile_weight_note?, hard_rule_warnings[]}), diff{rows[], shared_efficacy, shared_free_from, shared_ingredients, pairwise_ingredient_jaccard}, verdict{cheapest, lowest_price_per_100ml, most_gentle, most_efficacy_tags, dimension_winners?, best_profile_match?, overall_winner, overall_note}, demo_notice, data_policy}` | 422 `43101 RECO_COMPARE_INVALID_ARGS`；404 `43103 RECO_PRODUCT_NOT_FOUND`（`detail.missing` 列出缺失/未审核项）；409 `43102` 无已发布版本 |
| POST | `/api/v1/feedback` | 无（user_key） | `{recommendation_id?, user_key?, product_id?, product_uid?, action(like\|dislike\|not_suitable\|irritation\|purchased\|would_repurchase\|neutral), rating? 1–5, reason_tags[]≤10, comment≤500}` | `{id, recommendation_id, user_key, product_id, product_uid, product_name, action, action_label, rating, reason_tags, comment, in_recommendation, created_at}` | 201；422 `43101`；404 `43103 RECO_PRODUCT_NOT_FOUND` / `RECO_RECOMMENDATION_NOT_FOUND` |
| GET | `/api/v1/feedback` | 无 | `user_key?`, `limit?`(1–200) | `{items[], total, stats{user_key, by_action, total}}` | 422 |
| GET | `/api/v1/knowledge/bases` | 无 | — | `{published, dataset?, bases[{kb_code,label,documents,chunks}], embedding}` | 200（未发布时 `published=false` 且计数为 0） |
| GET | `/api/v1/knowledge/search` | 无 | `q`(2–200 必填)、`kb_code?`(ingredient/scalp_hair/regulation/care_routine)、`top_k?`(1–20, 默认 6) | `{query, kb_code, keywords, top_k, results[{chunk_id, doc_uid, kb_code, kb_label, title, section_path, content, tags, source_citation, verification_note, is_demo, rrf_score, rrf_norm, vector_rank, vector_similarity, lexical_rank, keyword_hits, sources}], retrieval{mode, degraded, degraded_reasons, notice, vector{...}, lexical{...}, fusion, embedding}, dataset, notice}` | 422 `43101`（`RECO_KB_QUERY_INVALID` / `RECO_KB_CODE_INVALID` / 参数）；409 `43102`（知识库未发布） |

### 5.2 管理端（`/api/v1/admin/recommendation`，全部需要 `X-Admin-Token`）
| 方法 | 路径 | 输入参数 | 输出 data（摘要） | 异常状态 |
|---|---|---|---|---|
| POST | `/datasets/import` | `{dataset_type: product\|knowledge, version_tag, sources?[], notes?}`；缺省 product→`data/demo/recommendation/products.v1.jsonl`，knowledge→`data/knowledge/recommendation/` 目录（自动忽略 `*manifest*`） | `{idempotent_replay, version, review_summary}`（导入后状态 `in_review`，待审核） | 201；422 `43101`（`RECO_SOURCE_NOT_FOUND`/`RECO_SOURCE_INVALID`/`RECO_NO_CLEAN_RECORDS`/`RECO_VERSION_TAG_REQUIRED`）；409 `43108 RECO_VERSION_TAG_CONFLICT` |
| GET | `/datasets` | `dataset_type?` | `{items:[version summary], total}` | 200 |
| GET | `/datasets/{version_id}` | 路径 id | `{version, review_summary, counts, index_meta}` | 404 `43103 RECO_DATASET_NOT_FOUND` |
| GET | `/datasets/{version_id}/reviews` | `decision?`(pending/approved/rejected/needs_changes) | `{version, summary, records[]（含 auto_checks、issues、suggested_decision、reviewer、decided_at）}` | 404 |
| POST | `/reviews/{record_id}/decision` | `{decision: approved\|rejected\|needs_changes, reviewer, note?}` | 审核结果与审核人 | 422 `43101`（`RECO_REVIEW_DECISION_INVALID`/`RECO_REVIEWER_REQUIRED`）；404 `RECO_REVIEW_NOT_FOUND`；409 `43108 RECO_VERSION_LOCKED`（已发布版本不可改） |
| POST | `/datasets/{version_id}/reviews/apply-suggestions` | `{reviewer, note?}` | `{version_id, applied, by_decision, reviewer}` | 422；404；409 `RECO_VERSION_LOCKED` |
| POST | `/datasets/{version_id}/publish` | `{actor?}`（默认 `system`） | `{already_published, version, index{index_version,status,detail}, review_gate{by_decision,approved}}`；同一事务归档旧当前版本、切换当前、重建索引 | 409 `43109 RECO_PUBLISH_BLOCKED`（仍有 pending 或无 approved）；409 `43108 RECO_VERSION_STATE_INVALID`；404 |
| POST | `/datasets/{version_id}/rollback` | `{actor?}`（对“目标版本”调用） | `{already_current, version, index}`；仅可回滚到 published/archived 版本，不删除数据 | 409 `43108 RECO_ROLLBACK_TARGET_INVALID`；422 `43101 RECO_ROLLBACK_TYPE_MISMATCH`；404 |
| POST | `/indexes/rebuild` | query `dataset_type`, `actor?` | `{dataset_type, dataset_version_id, index_version, status, detail}`（作用于当前已发布版本） | 404 `RECO_DATASET_NOT_FOUND`；422 |
| GET | `/pipeline-runs` | `dataset_type?`, `limit?` | `{items:[{id,dataset_type,dataset_version_id,operation,status,actor,stats,error_message,started_at,finished_at}], total}` | 200 |

### 5.3 独立运行方式（不改动主入口）
```bash
cd services/api
# 1) 迁移 + 初始化演示数据集（幂等）
../../.venv/Scripts/python.exe scripts/reco_seed_demo.py
# 2) 启动独立推荐服务（默认 http://127.0.0.1:8004）
RECO_ADMIN_TOKEN=dev-admin-token ../../.venv/Scripts/python.exe -m uvicorn app.recommendation.standalone:app --host 127.0.0.1 --port 8004
```

### 5.4 请求/响应示例（节选，基于真实演示数据）
```bash
curl -s -X POST http://127.0.0.1:8004/api/v1/recommendations \
  -H "Content-Type: application/json" \
  -d '{"user_key":"demo-p1","profile":{"hair_type":"straight_fine","scalp_oiliness":"oily","dandruff":"none","scalp_itching":"none","scalp_sensitivity":"none","hair_loss":"none","chemical_treatment":["none"],"warning_signs":["none"],"care_goals":["oil_control","volume"],"fragrance_preference":"no_preference","special_conditions":["none"],"budget_max":60,"excluded_ingredients":["硅油"]},"options":{"limit":3,"budget_mode":"strict"}}'
```
```json
{
  "code": 0, "message": "ok", "request_id": "…",
  "data": {
    "recommendation_id": "…",
    "dataset": {"product_version_id": 6, "version_tag": "demo-products-2026.12-v1", "index_version": 1, "is_demo_dataset": true, "demo_banner": "当前商品数据来自独立演示数据集 synthetic_demo_dataset_v1：…"},
    "data_policy": {"all_results_from_product_db": true, "source_table": "reco_products", "approved_only": true, "candidate_pool_size": 29, "allowed_after_hard_filter": 8, "returned_count": 3, "returned_ids_verified_in_db": true, "llm_generated_products": false},
    "recommendations": [{
      "rank": 1,
      "product": {"product_uid": "DEMO-P-001", "name": "岚序 净澈控油蓬松洗发水", "brand": "岚序（虚构演示品牌）", "price_yuan": 59.0, "price_cents": 5900, "is_demo": true, "purchase_url": null, "demo_notice": "演示数据：本商品为虚构演示样本，…"},
      "final_score": 0.9102,
      "dimension_scores": [{"key": "efficacy_match", "label": "功效匹配", "weight": 0.28, "score": 1.0, "weighted_score": 0.28, "reasons": ["功效标签命中你的护理目标：控油、蓬松丰盈", "核心成分佐证：水杨酸、锌PCA…"], "evidence": {"…": "…"}}],
      "why_recommended": ["【功效匹配】…", "【头皮与发质】…", "【安全与预算】…", "【混合检索】…", "【综合排序】加权得分 0.9102（…），多样性重排后位列第 1 名"],
      "matched_factors": [{"factor": "发质", "message": "你的发质「细软直发」在商品适用发质范围内"}],
      "cautions": ["头皮有破损、伤口或明显炎症时避免使用", "孕期或哺乳期使用前请咨询医生", "…", "演示数据：…"]
    }],
    "trace": {"hard_filter": {"total_approved": 29, "allowed": 8, "excluded": 21, "by_reason": {"BUDGET_EXCEEDED": 19, "INGREDIENT_EXCLUDED": 5}, "exclusions": ["…"]}, "recall": {"vector": {"status": "ok", "provider": "local_hash", "semantic": false, "returned": 8}, "lexical": {"returned": 8}, "recalled": 8, "degraded": true, "degraded_reasons": ["LOCAL_HASH_DEMO_VECTOR_NON_SEMANTIC"]}, "scoring": {"candidates": ["…9 维得分…"]}, "diversity": {"skipped": ["…"]}, "notices": []},
    "meta": {"cache": "miss", "degraded": true, "vector_mode": "ok", "recall_grade": "演示/降级（非语义向量）", "weights_normalized": true}
  }
}
```
> 注：以上数值取自 `docs/recommendation/phase4_persona_traces.json`（P1 画像实际运行结果）；不同画像/不同版本数据的数值以现场运行与报告为准。

---

## 6. 新增依赖及版本

| 依赖 | 版本 | 用途 | 说明 |
|---|---|---|---|
| `psycopg[binary]` | `3.3.10`（含 `psycopg-binary==3.3.10`、`tzdata==2026.6`） | PostgreSQL 驱动（SQLAlchemy `postgresql+psycopg://`） | 原工作区 `.venv` 未包含，已安装 |
| `pgvector` | `0.5.1` | Python 侧 pgvector 生态包（本实现 SQL 侧用 `vector` 字面量 + `::vector` 转换，不依赖其 ORM 适配） | 已安装，保持与基础设施版本一致 |
| `redis` | `8.2.1` | 推荐结果缓存（Redis 56379） | 已安装；服务端为旧版 Redis，客户端显式 `protocol=2` |
| 已有：`SQLAlchemy 2.1.10` / `FastAPI 0.168.4` / `pydantic 2.14.4` / `httpx 0.29.0` / `pytest 9.2.0` | — | 框架与测试 | 未升级、未降级 |
| 基础设施 | PostgreSQL 16.2 + pgvector 0.6.2（55432）；Redis（56379） | 数据库/缓存 | 环境预置 |

- 依赖清单文件：`services/api/requirements-recommendation.txt`；未修改 `requirements.lock.txt`。
- 运行环境：Python `3.13.14`（工作区 `.venv`）。

---

## 7. 环境变量清单（均为 `RECO_` 前缀，示例见 `services/api/.env.recommendation.example`）

| 变量 | 默认值 | 说明 |
|---|---|---|
| `RECO_DATABASE_URL` | `postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee` | 推荐域数据库（与基础域同库，仅操作 `reco_*` 表） |
| `RECO_DB_POOL_SIZE` / `RECO_DB_MAX_OVERFLOW` / `RECO_DB_CONNECT_TIMEOUT_SECONDS` | `5` / `5` / `5` | 连接池参数 |
| `RECO_REDIS_URL` | `redis://127.0.0.1:56379/0` | 缓存地址 |
| `RECO_CACHE_ENABLED` | `true` | 是否启用缓存（不可用时静默降级） |
| `RECO_CACHE_TTL_SECONDS` | `300` | 推荐结果缓存 TTL |
| `RECO_ADMIN_TOKEN` | `""`（空） | 管理端 `X-Admin-Token`；**为空时管理端 fail-closed 503**；示例文件给出占位值，生产必须替换为强随机值并走密钥管理 |
| `RECO_EMBEDDING_PROVIDER` | `local_hash` | `local_hash`（非语义演示）/ `openai_compatible`（真实模型） |
| `RECO_EMBEDDING_API_KEY` | `""` | 真实 Embedding 密钥；`openai_compatible` 时必填 |
| `RECO_EMBEDDING_BASE_URL` | `https://dashscope.aliyuncs.com/compatible-mode/v1` | 真实 Embedding OpenAI 兼容地址 |
| `RECO_EMBEDDING_MODEL` | `text-embedding-v3` | 真实 Embedding 模型名 |
| `RECO_EMBEDDING_DIM` | `1024` | 向量维度（受表 `vector(1024)` 约束，其他值报 `RECO_EMBEDDING_DIM_UNSUPPORTED`） |
| `RECO_EMBEDDING_TIMEOUT_SECONDS` | `30` | 真实 Embedding 调用超时 |
| `RECO_RECALL_VECTOR_K` / `RECO_RECALL_LEXICAL_K` | `24` / `24` | 两路召回候选数 |
| `RECO_DEFAULT_LIMIT` / `RECO_MAX_LIMIT` | `3` / `10` | 推荐条数默认/上限（请求 `limit` 校验 1–10） |
| `RECO_DEFAULT_MAX_PER_BRAND` / `RECO_DEFAULT_MAX_PER_CATEGORY` | `1` / `2` | 多样性默认上限 |
| `RECO_DIVERSITY_SIMILARITY_THRESHOLD` / `RECO_DIVERSITY_RELAX_BRAND_BY` | `0.85` / `1` | 成分 Jaccard 阈值 / 候选不足时品牌上限放宽量 |
| `RECO_DEMO_DATASET_DIR` / `RECO_KNOWLEDGE_DATASET_DIR` / `RECO_MIGRATIONS_DIR` | 项目内默认路径 | 可覆盖数据集/迁移目录 |
| 测试专用（可选） | `RECO_TEST_DATABASE_URL` 默认 `postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_test` | pytest 使用的独立测试库 |

> 与基础域的关系：基础域使用 `DATABASE_URL` / `AI_*` / `EMBEDDING_*` 等无前缀变量（`app/config.py`），本阶段使用独立 `RECO_*` 前缀，互不覆盖；合并时可由第六阶段将 `RECO_DATABASE_URL` 指向统一实例/库，并按需映射 `RECO_EMBEDDING_*` 到基础域配置。

---

## 8. 与其他模块的依赖关系

| 模块 | 依赖内容 | 本模块的边界/约定 |
|---|---|---|
| 基础设施 / 第一阶段（foundation） | 共享 PostgreSQL 实例（`hairbee` 库，55432）与 Redis（56379）；统一响应结构约定（`{code,message,data,request_id}` 与数字业务码） | 不 import 基础域任何模块；只新建/读写 `reco_*` 前缀表；不修改基础域表；管理端鉴权当前为独立 `X-Admin-Token`，**合并时替换**为统一 JWT+RBAC（替换点：`app/recommendation/deps.py::require_admin`）；用户端匿名模式**合并时接入**登录态与用户归属校验 |
| 第二阶段（frontend，Vue3/TS/uni-app + Element Plus） | 消费第 5 节 API 契约（CORS 已放开） | 推荐卡片需展示 `is_demo/demo_notice/demo_banner`、`purchase_url=null` 提示、**召回/向量降级标注**（`meta.degraded`、`meta.recall_grade`）；管理后台可复用审核队列/决策/发布/回滚/对比接口；前端不得自行补全购买链接或真实品牌 |
| 第三阶段（AI agents） | 无代码依赖。`app/ai/knowledge.py`（10 篇内嵌科普段落，供 LLM 提示词使用）与本模块四大知识库（53 篇 + 来源引用 + 分块 + 向量）是两套并存资产 | 本模块不调用 LLM，也不改写第三阶段 prompt；**合并建议**：将本模块 `POST /api/v1/recommendations` 返回的 top 商品与 `why_recommended` 作为结构化上下文注入 `RecommendationAgent` 提示词，并在其输出校验中只允许引用本模块返回的商品 ID，禁止 LLM 自行生成商品/成分/价格；第三阶段 `Questionnaire` 字段与本模块 `UserProfile` 同名兼容，可直接透传 |
| 第五阶段（user center） | 无代码依赖。`user_center` 已有独立的 `uc_*` 表与 `main.py`（个人中心入口） | 合并时推荐接口的 `user_key` 应替换为当前登录用户标识（如 user id / user_no），推荐记录/反馈的读写补充归属校验；`main.py` 目前只挂载 auth/user-center 路由，本模块**未改动它**，由第六阶段在统一入口 `include_router(app.recommendation.api.router)`；`RECO_ADMIN_TOKEN` 管理链路替换为管理员权限校验 |
| 第五阶段/其他（商品/购买相关服务） | 无直接调用 | 本阶段不接入真实商品源、比价、支付或购买链接；`commerce_service` 若需展示推荐可调用本模块 API；演示数据严禁作为真实商品信息上线 |

---

## 9. 模拟数据所在位置

| 数据 | 路径 | 说明 |
|---|---|---|
| 演示商品数据集（31 条，含 2 条违规样本） | `data/demo/recommendation/products.v1.jsonl` | 全部 `is_demo=true`、`data_source=synthetic_demo_dataset_v1`、`purchase_url=null`；品牌为虚构演示品牌；`DEMO-P-016` 特殊宣称未核验、`DEMO-P-031` 违禁文案 → 审核拒绝 |
| 脏数据样例（10 条，清洗/审核测试） | `data/demo/recommendation/products_dirty_edgecases.jsonl` | 可修复归一化（HTML/全角/字符串数组）、必拒（缺名称/非法价格/非法品类/空成分/含链接/非法编号）、告警（未知功效/超长文本）、批内重复 |
| 演示数据集声明 | `data/demo/recommendation/DATASET_MANIFEST.json` | 已知范围、虚构声明、预期审核结果（29 approved / 2 rejected） |
| 四大知识库原始 JSONL | `data/knowledge/recommendation/{ingredients,scalp_hair,regulation,care_routine}.jsonl` | 53 篇；`content_origin=project_curated`、带 `source_citation` 与 `verification_note`；非演示商品（`is_demo=false`），但为项目组科普整理而非法规/医学原文 |
| 知识库声明 | `data/knowledge/recommendation/MANIFEST.json` | 版本标签、文档数、免责声明 |
| 数据集生成脚本 | `services/api/scripts/reco_build_demo_dataset.py`、`reco_build_knowledge_dataset.py` | 修改数据后重新生成 JSONL（保持可复现） |
| 模拟向量（离线演示） | 数据库 `reco_product_embeddings` / `reco_kb_chunk_embeddings`（`provider=local_hash`, `is_demo_vector=true`, `semantic=false`） | 非真实语义向量；接口 `meta.embedding.notice`、`retrieval.notice` 明示 |
| 画像报告（演示运行产物） | `docs/recommendation/phase4_persona_match_report.md` / `phase4_persona_traces.json` | 由 `scripts/reco_persona_report.py` 生成，5 个画像（P1–P5） |
| 测试内联模拟数据 | `tests/recommendation/*`（合成商品副本、MockTransport 模拟 Embedding HTTP、Fake embedder 故障注入） | 仅存在于单元测试，不写入业务表 |

**明确标识（代码/接口/数据三层）**：数据层 `is_demo / data_source / demo_notice / DATASET_MANIFEST`；接口层 `dataset.is_demo_dataset / demo_banner / product.demo_notice / meta.embedding.* / retrieval.degraded`；文档层报告页首声明与知识库 `verification_note`。

---

## 10. 已知问题

1. **真实 Embedding 未做在线联调**：当前环境未配置 `RECO_EMBEDDING_API_KEY`，`OpenAICompatibleEmbedder` 仅通过 `httpx.MockTransport` 验证协议与异常处理（测试）；切换真实模型后必须用新版本重新导入向量化（`provider/model` 不匹配时检索会显式 `index_missing_for_embedding_config` 降级为词法，不会串用旧向量）。
2. **`local_hash` 非语义**：演示模式下 `semantic_relevance` 维度衡量的是字面 n-gram/关键词重合，不代表语义理解；所有演示响应 `meta.degraded=true`、`degraded_reasons=["LOCAL_HASH_DEMO_VECTOR_NON_SEMANTIC"]`，报告与卡片应展示该状态。
3. **缺少 `pg_trgm`**：当前嵌入式 PostgreSQL（`C:/Users/18718/AppData/Local/HairBee/pg`）扩展目录仅有 `vector`，无法安装 `pg_trgm`；中文词法召回依赖受控词表关键词 + `ILIKE` 子串匹配（不依赖分词扩展），对口语化长句的召回覆盖弱于 trigram/中文分词方案。第六阶段如换用完整 PostgreSQL 16 安装（如 `D:/aiws-pg16`，扩展齐全）可追加迁移启用 `pg_trgm` 或 `zhparser`。
4. **带过滤条件的向量召回与 HNSW**：`vector_search_products/…chunks` 使用 `p.id = ANY(allowed)` 过滤；PostgreSQL 在过滤较严时可能选择顺序扫描而非 HNSW 索引（当前 29 商品/95 分块无性能问题）。大数据量合并后建议改为“先过滤物化候选集/分区索引”或 pgvector 0.8 迭代扫描。
5. **管理端鉴权为独立模式**：`X-Admin-Token` 单令牌（常量时间比较），非统一 JWT/RBAC；用户端接口匿名（`user_key` 自报）。仅限独立开发/演示，合并前必须替换。
6. **版本不可变带来的运维约束**：同一 `version_tag` 内容变更会报 `RECO_VERSION_TAG_CONFLICT`；修正数据需使用新 `version_tag` 重新导入、审核、发布（或回滚）。脚本 `reco_seed_demo.py` 对同标签同内容幂等。
7. **导入为同步执行**：大文件/真实 Embedding 批量向量化在请求内同步完成（demo 规模 <1s）；生产需改为后台任务（可复用现有 `reco_pipeline_runs` 作为任务表）。
8. **演示品牌名巧合风险**：演示品牌均为虚构并在名称中标注“（虚构演示品牌）”，但中文双字品牌名可能与现实商标偶然相似；`DATASET_MANIFEST` 已声明，正式上线前必须整体替换为已授权真实商品库。
9. **知识库内容边界**：53 篇为项目组科普整理，引用法规/共识名称但未附原文链接，部分表述为保守通用建议；上线前应经法规/皮肤科专业人员复核并补充版本号与原文链接。
10. **权重/阈值需业务标定**：9 维默认权重（0.28/0.18/0.10/0.12/0.08/0.08/0.03/0.08/0.05）与多样性默认参数为初始值，已在报告与测试中固化，但缺乏真实用户行为校准；可通过请求级 `options.weights` 覆盖做 A/B。
11. **商品对比的画像得分不含 `semantic_relevance`/`feedback_affinity`**：对比接口按 7 个可比维度重新归一权重（`profile_weight_note` 已注明），与推荐接口的 9 维总分不可直接比较大小。
12. **开发库当前包含联调/报告产生的推荐快照**（6 条 `reco_recommendations`），属于演示运行痕迹，不影响接口正确性。
13. **测试告警**：`fastapi.testclient` 对当前 httpx 版本给出 `StarletteDeprecationWarning`（第三方库提示，不影响测试结果）；`pytest-asyncio` 未设置 `asyncio_default_fixture_loop_scope` 的弃用提示。
14. **依赖清理**：`pgvector` Python 包虽已安装，但本实现仅用 SQL 字面量，未直接 import；保留用于后续 ORM 适配或可移除。

---

## 11. 尚未完成功能（本阶段范围之外 / 依赖其他任务）

- 前端展示页与后台管理页面（推荐结果卡片、审核工作台）；本任务只交付 API 与契约。
- 真实商品数据源接入、与官方备案/注册数据库的自动核验、购买链接白名单校验（当前仅演示数据 + 约束强制 `purchase_url=NULL`）。
- 文本大模型生成“自然语言推荐理由”（当前为确定性模板；如需 LLM 润色，应作为纯文案层并保留数据库事实校验）。
- 与第五阶段用户中心的登录态/用户画像同步（当前 `user_key` 由调用方传入，画像由请求体提供）。
- 线上增量向量索引维护（当前发布/回滚触发全量 REINDEX；增量更新/CDC 未实现）。
- 反馈驱动的在线学习/排序模型训练（当前仅规则化亲和度特征）。
- 定时任务/审计报表、监控告警、限流（管理端与推荐接口未接基础域限流）。
- 国际化和多语言知识库（仅中文）。

---

## 12. 实际测试结果

- 执行命令（`services/api` 目录）：`../../.venv/Scripts/python.exe -m pytest tests/recommendation -v`
- 结果：**124 passed, 0 failed, 1 warning，17.14s**（完整原始输出见 `docs/recommendation/phase4_test_results.txt`）
- 分模块用例数：

| 测试文件 | 用例数 | 覆盖要点 |
|---|---:|---|
| `test_cleaning.py` | 16 | 文本归一化（HTML/全角/中文标点保留）、价格解析、分块约束与重叠/硬切/确定性、成分解析与别名组、演示商品清洗、脏数据样例逐类断言、知识文档来源必填 |
| `test_embeddings.py` | 8 | 本地哈希向量维度/归一化/确定性/字面相似度、非语义标注、非法维度、真实适配器未配置报错、MockTransport 协议验证与错误响应、工厂 |
| `test_pipeline.py` | 11 | 版本发布/当前状态、29 approved / 2 rejected、知识库 53 文档 95 分块、索引元数据、运行日志、幂等重放、标签冲突、脏批次审核→人工否决→发布→回滚全流程、自动审核各规则 |
| `test_recall.py` | 7 | 查询构造、候选 ⊆ allowed、RRF 公式与归一化、向量/词法降级路径（失败/索引缺失）、空 allowed |
| `test_filters.py` | 11 | 俗称别名解析、硅油排除明细、严格/弹性预算、孕期保守规则、头皮损伤、需就医温和降级、未成年年龄限制、高敏感高刺激/高香精、品牌品类排除、合规门禁、不可行约束空集 |
| `test_scoring.py` | 13 | 权重归一化与非法权重、9 维范围/权重和/公式一致性/依据非空、确定性、功效区分、头皮与发质、敏感与香精、预算三模式、成分偏好、反馈亲和度、语义召回证据、信息完整度 |
| `test_diversity.py` | 7 | 品牌/品类上限、成分 Jaccard 抑制、候选不足放宽审计、超限目标、空输入、引擎集成一人一品牌 |
| `test_engine.py` | 20 | P1–P5 五画像全流程（trace/9 维得分/排序/解释/持久化/演示标识/数据来源校验）、P1 约束、P2 无香精酒精、P3 去屑、P4 修护、P5 孕期保守与通知、就医转诊模式、空 allowed 不编造、非法权重、自定义权重、自定义多样性、缓存 miss/hit/绕缓存、非法推荐 ID、状态接口、空库不推荐（`RECO_ENGINE_NOT_READY`） |
| `test_comparison.py` | 6 | 三品对比与价格/成分差异、UUID+UID 混用与去重、未知/被拒商品 404、2–4 参数校验、画像 7 维得分与胜者、硬规则告警 |
| `test_feedback.py` | 6 | 动作权重与评分调节、亲和度聚合与方向性、记录/列表/统计/推荐归属继承、校验与未知目标、反馈影响后续推荐亲和度 |
| `test_knowledge_search.py` | 7 | 四库概览计数、关键词抽取、混合检索相关命中（ING-001/ROU-012）、kb_code 过滤、法规禁用词命中、非法查询、向量失败时 lexical_only_degraded 与 top_k 上限 |
| `test_api.py` | 12 | 健康/状态/维度、商品列表筛选与详情/隐藏未审核、创建推荐+缓存+回查、请求校验统一信封、未知路由信封、对比、反馈、知识库接口、管理端无/错令牌 401、未配置令牌 503、幂等重放、知识库导入→待审核→发布阻断→审核→发布→重建索引→回滚全链路、非法数据源 422 |

- 另执行的实机验证（非 pytest）：
  - `scripts/reco_migrate.py`：在共享 `hairbee` 库成功应用 `0001_reco_init`；
  - `scripts/reco_seed_demo.py`：知识库 53 文档/95 分块发布、商品 29 approved/2 rejected 发布，索引 `index_version=1`；
  - 独立服务 TestClient/uvicorn 实测：`/health`、状态、商品列表/详情、推荐创建（201，缓存 miss→hit 同 `recommendation_id`）、推荐快照回查、知识库检索、管理端鉴权 401/200、反馈、对比均返回统一信封；
  - 画像报告生成：`docs/recommendation/phase4_persona_match_report.md`（P1–P5 命中结果：P1→001/014/024，P2→004/018/003，P3→027/007/003，P4→010/019/006，P5→028/008/004）。

---

## 13. 后续合并注意事项（第六阶段）

1. **路由挂载**：在统一 FastAPI 入口 `app.include_router(app.recommendation.api.router)`（路由已自带 `/api/v1` 前缀，勿重复加前缀）；把 `standalone.py` 的请求 ID 中间件、`RecoError`/`RequestValidationError`/`StarletteHTTPException` 处理与主服务统一异常处理合并，避免出现两套错误信封（本模块错误码 431xx 与基础域 4xxxx 不冲突）。
2. **鉴权替换**：
   - 管理端：将 `deps.require_admin` 替换为主服务管理员 JWT/RBAC 依赖（或由网关校验后透传管理员身份）；删除对 `RECO_ADMIN_TOKEN` 的运行时依赖（`.env.recommendation.example` 中的示例 token 不得进入生产）。
   - 用户端：`POST /recommendations`、`POST /feedback`、`GET /recommendations` 的 `user_key` 改为从登录态获取并做归属校验；`CompareRequest.user_key` 同理。
3. **入口单例**：`deps._get_runtime()` 自建 DB Engine/Embedding/Cache；合并后建议改为从主服务 `app.state` 注入（保持 `get_engine` / `get_pipeline` 依赖名不变，重写其实现即可，路由无需改动）。
4. **配置映射**：主服务若已有 `DATABASE_URL` / `EMBEDDING_*`，在部署层设置 `RECO_DATABASE_URL`、`RECO_EMBEDDING_*` 映射到统一配置；`RECO_*` 与基础域变量不要混用同一名字；`RECO_EMBEDDING_DIM` 必须保持 1024（与表 `vector(1024)` 一致）。
5. **数据库**：`reco_*` 表独立、无跨模块外键；合并时按既有迁移流程重新执行 `migrations/reco/0001_reco_init.sql`（幂等），不要修改历史迁移文件（有 checksum 保护）；**不要**把开发库里的 demo 版本当生产数据，生产环境应导入经审核的真实数据或保持 `is_demo=true` 的演示标识并禁用对外购买引导。
6. **真实 Embedding 切换流程**：配置 `RECO_EMBEDDING_PROVIDER=openai_compatible` + `RECO_EMBEDDING_API_KEY/BASE_URL/MODEL` → 用新 `version_tag` 重新导入商品与知识库（或用同一导入管线触发向量化）→ 审核 → 发布；切换前旧 `local_hash` 向量与新 provider 不匹配会显式降级词法召回。真实模型调用有成本/限流，批量向量化注意分批（当前 `EMBED_BATCH_SIZE=16`）。
7. **缓存**：`index_version` 已纳入缓存键，发布/回滚自动失效；多实例部署共享同一 Redis 即可；Redis 不可用自动降级（不影响主流程）；旧版 Redis 需 `protocol=2`（已设置）。
8. **与第三阶段整合**：把本模块推荐结果作为 `RecommendationAgent` 的结构化上下文（仅允许引用返回的 `product_uid`/`why_recommended`），防止 LLM 编造商品或功效；第三阶段 `Questionnaire` 字段无需改名即可作为 `UserProfile` 提交（`excluded_ingredients`、`budget_max` 等为可选扩展字段）。两套知识库建议先并存，由第六阶段评估是否统一到 `reco_kb_*`。
9. **前端展示必读**：展示 `is_demo/demo_notice/dataset.demo_banner`、`data_policy`、`meta.degraded/recall_grade`；商品卡片不得出现购买链接（`purchase_url` 恒为 `null`）；对 `DEMO-P-016/031` 等被拒商品不展示为推荐；展示 `why_recommended` 与 `dimension_scores` 时保留 weights 与公式，便于答辩演示“每个维度得分 + 最终依据”。
10. **性能/扩展**：若真实商品规模上千，建议为 `vector_search_*` 增加候选集预过滤或迁移到 pgvector 0.8 迭代扫描；为词法召回在完整 PG 上启用 `pg_trgm`（新增迁移 0002，不要改动 0001）；导入改为后台任务并接入任务队列。
11. **测试迁移**：`tests/recommendation/conftest.py` 默认使用 `hairbee_test` 库并创建临时 schema；合并 CI 若数据库 URL 不同，设置 `RECO_TEST_DATABASE_URL` 即可，测试不依赖 `hairbee` 开发库。运行后会自动清理本会话 schema。
12. **文档归属**：仅维护 `docs/handover/04-recommendation.md`，不要改其他任务的 `01/02/03/05` 交接文档。

---

## 14. 当前代码所在分支或工作目录

- 工作目录（独立工作区）：`D:/新建文件夹 (2)/spaces/2026_12_23_18-57-46/hairbee`
- 该工作区**未初始化 Git**（与其他并行任务共享工作目录，为避免影响其他任务未执行 `git init`/建分支）；按照协调指令“已在独立工作区执行，保留现有工作区，不必重复创建”，未创建 `feature/04-recommendation` 分支。任务内容全部位于 `services/api/app/recommendation/`、`services/api/migrations/reco/`、`services/api/scripts/reco_*.py`、`services/api/tests/recommendation/`、`data/demo/recommendation/`、`data/knowledge/recommendation/`、`docs/recommendation/`、`docs/handover/04-recommendation.md`、`services/api/requirements-recommendation.txt`、`services/api/.env.recommendation.example`。
- 若第六阶段需要按分支合并：以该工作区上述路径为交付范围，建议新建分支 `feature/04-recommendation` 仅提交上述文件（不含 `.venv`、`__pycache__`、数据库数据目录）。

## 15. 对应提交记录或可交付源码位置

- 无 Git 提交记录（工作区未启用 Git，见第 14 节）。
- 可交付源码位置（均在工作区根 `hairbee/` 下）：
  - 核心包：`services/api/app/recommendation/`（26 文件）
  - 迁移：`services/api/migrations/reco/0001_reco_init.sql`
  - 脚本：`services/api/scripts/reco_migrate.py`、`reco_build_demo_dataset.py`、`reco_build_knowledge_dataset.py`、`reco_seed_demo.py`、`reco_persona_report.py`
  - 测试：`services/api/tests/recommendation/`（13 文件 / 124 用例）
  - 数据集：`data/demo/recommendation/`、`data/knowledge/recommendation/`
  - 配置示例与依赖：`services/api/.env.recommendation.example`、`services/api/requirements-recommendation.txt`
  - 报告与测试证据：`docs/recommendation/phase4_persona_match_report.md`、`phase4_persona_traces.json`、`phase4_test_results.txt`
  - 交接文档：`docs/handover/04-recommendation.md`（本文件）
