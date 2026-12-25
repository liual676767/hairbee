# Agent D 交付报告 —— 知识库统一（分析链路 RAG 接 reco_kb_* 权威库）

- 分支：`feature/D-kb-unify`（worktree `D:\hairbee-wt\D`，基线 commit `25cf367`）
- 范围：`services/api/app/ai/knowledge.py`、`services/api/app/recommendation/knowledge_search.py`、`services/api/tests/round2/**`、`docs/round2/D_REPORT.md`
- 未触碰：`app/main.py`、`app/api/v1/**`、`app/integration/**`、`app/recommendation/engine.py`、`apps/**`、`pytest.ini`、既有测试文件、表结构、`/api/v1/knowledge/*` 契约、`data/knowledge/**`（无需改动）

---

## 1. 改动说明

### 1.1 `app/recommendation/knowledge_search.py`（只新增，既有 API 不变）

新增一段「分析链路统一检索」实现，原有 `KnowledgeSearchService`、`extract_keywords`、`EXTRA_QUERY_TERMS` 一行未改（`git diff` 中既有代码 0 行变更）：

| 新增对象 | 作用 |
|---|---|
| `RAG_RRF_K` / `RAG_CANDIDATE_MIN` | 融合常数（与 `recall.RRF_K=60` 对齐）、候选下限 |
| `resolve_published_knowledge_version(conn)` | 取当前 `is_current=TRUE AND status='published'` 的 knowledge 版本；无则 `None` |
| `_lexical_chunk_candidates()` | 词法候选：`ILIKE`（正文/标题/标签）+ `to_tsvector('simple')`，只读已审核启用分块 |
| `_lexical_score()` | 词法精排：标签命中 3 分、标题 4 分、正文 2 分 + 字符 n-gram 覆盖率（与内嵌库同口径） |
| `_vector_chunk_candidates()` | pgvector 余弦召回（`reco_kb_chunk_embeddings`，provider/model 必须精确匹配） |
| `_fetch_chunk_rows()` | 按 chunk id 批量回表（一次查询，避免 N+1） |
| `_resolve_rag_embedder()` | 真实 Embedding 未配置时显式退回 `local_hash` 并返回 forced_demo=True |
| `_rag_connection()` | 支持注入 `engine` / `session_factory`，或按 settings 临时建连（用完即 dispose） |
| `search_published_knowledge()` | 对外唯一新入口，返回 dict（含 `results[].evidence`、`retrieval`、`version`） |

`search_published_knowledge` 的过滤条件（全部是「宁可少返回、不可越权返回」的硬约束）：

```sql
c.dataset_version_id = d.dataset_version_id = :当前已发布版本
AND c.review_status='approved' AND c.is_active
AND d.review_status='approved' AND d.is_active
```

`version.status` 必须是 `published` 且 `is_current=TRUE`；`draft` / `in_review` / `archived` 版本一律不可见。

### 1.2 `app/ai/knowledge.py`（改写检索入口，保留内嵌降级）

1. `RetrievedDoc` 新增 `evidence: dict` 字段（默认空，向后兼容）；`public_dict()` 仅在 `evidence` 非空时输出 `evidence`，新增 `RetrievalResult.evidence_list()`。
2. `KnowledgeBase` 新增 `_reco_settings()`、`_reco_search()`、`_result_from_reco()` 三个私有方法；`retrieve()` 改为两段式优先级。
3. `_published_reco_docs()`（旧「补充引用」桥接）保留原行为，只把 SELECT 扩了 `d.id/d.kb_code/d.source_citation/c.section_path` 并填充 `evidence`，让降级路径的引用也带来源；`_merge_published_reco()` 合并后补 `meta["evidence"]`。
4. 缓存命中分支细化：`meta.knowledge_source == "reco_kb"` 的缓存直接返回，不再叠加内嵌补充引用（避免同一来源重复出现）。

### 1.3 新增测试 `tests/round2/`

