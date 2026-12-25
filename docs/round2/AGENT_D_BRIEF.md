# Agent D 任务书 —— 知识库统一（RAG 检索接 reco_kb_*）

## 分支与所有权
- 分支：`feature/D-kb-unify`（已存在，直接 checkout）
- **只许改**：`services/api/app/ai/knowledge.py`、`services/api/app/recommendation/knowledge_search.py`（只能加函数/参数，不能破坏其现有 API）、`services/api/tests/round2/**`（新文件）、`data/knowledge/**`
- **禁止碰**：`app/main.py`、`app/api/v1/**`、`app/integration/**`、`app/recommendation/engine.py`、`apps/**`、既有测试文件

## 现状与背景（REMAINING_TASKS #2）
- 双知识库并存：第三阶段 `app/ai/knowledge.py` 内嵌 10 篇（`KNOWLEDGE_DOCS`，写入 `knowledge_chunks` 表）；第四阶段 `reco_kb_*` 13 表中 `reco_kb_documents/reco_kb_chunks/reco_kb_chunk_embeddings` 共 53 篇（带来源引用与审核状态 `published`），由 `app/recommendation/knowledge_search.py` 提供混合检索（pgvector + 词法 RRF）。
- 分析链路 RAG 目前仍走第三阶段内嵌知识库 → 缺口：需统一到 reco_kb_* 权威库。
- Embedding 未配置（`EMBEDDING_API_KEY` 空），第四阶段用 `RECO_EMBEDDING_PROVIDER=local_hash` 降级（`app/recommendation/embeddings.py`）。

## 任务（冻结文档 §6 Agent D）
1. **改写 `app/ai/knowledge.py` 的检索入口**：
   - 优先查询 `reco_kb_chunks`（JOIN `reco_kb_documents` 过滤 `published=true`），embedding 可用时用向量余弦，否则词法匹配（可复用/调用 `app/recommendation/knowledge_search.py` 的现有函数——它是你独占的两个文件之一，但**不得改变其对外签名与行为**，只允许新增函数）。
   - 检索结果带 `evidence`：来源文档 `reco_kb_documents.id`、title、kbase 代码。
   - **保留内嵌 10 篇作为降级**：当 reco_kb 检索无结果或查询异常时回落 `KNOWLEDGE_DOCS` 词法路径（现有逻辑保留为降级分支）。
2. **不改表结构**、不改第四阶段 `/api/v1/knowledge/*` 契约、不改推荐引擎。
3. **新测试** `services/api/tests/round2/test_kb_unified.py`：
   - reco_kb published 文章命中（种一两篇测试数据到独立测试库 `hairbee_round2_test` —— 自建 conftest，参考 tests/foundation/conftest 写法，勿动共享库 `hairbee_test`）
   - 未发布（draft）不命中
   - 内嵌降级路径仍工作
   - evidence 来源字段存在
4. 验证：
   - `TEST_DATABASE_URL=postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_test TEST_REDIS_URL=redis://127.0.0.1:6380/15 pytest tests/ai -q` → 不得低于 57 passed
   - 同 env `pytest tests/recommendation -q` → 不得低于 124 passed
   - 新 tests/round2 全绿

## 交付物
- 分支 `feature/D-kb-unify` commits：`feat(d): ...`
- `docs/round2/D_REPORT.md`：改动说明、检索优先级逻辑、测试输出
