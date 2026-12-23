"""链路九：知识库 —— 导入资料 → 资料审核 → 文本分块 → 向量化 → RAG检索 → 报告引用。

真实操作路径：
1. 运营后台（管理员 JWT）调用 `POST /api/v1/ops/knowledge` 导入一份「待审核 pending」资料；
   OpsService 落库 reco_kb_documents 并立刻分块（chunk_text 180/40）+ 向量化（1024 维
   OpenAI 兼容 Embedding 桩）+ 重建知识索引（index_version +1）。
2. pending 期间：`/knowledge/bases` 不计数、`/knowledge/search` 不返回。
3. 管理员 `PUT /api/v1/ops/knowledge/{id}` 审核通过 approved → 重新分块向量化、索引再 +1，
   同时服务端自动做一次 verification 检索（命中本资料）。
4. `GET /api/v1/knowledge/search` 混合检索（词法 ILIKE + 1024 维 pgvector 向量 + RRF）
   命中该资料，返回标题/章节/正文/来源引用等。
5. AI 发质报告引用：运行一份新的 AI 分析 → 报告的 retrieval.sources 与 Markdown
   「依据与可追溯信息」出现该资料（由 app/ai/knowledge.py 的已发布知识库桥接实现）。
6. 最后删除测试资料，验证检索立即不再返回、`/knowledge/bases` 计数与索引版本回落一致。
"""
from __future__ import annotations

import uuid

from . import harness, support
from .harness import dig


def _ops(api, token, method, path, body=None, params=None):
    status, payload, _ = api.call(method, "/api/v1/ops" + path, token=token, json_body=body, params=params)
    return {"status": status, "payload": payload}


def _ops_code(payload):
    if isinstance(payload, dict):
        detail = payload.get("detail")
        if isinstance(detail, dict):
            return detail.get("code")
        if "code" in payload:
            return payload.get("code")
    return None


def _care(bases_data, kb_code="care_routine"):
    return next((b for b in (bases_data or {}).get("bases") or [] if b.get("kb_code") == kb_code), {})