```
tests/round2/conftest.py       # 独立 schema kb_round2_xxxxxxxx，会话结束 DROP SCHEMA
tests/round2/kb_seed.py        # 按 reco 迁移真实 schema 写种子数据（含 1024 维 local_hash 向量）
tests/round2/test_kb_unified.py
```

隔离方式：不共用 `public`，在 `hairbee_d_test` 内新建本会话 schema，`connect_args={"options": "-csearch_path=<schema>,public"}`；`reco_*` 迁移与 `knowledge_chunks` 都建在该 schema；结束只 `DROP SCHEMA ... CASCADE`，不 `DROP DATABASE`、不 `TRUNCATE` 其他 schema。

---

## 2. 检索优先级逻辑（伪代码）

```
KnowledgeBase.retrieve(query):
    query = query.strip() or "日常头皮与头发护理"
    if cache hit (ttl 内):
        if meta.knowledge_source == "reco_kb": return cached          # 权威库不叠加补充引用
        else: return _merge_published_reco(cached, query)             # 内嵌降级缓存仍走旧桥接

    # ---- 第 1 优先级：reco_kb_* 权威库 ----
    try:
        payload = search_published_knowledge(
            query=query, limit=top_k,
            settings=get_reco_settings(),            # RECO_EMBEDDING_*
            session_factory=self.session_factory,    # 复用第三阶段连接池（同库）
        )
    except Exception:
        payload = {"available": False, "mode": "reco_kb_unavailable", "results": []}

    if payload.available and payload.results:
        return RetrievalResult(
            docs = [RetrievedDoc(id=doc_uid, title, tags, content, score, evidence={document_id, doc_id, title, kbase, ...})],
            mode = "reco_kb_hybrid" | "reco_kb_hybrid_degraded" | "reco_kb_lexical",
            degraded = payload.degraded,             # local_hash / 索引缺失 / 向量召回失败 → True
            meta = {knowledge_source: "reco_kb", reco_kb: {version_id, mode, vector, lexical, fusion, embedding},
                    evidence: [...], published_knowledge: {reco_ids: [...]}},
        )

    # ---- 第 2 优先级：内嵌 10 篇 KNOWLEDGE_DOCS（原第三阶段逻辑，原样保留）----
    try:
        ensure_doc_vectors(ctx); q_vec = gateway.embed([query])
        docs = knowledge_chunks ORDER BY embedding <=> q_vec LIMIT top_k      # 方向真 Embedding 可用时
        if not docs: raise RuntimeError("pgvector 中暂无可用知识向量")
        return _merge_published_reco(RetrievalResult(docs, mode="embedding", degraded=False, ...), query)
    except (AIError, SQLAlchemyError, RuntimeError, ValueError) as exc:
        return _merge_published_reco(RetrievalResult(
            docs = lexical_search(query),            # knowledge_chunks 词法（ensure_seeded 的 10+ 篇）
            mode = "lexical_fallback", degraded=True,
            fallback_reason = "MODEL_NOT_CONFIGURED: ...",
        ), query)
```

`search_published_knowledge` 内部：

```
if len(query) < 2:                     return mode="query_too_short"
version = 当前 published + is_current  # 无 → mode="no_published_knowledge", available=False
info    = embedder.info               # RECO_EMBEDDING_PROVIDER 未配真实 key → local_hash（forced_local_hash=True）
lexical = ILIKE(正文/标题/标签) ∪ to_tsvector('simple')
          ORDER BY kw_hits DESC, c.id LIMIT candidate_k       # 关键：按命中数排序，不能按主键
indexed = count(reco_kb_chunk_embeddings for provider/model)
if indexed == 0:                       vector_meta.status="index_missing_for_embedding_config"; degraded
else:                                  vector = cosine 召回 LIMIT candidate_k
rrf[chunk] = (1/(60+lex_rank)) + (1/(60+vec_rank))
results = 按 rrf 降序（同分按向量相似度），同一 doc_uid 只保留一个分块，最多 limit 条
mode = "hybrid" | "hybrid_degraded"(local_hash 或索引缺失) | "lexical_only_degraded"
```

---

## 3. 测试命令与真实输出

环境：`D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe`，PG `127.0.0.1:55432/hairbee_d_test`，Redis DB `5`。

### 3.1 AI 回归（基线 57，不得回退）

```bash
cd D:/hairbee-wt/D/services/api
TEST_DATABASE_URL="postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_d_test" \
TEST_REDIS_URL="redis://127.0.0.1:56379/5" \
D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe -m pytest tests/ai -q
```

```
.........................................................                [100%]
57 passed, 1 warning in 42.70s
```

### 3.2 reco 回归（基线 124，不得回退）

```bash
TEST_DATABASE_URL="postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_d_test" \
RECO_TEST_DATABASE_URL="postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_d_test" \
TEST_REDIS_URL="redis://127.0.0.1:56379/5" \
D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe -m pytest tests/recommendation -q
```

```
....................................................                     [100%]
124 passed, 1 warning in 6.38s
```

### 3.3 新增 tests/round2

```bash
D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe -m pytest tests/round2 -v
```

```
tests/round2/test_kb_unified.py::test_published_document_hit_returns_evidence PASSED              [ 12%]
tests/round2/test_kb_unified.py::test_draft_dataset_version_is_not_searchable PASSED              [ 25%]
tests/round2/test_kb_unified.py::test_unpublished_document_and_chunk_in_published_version_are_excluded PASSED [ 37%]
tests/round2/test_kb_unified.py::test_embedded_knowledge_still_works_when_reco_kb_empty PASSED    [ 50%]
tests/round2/test_kb_unified.py::test_embedded_knowledge_falls_back_when_reco_query_raises PASSED [ 62%]
tests/round2/test_kb_unified.py::test_analysis_retrieval_prefers_reco_kb_and_carries_evidence PASSED [ 75%]
tests/round2/test_kb_unified.py::test_late_imported_document_is_recallable_among_many_docs PASSED [ 87%]
tests/round2/test_kb_unified.py::test_results_respect_top_k_and_document_dedup PASSED             [100%]
8 passed in 1.64s
```

覆盖点与任务书验收项对应：published 命中（第 1 条）、draft 版本/文档/分块/停用全部不命中（第 2、3 条）、内嵌降级在权威库为空与查询抛异常两条路径都工作（第 4、5 条）、evidence 的 doc id/title/kbase 字段存在（第 1、6 条）。第 7、8 条是本轮实测发现的两个排序/去重缺陷的回归守卫。

### 3.4 真实库（`hairbee` 开发库）冒烟

对开发库现有 `knowledge-2026.12-v1`（53 篇 / 95 分块 / local_hash 向量）真实跑一遍：

```
Q: 头皮出油很快，控油洗发水应该怎么选 ...   mode=reco_kb_hybrid_degraded  degraded=True
   sources: ROU-008 控油常见误区 1.0 / ING-009 锌PCA 0.962 / ROU-006 洗发水是否需要经常轮换 0.921 / ROU-004 头皮精华 0.905
   evidence keys: chunk_id, doc_id, document_id, kbase, kbase_label, section_path, source_citation, title, version_id, version_tag
Q: 染烫后发尾毛躁分叉怎么护理               sources: SCL-008 染烫受损发质的修护 / SCL-007 粗硬与毛躁 / ROU-003 发膜频率 / ING-012 硅油
Q: 敏感头皮泛红，该怎么避开香精和刺激成分   sources: ING-013 香精 / ING-010 氨基酸表活 / ROU-009 无硅油无硫酸盐 / ING-014 酒精
```

---

## 4. 性能与降级说明

### 4.1 性能