def test_chain_09_knowledge_rag_and_report_citation(api, db, rec, state):
    rec.begin(
        "chain-09",
        "链路九：知识库",
        "导入资料 → 资料审核 → 文本分块 → 向量化 → RAG 检索 → 报告引用",
    )
    suffix = uuid.uuid4().hex[:8]
    doc_id = None
    deleted = False
    try:
        support.primary_user(api, state)
        admin_t = support.admin_token(api, state)
        ensured = support.ensure_dataset(api, state, "knowledge", tag="phase8-knowledge")
        version_id = ensured.get("version_id")

        bases0 = support.reco(api, "GET", "/knowledge/bases")
        b0 = bases0.get("data") if isinstance(bases0.get("data"), dict) else {}
        emb0 = b0.get("embedding") or {}
        provider = emb0.get("provider")
        model = emb0.get("model")
        rec.check(
            "准备：知识库已发布版本在线，管理员可登录；GET /api/v1/knowledge/bases 返回 published=true 及数据集版本",
            bool(version_id) and bool(admin_t) and bases0["status"] == 200 and b0.get("published") is True
            and int(dig(b0, "dataset", "version_id") or 0) == int(version_id),
            expected=f"published=true; dataset.version_id={version_id}; embedding.provider/model 可用",
            actual=f"status={bases0['status']} published={b0.get('published')} version_id={dig(b0, 'dataset', 'version_id')} embedding={provider}/{model} dim={emb0.get('dimension')}",
        )
        if not version_id or not admin_t or not b0.get("published"):
            rec.end("缺少已发布知识库版本或管理员令牌，链路九中止")
            return

        # 基线：DB 与接口的「已审核在架」知识文档/分块/向量数量
        docs_before = int(db.scalar(
            "select count(*) from reco_kb_documents where dataset_version_id = %s and kb_code = 'care_routine' and review_status = 'approved' and is_active", (version_id,)) or 0)
        chunks_before = int(db.scalar(
            "select count(*) from reco_kb_chunks where dataset_version_id = %s and kb_code = 'care_routine' and review_status = 'approved' and is_active", (version_id,)) or 0)
        emb_before = int(db.scalar(
            "select count(*) from reco_kb_chunk_embeddings e join reco_kb_chunks c on c.id = e.chunk_id where c.dataset_version_id = %s and c.kb_code = 'care_routine' and c.review_status = 'approved' and c.is_active", (version_id,)) or 0)
        idx_before = int(db.scalar("select index_version from reco_index_meta where dataset_type = 'knowledge'") or 0)
        care0 = _care(b0)
        rec.check(
            "基线一致：/knowledge/bases 的 care_routine 文档数/分块数与数据库一致，向量表覆盖全部分块，记录当前 index_version",
            care0.get("documents") == docs_before and care0.get("chunks") == chunks_before
            and emb_before >= chunks_before and chunks_before > 0,
            expected="bases.documents/chunks == DB approved counts；embeddings ≥ chunks；chunks>0（知识库已发布）",
            actual=f"bases.documents={care0.get('documents')} db.docs={docs_before} bases.chunks={care0.get('chunks')} db.chunks={chunks_before} db.embeddings={emb_before} index_version={idx_before}",
        )

        # ------------------------------------------------------------ 1. 导入资料（待审核 pending）
        marker = f"蜜盾因子{suffix}"  # 12 字符，可被 extract_keywords 的空白切分 token 规则收录（2≤len≤12）
        title = f"{marker} 头皮舒缓洗护要点（联调测试资料）"
        section = "联调测试章节"
        source_citation = "发小蜜第八阶段全链路联调测试资料（合成文本，非医学结论）"
        verification_note = "联调测试专用，仅用于验证知识库链路，不作为护理建议依据"
        content = (
            f"{marker}（本次全链路联调专用检索标记，仅用于验证资料导入、审核与检索链路）。"
            "头皮舒缓洗护要点：头皮出油较快时，优先选择温和清洁、配方精简的洗发水，避免过度去脂与频繁烫染；"
            "洗头水温接近体温，用指腹轻柔按摩头皮，不要用指甲抓挠。"
            "头皮容易泛红或紧绷时，应减少高浓度酒精等刺激性成分，先在小范围试用并观察反应；"
            "若出现持续红肿、瘙痒或疼痛，请暂停使用并咨询专业人员。"
            "保持规律作息与稳定清洁频率，有助于改善头皮出油、发根扁塌与掉发困扰；吹发时先吹干发根，帮助发根蓬松。"
            "头屑与瘙痒明显时按产品说明使用去屑洗护产品，并与温和洗发水交替。"
            "以上内容为项目联调测试资料，不构成医疗建议。"
        )
        tags = ["头皮出油", "发根蓬松", "温和清洁", "规律作息", "掉发", "舒缓"]
        payload = {
            "kb_code": "care_routine",
            "title": title,
            "section": section,
            "tags": tags,
            "content": content,
            "source_citation": source_citation,
            "verification_note": verification_note,
            "review_status": "pending",
            "is_active": True,
        }
        created = _ops(api, admin_t, "POST", "/knowledge", body=payload)
        cbody = created["payload"] if isinstance(created["payload"], dict) else {}
        doc_id = cbody.get("id")
        doc_uid = cbody.get("doc_uid")
        reindex1 = cbody.get("reindex") if isinstance(cbody.get("reindex"), dict) else {}
        emb1 = reindex1.get("embedding") if isinstance(reindex1.get("embedding"), dict) else {}
        idx1 = reindex1.get("index") if isinstance(reindex1.get("index"), dict) else {}
        ver1 = reindex1.get("verification") if isinstance(reindex1.get("verification"), dict) else {}
        n_chunks = int(reindex1.get("chunks") or 0)
        rec.check(
            "导入资料成功：管理员 POST /api/v1/ops/knowledge 返回 201，生成 id 与 ops-admin- 前缀 doc_uid；review_status=pending、归入当前知识版本、is_active=true",
            created["status"] == 201 and bool(doc_id) and isinstance(doc_uid, str) and doc_uid.startswith("ops-admin-")
            and cbody.get("kb_code") == "care_routine" and cbody.get("title") == title
            and cbody.get("review_status") == "pending" and cbody.get("is_active") is True
            and int(cbody.get("dataset_version_id") or 0) == int(version_id),
            expected="201; id 非空; doc_uid=ops-admin-*; review_status=pending; dataset_version_id=当前知识版本; is_active=true",
            actual=f"status={created['status']} code={_ops_code(created['payload'])} id={doc_id} doc_uid={doc_uid} review_status={cbody.get('review_status')} version={cbody.get('dataset_version_id')} msg={support.dumps(cbody.get('detail') or cbody.get('message') or '', 200)}",
        )
        if created["status"] != 201 or not doc_id:
            rec.end(f"导入知识资料失败（HTTP {created['status']} / {_ops_code(created['payload'])}），后续链路中止")
            return

        # 数据库：文档行
        db_doc = db.one(
            "select id, doc_uid, dataset_version_id, kb_code, title, section, tags, review_status, is_active, is_demo, source_type, content_origin, content_hash, length(content) as content_len from reco_kb_documents where id = %s",
            (doc_id,),
        )
        rec.check(
            "导入资料落库：reco_kb_documents 新增 1 行 — review_status=pending、is_demo=false、dataset_version_id=当前版本、content_hash 为 64 位 SHA-256、正文完整",
            bool(db_doc) and db_doc["doc_uid"] == doc_uid and db_doc["review_status"] == "pending" and db_doc["is_active"] is True
            and db_doc["is_demo"] is False and int(db_doc["dataset_version_id"]) == int(version_id)
            and db_doc["kb_code"] == "care_routine" and db_doc["title"] == title and db_doc["section"] == section
            and db_doc["content_hash"] == __import__("hashlib").sha256(content.encode("utf-8")).hexdigest()
            and int(db_doc.get("content_len") or 0) == len(content),
            expected="reco_kb_documents: pending/is_active/is_demo=false/当前版本/sha256 一致/正文长度一致",
            actual=support.dumps({k: (str(v)[:60] if isinstance(v, (bytes, str)) else v) for k, v in (db_doc or {}).items() if k not in ("tags",)}, 420),
        )

        # 文本分块
        chunk_rows = db.query(
            "select id, chunk_index, section_path, content, char_count, content_hash, review_status, is_active, (search_text like %s) as search_text_has_marker, (search_vector is not null) as has_vector "
            "from reco_kb_chunks where document_id = %s order by chunk_index",
            (f"%{marker}%", doc_id),
        )
        rec.check(
            "文本分块入库：reco_kb_chunks 生成 ≥2 个分块（chunk_index 0..n-1 连续），每个分块 section_path=「标题 > 章节」、review_status=pending、is_active=true、有内容哈希与检索向量",
            len(chunk_rows) >= 2 and n_chunks == len(chunk_rows)
            and [r["chunk_index"] for r in chunk_rows] == list(range(len(chunk_rows)))
            and all(r["section_path"] == f"{title} > {section}" for r in chunk_rows)
            and all(r["review_status"] == "pending" and r["is_active"] is True for r in chunk_rows)
            and all(r["content_hash"] and len(r["content_hash"]) == 64 and r["has_vector"] is True for r in chunk_rows)
            and all(int(r["char_count"] or 0) == len(r["content"]) and int(r["char_count"]) <= 180 for r in chunk_rows)
            and chunk_rows[0]["search_text_has_marker"] is True and marker in chunk_rows[0]["content"],
            expected="chunks≥2; chunk_index 连续; section_path=标题 > 章节; 均 pending/active/有哈希/search_vector; 首块含联调标记",
            actual=f"reindex.chunks={n_chunks} db.chunks={len(chunk_rows)} first_chars={len(chunk_rows[0]['content']) if chunk_rows else 0} indexes={[r['chunk_index'] for r in chunk_rows][:8]} statuses={sorted({r['review_status'] for r in chunk_rows})} hashes_ok={all(len(r['content_hash'] or '') == 64 for r in chunk_rows)}",
        )

        chunk_ids = [r["id"] for r in chunk_rows]
        emb_rows = db.query(
            "select chunk_id, provider, model, dimension, is_demo_vector, semantic, (embedding is not null) as has_embedding from reco_kb_chunk_embeddings where chunk_id = ANY(%s)",
            (chunk_ids,),
        )
        emb_by_chunk = {r["chunk_id"]: r for r in emb_rows}
        rec.check(
            "文本向量化落库：每个分块在 reco_kb_chunk_embeddings 都有 1 条向量记录（provider/model/dimension 与 /knowledge/bases 的 embedding 配置一致，1024 维、embedding 非空）",
            len(emb_rows) == len(chunk_rows) and all(cid in emb_by_chunk for cid in chunk_ids)
            and all(r["provider"] == provider and r["model"] == model and int(r["dimension"] or 0) == int(emb0.get("dimension") or 1024)
                    and r["has_embedding"] is True for r in emb_rows),
            expected=f"embeddings 数 == chunks 数; provider={provider}; model={model}; dimension={emb0.get('dimension')}; embedding 非空",
            actual=f"db.embeddings={len(emb_rows)} chunks={len(chunk_rows)} providers={sorted({r['provider'] for r in emb_rows})} dims={sorted({int(r['dimension'] or 0) for r in emb_rows})} reindex.embedding={support.dumps(emb1, 220)}",
        )
        rec.check(
            "分块即触发索引重建：POST 响应 reindex.index.index_version = 基线+1、status=ready；embedding 配置与 /knowledge/bases 一致",
            bool(idx1) and int(idx1.get("index_version") or 0) == idx_before + 1 and idx1.get("status") == "ready"
            and emb1.get("provider") == provider and emb1.get("model") == model and int(emb1.get("dimension") or 0) == int(emb0.get("dimension") or 1024),
            expected=f"index_version={idx_before + 1}; status=ready; embedding.provider/model/dimension 一致",
            actual=f"index={support.dumps(idx1, 240)} reindex.embedding={support.dumps(emb1, 200)}",
        )
        rec.check(
            "待审核资料不做检索验证：pending 文档的 reindex.verification.performed=false（未审核通过的资料不进入检索）",
            ver1.get("performed") is False,
            expected="verification.performed=false", actual=f"verification={support.dumps(ver1, 240)}",
        )
        audit_create = int(db.scalar(
            "select count(*) from audit_logs where resource = 'knowledge' and resource_id = %s and action = 'ops.knowledge.create'", (str(doc_id),)) or 0)
        rec.check("操作留痕：audit_logs 记录 ops.knowledge.create", audit_create >= 1,
                  expected="audit_logs ≥1 条 ops.knowledge.create", actual=f"audit_rows={audit_create}")

        # ------------------------------------------------------------ 2. 审核前：不计入 bases、不被检索到
        bases1 = support.reco(api, "GET", "/knowledge/bases")
        b1 = bases1.get("data") if isinstance(bases1.get("data"), dict) else {}
        care1 = _care(b1)
        rec.check(
            "审核前不计入已发布知识库：/knowledge/bases 的 care_routine documents/chunks 与基线一致（pending 文档不对外可见）",
            bases1["status"] == 200 and care1.get("documents") == docs_before and care1.get("chunks") == chunks_before,
            expected=f"bases.documents={docs_before}; bases.chunks={chunks_before}",
            actual=f"status={bases1['status']} documents={care1.get('documents')} chunks={care1.get('chunks')}",
        )
        pre = support.reco(api, "GET", "/knowledge/search", params={"q": f"{marker} 头皮舒缓洗护要点", "top_k": 10})
        pre_data = pre.get("data") if isinstance(pre.get("data"), dict) else {}
        pre_results = pre_data.get("results") or []
        rec.check(
            "审核前 RAG 检索不返回：GET /api/v1/knowledge/search?q=<标记 头皮舒缓洗护要点> 返回 200，但结果中没有任何 doc_uid=本资料 / 含联调标记的分块",
            pre["status"] == 200 and not any(r.get("doc_uid") == doc_uid for r in pre_results)
            and not any(marker in (r.get("content") or "") for r in pre_results),
            expected="200; results 不含待审核文档",
            actual=f"status={pre['status']} results={len(pre_results)} hit_pending={any(r.get('doc_uid') == doc_uid for r in pre_results)} top_uids={[r.get('doc_uid') for r in pre_results][:4]}",
        )

        # ------------------------------------------------------------ 3. 审核通过
        upd = _ops(api, admin_t, "PUT", f"/knowledge/{doc_id}", body={"review_status": "approved"})
        ubody = upd["payload"] if isinstance(upd["payload"], dict) else {}
        reindex2 = ubody.get("reindex") if isinstance(ubody.get("reindex"), dict) else {}
        idx2 = reindex2.get("index") if isinstance(reindex2.get("index"), dict) else {}
        ver2 = reindex2.get("verification") if isinstance(reindex2.get("verification"), dict) else {}
        n_chunks2 = int(reindex2.get("chunks") or 0)
        rec.check(
            "审核通过：PUT /api/v1/ops/knowledge/{id} {review_status:approved} 返回 200，状态变为 approved，并重新分块+向量化+重建索引（index_version=基线+2、status=ready）",
            upd["status"] == 200 and ubody.get("review_status") == "approved" and n_chunks2 >= 2
            and bool(idx2) and int(idx2.get("index_version") or 0) == idx_before + 2 and idx2.get("status") == "ready",
            expected=f"200; review_status=approved; reindex.chunks≥2; index_version={idx_before + 2}; status=ready",
            actual=f"status={upd['status']} code={_ops_code(updated_payload := upd['payload'])} review_status={ubody.get('review_status')} chunks={n_chunks2} index={support.dumps(idx2, 240)}",
        )
        rec.check(
            "审核通过后服务端自检检索：reindex.verification.performed=true、hit=true（用标题前 16 字检索能命中本资料）",
            ver2.get("performed") is True and ver2.get("hit") is True and int(ver2.get("returned") or 0) >= 1,
            expected="verification{performed:true, hit:true}",
            actual=support.dumps(ver2, 360),
        )

        db_doc2 = db.one("select review_status, is_active, dataset_version_id, updated_at from reco_kb_documents where id = %s", (doc_id,))
        chunk_rows2 = db.query(
            "select id, chunk_index, review_status, is_active, content_hash from reco_kb_chunks where document_id = %s order by chunk_index", (doc_id,))
        chunk_ids2 = [r["id"] for r in chunk_rows2]
        emb_rows2 = db.query("select chunk_id, provider, dimension from reco_kb_chunk_embeddings where chunk_id = ANY(%s)", (chunk_ids2,))
        rec.check(
            "审核结果与重建落库：reco_kb_documents.review_status=approved；重新分块后所有分块 review_status=approved、is_active=true、数量=reindex.chunks；新分块全部有向量；分块 ID 已更新（旧块删除重建）",
            bool(db_doc2) and db_doc2["review_status"] == "approved" and db_doc2["is_active"] is True
            and len(chunk_rows2) == n_chunks2 and n_chunks2 == len(chunk_rows)
            and all(r["review_status"] == "approved" and r["is_active"] is True and r["content_hash"] for r in chunk_rows2)
            and len(emb_rows2) == len(chunk_rows2) and {r["chunk_id"] for r in emb_rows2} == set(chunk_ids2)
            and all(r["provider"] == provider and int(r["dimension"] or 0) == int(emb0.get("dimension") or 1024) for r in emb_rows2)
            and set(chunk_ids2).isdisjoint(set(chunk_ids)),
            expected="doc approved; chunks 全部 approved/active; embeddings 数=chunks 数且为新分块; chunk IDs 重建",
            actual=f"db.review_status={db_doc2 and db_doc2['review_status']} db.chunks={len(chunk_rows2)} db.embeddings={len(emb_rows2)} chunks_rebuilt={set(chunk_ids2).isdisjoint(set(chunk_ids))}",
        )
        audit_update = int(db.scalar(
            "select count(*) from audit_logs where resource = 'knowledge' and resource_id = %s and action = 'ops.knowledge.update'", (str(doc_id),)) or 0)
        audit_revec = int(db.scalar(
            "select count(*) from audit_logs where resource = 'knowledge' and resource_id = %s and action = 'ops.knowledge.revectorize'", (str(doc_id),)) or 0)
        rec.check("审核与向量化留痕：audit_logs 记录 ops.knowledge.update 与 ops.knowledge.revectorize",
                  audit_update >= 1 and audit_revec >= 2,
                  expected="audit_logs: update ≥1, revectorize ≥2（创建 + 审核各一次）",
                  actual=f"update={audit_update} revectorize={audit_revec}")

        # ------------------------------------------------------------ 4. RAG 检索
        bases2 = support.reco(api, "GET", "/knowledge/bases")
        b2 = bases2.get("data") if isinstance(bases2.get("data"), dict) else {}
        care2 = _care(b2)
        db_docs_now = int(db.scalar(
            "select count(*) from reco_kb_documents where dataset_version_id = %s and kb_code = 'care_routine' and review_status = 'approved' and is_active", (version_id,)) or 0)
        db_chunks_now = int(db.scalar(
            "select count(*) from reco_kb_chunks where dataset_version_id = %s and kb_code = 'care_routine' and review_status = 'approved' and is_active", (version_id,)) or 0)
        rec.check(
            "审核后对外可见且口径一致：/knowledge/bases 的 care_routine documents=基线+1、chunks=基线+分块数，与数据库已审核统计一致",
            bases2["status"] == 200 and care2.get("documents") == docs_before + 1 and care2.get("chunks") == chunks_before + n_chunks2
            and db_docs_now == docs_before + 1 and db_chunks_now == chunks_before + n_chunks2,
            expected=f"bases.documents={docs_before + 1} chunks={chunks_before + n_chunks2}",
            actual=f"bases.documents={care2.get('documents')} bases.chunks={care2.get('chunks')} db.docs={db_docs_now} db.chunks={db_chunks_now}",
        )
        db_idx_now = int(db.scalar("select index_version from reco_index_meta where dataset_type = 'knowledge'") or 0)
        rec.check(
            "索引版本与响应一致：数据库 reco_index_meta.index_version 与审核响应一致（基线+2）",
            db_idx_now == idx_before + 2 and int(idx2.get("index_version") or 0) == db_idx_now,
            expected=f"db index_version={idx_before + 2}", actual=f"db={db_idx_now} resp={idx2.get('index_version')}",
        )

        rag_q = f"{marker} 头皮舒缓洗护要点"
        rag = support.reco(api, "GET", "/knowledge/search", params={"q": rag_q, "top_k": 5, "kb_code": "care_routine"})
        rag_data = rag.get("data") if isinstance(rag.get("data"), dict) else {}
        rag_results = rag_data.get("results") or []
        hit = next((r for r in rag_results if r.get("doc_uid") == doc_uid), None)
        retrieval = rag_data.get("retrieval") or {}
        rec.check(
            "RAG 检索命中：GET /api/v1/knowledge/search?q=<标记 头皮舒缓洗护要点>&top_k=5&kb_code=care_routine 返回 200，结果含本资料 doc_uid",
            rag["status"] == 200 and hit is not None,
            expected="200; results 含 doc_uid=" + str(doc_uid),
            actual=f"status={rag['status']} results={len(rag_results)} keywords={rag_data.get('keywords')} hit={'yes' if hit else 'no'} top_uids={[r.get('doc_uid') for r in rag_results]}",
            evidence={"keywords": rag_data.get("keywords"), "top": [{"doc_uid": r.get("doc_uid"), "sources": r.get("sources"), "rrf_score": r.get("rrf_score"), "keyword_hits": r.get("keyword_hits")} for r in rag_results[:3]]},
        )
        if hit is not None:
            rec.check(
                "检索结果字段正确：标题/知识域/章节路径/正文含联调标记/来源引用/核验说明/is_demo=false 与后台导入一致；来源标记含词法 lexical、keyword_hits≥1、rrf_score>0",
                hit.get("title") == title and hit.get("kb_code") == "care_routine" and hit.get("kb_label")
                and hit.get("section_path") == f"{title} > {section}" and marker in (hit.get("content") or "")
                and hit.get("source_citation") == source_citation and hit.get("verification_note") == verification_note
                and hit.get("is_demo") is False and "lexical" in (hit.get("sources") or [])
                and int(hit.get("keyword_hits") or 0) >= 1 and float(hit.get("rrf_score") or 0) > 0
                and float(hit.get("rrf_norm") or 0) > 0,
                expected="title/section_path/source_citation/verification_note 一致; content 含标记; is_demo=false; sources 含 lexical; keyword_hits≥1; rrf>0",
                actual=support.dumps({k: hit.get(k) for k in ("doc_uid", "title", "kb_code", "kb_label", "section_path", "keywords" if False else "sources", "keyword_hits", "lexical_rank", "vector_rank", "rrf_score", "rrf_norm", "is_demo", "source_citation")}, 420) + f" content_len={len(hit.get('content') or '')}",
            )
        rec.check(
            "混合检索双路生效：retrieval.lexical.used=true（PostgreSQL 词法）、retrieval.vector.used=true（1024 维 Embedding 向量召回）、fusion=RRF；结果数据集指向当前已发布版本",
            retrieval.get("lexical", {}).get("used") is True and retrieval.get("vector", {}).get("used") is True
            and dig(retrieval, "vector", "returned") is not None and dig(retrieval, "fusion", "method") == "RRF"
            and dig(rag_data, "dataset", "version_id") == version_id and dig(rag_data, "dataset", "is_current") is True,
            expected=f"lexical.used=true; vector.used=true; fusion=RRF; dataset.version_id={version_id}, is_current=true",
            actual=f"mode={retrieval.get('mode')} degraded={retrieval.get('degraded')} reasons={retrieval.get('degraded_reasons')} vector={support.dumps(retrieval.get('vector'), 180)} lexical_returned={dig(retrieval, 'lexical', 'returned')} fusion={support.dumps(retrieval.get('fusion'), 120)}",
        )

        # ------------------------------------------------------------ 5. 报告引用（新跑一份 AI 分析）
        q = harness.default_questionnaire(notes=f"phase8 E2E：链路九知识库引用验证 {suffix}，希望改善发根扁塌。")
        out = support.run_uc_analysis(api, support.primary_user(api, state)["token"], q, nickname="蜜友小禾")
        terminal = (out.get("snapshot") or {}).get("state")
        rep = out.get("report") if isinstance(out.get("report"), dict) else {}
        content_of_report = out.get("content") if isinstance(out.get("content"), dict) else {}
        sources = dig(content_of_report, "retrieval", "sources") or []
        cited = next((s for s in sources if isinstance(s, dict) and s.get("id") == doc_uid), None)
        rec.check(
            "生成新报告：AI 分析任务终态完成并产出报告（GET /api/v1/user-center/analyses/{id}/report → 200）",
            out.get("report_status") == 200 and bool(out.get("analysis_id")) and terminal in ("completed",) and bool(content_of_report),
            expected="report_status=200; state=completed; content 非空",
            actual=f"analysis_id={out.get('analysis_id')} state={terminal} report_status={out.get('report_status')} sources={len(sources)}",
        )
        rec.check(
            "报告引用已审核知识资料：报告 content.retrieval.sources 含 {id=本资料 doc_uid, title=本资料标题}，且来源总数 ≤6（契约上限）；retrieval.meta.published_knowledge 记录补充引用",
            cited is not None and cited.get("title") == title and 0 < len(sources) <= 6
            and doc_uid in (dig(content_of_report, "retrieval", "meta", "published_knowledge", "reco_ids") or []),
            expected=f"retrieval.sources 含 id={doc_uid}; sources≤6; meta.published_knowledge.reco_ids 含该 id",
            actual=f"sources={support.dumps(sources, 420)} meta_published={support.dumps(dig(content_of_report, 'retrieval', 'meta', 'published_knowledge'), 200)}",
        )
        md = out["report"].get("markdown") if isinstance(out.get("report"), dict) else ""
        md = md if isinstance(md, str) else ""
        rec.check(
            "报告正文体现引用：Markdown「依据与可追溯信息」列出该资料标题与 doc_uid",
            title in md and doc_uid in md,
            expected="markdown 含资料标题与 doc_uid",
            actual=f"markdown_len={len(md)} title_in={title in md} uid_in={doc_uid in md}",
        )

        # ------------------------------------------------------------ 6. 删除测试资料（清理 + 校验）
        dele = _ops(api, admin_t, "DELETE", f"/knowledge/{doc_id}")
        dbody = dele["payload"] if isinstance(dele["payload"], dict) else {}
        reindex3 = dbody.get("reindex") if isinstance(dbody.get("reindex"), dict) else {}
        deleted = dele["status"] == 200 and dbody.get("deleted") is True
        db_left_doc = int(db.scalar("select count(*) from reco_kb_documents where id = %s", (doc_id,)) or 0)
        db_left_chunks = int(db.scalar("select count(*) from reco_kb_chunks where document_id = %s", (doc_id,)) or 0)
        db_left_emb = int(db.scalar("select count(*) from reco_kb_chunk_embeddings where chunk_id = ANY(%s)", (chunk_ids2,)) or 0)
        post = support.reco(api, "GET", "/knowledge/search", params={"q": rag_q, "top_k": 10, "kb_code": "care_routine"})
        post_data = post.get("data") if isinstance(post.get("data"), dict) else {}
        post_results = post_data.get("results") or []
        bases3 = support.reco(api, "GET", "/knowledge/bases")
        b3 = bases3.get("data") if isinstance(bases3.get("data"), dict) else {}
        care3 = _care(b3)
        rec.check(
            "删除测试资料：DELETE /api/v1/ops/knowledge/{id} 返回 200 deleted=true；文档/分块/向量三表清空；索引重建（index_version=基线+3）；/knowledge/bases 计数回落至基线；检索不再返回该资料",
            deleted and db_left_doc == 0 and db_left_chunks == 0 and db_left_emb == 0
            and int(reindex3.get("index_version") or 0) == idx_before + 3
            and bases3["status"] == 200 and care3.get("documents") == docs_before and care3.get("chunks") == chunks_before
            and post["status"] == 200 and not any(r.get("doc_uid") == doc_uid for r in post_results)
            and not any(marker in (r.get("content") or "") for r in post_results),
            expected=f"deleted=true; db docs/chunks/embeddings=0; index_version={idx_before + 3}; bases 回落 {docs_before}/{chunks_before}; 检索不含该资料",
            actual=f"delete_status={dele['status']} deleted={dbody.get('deleted')} left_doc={db_left_doc} left_chunks={db_left_chunks} left_emb={db_left_emb} idx={reindex3.get('index_version')} bases={care3.get('documents')}/{care3.get('chunks')} search_hit={any(r.get('doc_uid') == doc_uid for r in post_results)}",
        )

        rec.end("链路九走通：导入(pending) → 审核(approved) → 分块 → 1024维向量化 → RAG 混合检索命中 → AI 报告引用 → 删除清理")
    except Exception as exc:  # noqa: BLE001
        rec.check("链路九执行未抛出未预期异常", False, expected="链路执行完成", actual=f"{type(exc).__name__}: {exc}")
        rec.end(f"异常中止：{type(exc).__name__}: {exc}")
    finally:
        if doc_id and not deleted:
            try:
                _ops(api, support.admin_token(api, state), "DELETE", f"/knowledge/{doc_id}")
            except Exception:  # noqa: BLE001
                pass