- 单次 `search_published_knowledge`：4 次往返（版本查询 + 词法候选 + 向量计数 + 向量召回）+ 1 次按 id 回表。当前数据量（95 分块）实测单次 **< 20ms**（本地 PG）；分块量级上千前无需额外索引，因为冻结文档禁止改表结构（不能新增表达式/GIN 列）。
- `retrieve()` 里 `_reco_search` 通过 `asyncio.to_thread` 执行，不阻塞事件循环（与 `engine.py` 里商品候选的 `to_thread` 用法一致）。
- 连接复用：AnalysisEngine 路径注入第三阶段 `session_factory`，不新建连接池。
- 结果缓存：沿用 `/KNOWLEDGE_CACHE_TTL_SECONDS`（默认 1800s）+ `KNOWLEDGE_CACHE_MAX_ENTRIES`（默认 256）；权威库结果缓存 key 与原来一致（`归一化 query|top_k`），`meta.knowledge_source` 区分来源。

### 4.2 降级矩阵

| 场景 | 行为 | `mode` | `degraded` |
|---|---|---|---|
| 权威库有命中，真实 Embedding 可用 | 向量 + 词法 RRF | `reco_kb_hybrid` | False |
| 权威库有命中，Embedding 未配置（当前默认） | local_hash 向量 + 词法 RRF，`semantic=false` 标注在 `meta.reco_kb.embedding` | `reco_kb_hybrid_degraded` | True |
| 权威库有命中，但该版本无当前 provider/model 的向量索引 | 纯词法 | `reco_kb_lexical` / `lexical_only_degraded` | True |
| 权威库无已发布版本 | 回落内嵌 10 篇 | `embedding` 或 `lexical_fallback` | 视内嵌 Embedding 是否可用 |
| 权威库表缺失 / 连不上 / 查询异常 | 回落内嵌 10 篇 | 同上 | 同上 |
| 权威库版本存在但无命中 | 回落内嵌 10 篇 | 同上 | 同上 |
| 内嵌路径也无 Embedding | `lexical_fallback` + `fallback_reason="MODEL_NOT_CONFIGURED: ..."` | `lexical_fallback` | True |

诚实性约束落实：

1. **不伪造语义**：local_hash 只在 `reco_kb_chunk_embeddings.provider='local_hash'` 的既有向量上做余弦；`degraded_reasons` 显式含 `EMBEDDING_NOT_CONFIGURED_LOCAL_HASH_DEMO` 与 `LOCAL_HASH_DEMO_VECTOR_NON_SEMANTIC`，`fallback_reason` 追加中文说明「semantic=false，仅演示/降级用途，不代表语义检索效果」。
2. **不编造知识**：所有返回条目都来自 `reco_kb_documents`（带 `source_citation` / `verification_note`）或内嵌 `KNOWLEDGE_DOCS`；`evidence` 里的 `document_id` 是真实主键，可回查。
3. **不掩盖降级**：`retrieve()` 返回 `degraded=True` 时，`engine.py` 现有逻辑会把 `embedding` 记入 `degraded_services` 并把 `fallback_reason` 写进报告 `degradation_notes`，任务终态为 `completed_degraded`——本轮未改这段逻辑，行为保持。

### 4.3 关键实现坑（本轮实测发现，已修复并加回归测试）

**词法候选不能按 chunk 主键截断**。第一版 `ORDER BY c.id LIMIT candidate_k`：当分块数超过候选量（当前 95 > 12）时，候选集只包含最早导入的分块，`phase8` 新导入并审核的资料永远进不了候选集——报告引用校验会失败，且表现为「审核后仍检索不到」这种极难排查的现象。已改为在 SQL 里算 `kw_hits` 并 `ORDER BY kw_hits DESC, c.id`，`test_late_imported_document_is_recallable_among_many_docs` 用 12 篇干扰种子 + 最后 1 篇目标文档守住这个行为。

修复前/后实测对比（同一 query，模拟 `engine.py` 拼出的 profile 摘要 + 护理目标，limit=4）：

```
修复前: ING-002 吡罗克酮乙醇胺盐 1.0 / ROU-002 护发素 0.964 / ROU-006 洗前轮换 0.944 / ROU-011 掉发期 0.937   synth rank: 无（未进候选）
修复后: ROU-SYNTH-1 蜜盾因子… 1.0 / ING-002 吡罗克酮 0.934 / SCL-004 头屑 0.924 / ROU-002 护发素 0.885      synth rank: 1
```

---

## 5. 留给主控的事项

1. **契约变更（需主控登记，不属于本轮禁止项但对齐需知）**：报告 `content.retrieval` 新增字段
   - `retrieval.mode` 新增取值：`reco_kb_hybrid` / `reco_kb_hybrid_degraded` / `reco_kb_lexical`（旧值 `embedding` / `lexical_fallback` 在内嵌降级时仍会出现）；
   - `retrieval.sources[].evidence`（仅有权威库来源时出现）：`{document_id, doc_id, title, kbase, kbase_label, section_path, source_citation, version_id, version_tag}`；
   - `retrieval.meta` 新增 `knowledge_source`（`reco_kb` / `embedded_knowledge_chunks`）、`reco_kb`（版本/向量/词法/融合详情）、`evidence`（列表）。
   前端 `apps/ai-web` / `apps/web` 目前只读 `mode` / `degraded` / `sources[].id|title|score`，**不破坏既有展示**；若要展示 kbase 归属或版本号需前端另开任务。`docs/UNIFIED_API.md` 属共享文件，我未修改，建议主控合并时补登。
2. **`phase8_e2e` 链路九**：该用例断言 `retrieval.sources` 含新导入资料的 `doc_uid` 且 ≤6 条。本轮修改后该资料会排到第 1 位（原实现走「内嵌结果 + 补 2 条」桥接，最多 6 条；现在是权威库 top_k=4）。**断言仍成立**，但 `meta.published_knowledge.reco_ids` 的语义从「补充的 2 条」变为「本次全部权威库命中的 id」——`test_chain_09` 只校验 `doc_uid in reco_ids`，不校验条数，故不会失败。建议主控在合并后跑一次 `phase8_e2e` 确认（我这边不跑：它需要 F 独占的 `hairbee_f_test` 与 Redis DB9，且会 flush，按冻结文档不属我的验证范围）。
3. **Embedding 配置双前缀**：第三阶段用 `EMBEDDING_API_KEY/EMBEDDING_MODEL`，第四阶段用 `RECO_EMBEDDING_API_KEY/RECO_EMBEDDING_MODEL`。权威库向量是按 `RECO_EMBEDDING_*` 生成的，因此 `_reco_settings()` 一律读 `RECO_*`，**不做跨前缀隐式映射**（映射错会让向量召回静默失配）。上线真实 Embedding 时两个前缀都要配：`EMBEDDING_*` 供内嵌降级路径，`RECO_EMBEDDING_*` 供权威库路径，并重新跑一次知识库 `revectorize` 让 provider/model 对齐。
4. **`reco_kb` 向量索引现存状态**：开发库 `knowledge-2026.12-v1` 的 95 个分块只有 `local_hash` 向量。配置真实 Embedding 后需要调用第四阶段 `POST /api/v1/admin/knowledge/{version}/revectorize`（或重新 import+publish）生成 `openai_compatible` 向量，否则权威库路径会落 `VECTOR_INDEX_MISSING`（纯词法，`degraded=True`，不伪造）。
5. **`_published_reco_docs` 旧桥接保留**：现在它只在「内嵌降级路径」兜底时生效（为内嵌结果补最多 2 条权威库引用）。保留原因是 `phase8` 链路九与历史报告引用的兼容性；如果主控认为统一后应彻底移除，需要同步改 `test_chain_09` 的断言口径——建议留到下一轮。
6. **`data/knowledge/**` 未改动**：任务书允许改这个目录，但现有 53 篇数据集的 `MANIFEST.json` checksum 被第四阶段迁移/流水线校验，本轮无新增知识条目需求（且严禁编造专家知识），故保持原样。
7. **测试库使用**：全程只用 `hairbee_d_test`（本次会话 schema `kb_round2_*`，结束后已 DROP），未触碰 `hairbee_a_*` / `hairbee_b_*` / `hairbee_f_*` / `public`。调试期间因一次脚本异常留下过 3 个 `kbrank_*` 临时 schema（仅 `hairbee_d_test` 内），已全部清理，不影响其他 Agent。
