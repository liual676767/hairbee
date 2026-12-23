-- =============================================================================
-- 发小蜜 HairBee · 第四阶段（推荐引擎 / 四大专业知识库 / 商品数据库）
-- 增量迁移 0001_reco_init.sql
--
-- 约定：
--   * 仅新增 reco_* 前缀的数据表与索引，不修改、不删除任何其他模块的表/数据；
--   * 依赖扩展：vector（pgvector >= 0.6）；词法检索使用内置 ILIKE + to_tsvector/GIN（不依赖 pg_trgm）；
--   * 向量维度统一 1024：与 text-embedding-v3 默认维度一致；离线演示/测试使用的
--     本地哈希向量（local_hash）同样输出 1024 维，字段 is_demo_vector 明确标记；
--   * 演示商品约束：is_demo = TRUE 时 purchase_url 必须为 NULL（禁止生成未验证购买链接）。
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS vector;

-- -----------------------------------------------------------------------------
-- 数据集版本（商品库 / 知识库各自独立版本线）
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS reco_dataset_versions (
    id                  BIGSERIAL PRIMARY KEY,
    dataset_type        VARCHAR(20)  NOT NULL CHECK (dataset_type IN ('product', 'knowledge')),
    version_tag         VARCHAR(80)  NOT NULL,
    status              VARCHAR(20)  NOT NULL DEFAULT 'draft'
                        CHECK (status IN ('draft', 'in_review', 'published', 'archived')),
    is_current          BOOLEAN      NOT NULL DEFAULT FALSE,
    source_paths        JSONB        NOT NULL DEFAULT '[]'::jsonb,
    manifest            JSONB        NOT NULL DEFAULT '{}'::jsonb,
    stats               JSONB        NOT NULL DEFAULT '{}'::jsonb,
    checksum            VARCHAR(64)  NOT NULL,
    embedding_provider  VARCHAR(40),
    embedding_model     VARCHAR(80),
    embedding_dim       INTEGER,
    embedding_is_demo   BOOLEAN,
    created_by          VARCHAR(80)  NOT NULL DEFAULT 'system',
    reviewed_by         VARCHAR(80),
    reviewed_at         TIMESTAMPTZ,
    published_by        VARCHAR(80),
    published_at        TIMESTAMPTZ,
    notes               TEXT         NOT NULL DEFAULT '',
    created_at          TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT uq_reco_dataset_versions_tag UNIQUE (dataset_type, version_tag)
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_reco_dataset_versions_current
    ON reco_dataset_versions (dataset_type) WHERE is_current;

-- -----------------------------------------------------------------------------
-- 商品主表（每个数据集版本一份不可变快照）
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS reco_products (
    id                   UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_version_id   BIGINT       NOT NULL REFERENCES reco_dataset_versions(id) ON DELETE CASCADE,
    product_uid          VARCHAR(64)  NOT NULL,
    name                 VARCHAR(200) NOT NULL,
    brand                VARCHAR(120) NOT NULL,
    brand_code           VARCHAR(60)  NOT NULL,
    category             VARCHAR(40)  NOT NULL,
    price_cents          INTEGER      NOT NULL CHECK (price_cents >= 0),
    net_content_ml       INTEGER      CHECK (net_content_ml IS NULL OR net_content_ml > 0),
    target_hair_types    JSONB        NOT NULL DEFAULT '[]'::jsonb,
    target_scalp_types   JSONB        NOT NULL DEFAULT '[]'::jsonb,
    efficacy_tags        JSONB        NOT NULL DEFAULT '[]'::jsonb,
    free_from            JSONB        NOT NULL DEFAULT '[]'::jsonb,
    fragrance_level      VARCHAR(20)  NOT NULL DEFAULT 'none',
    ph_value             NUMERIC(4, 2),
    irritation_risk      VARCHAR(20)  NOT NULL DEFAULT 'medium',
    cautions_tags        JSONB        NOT NULL DEFAULT '[]'::jsonb,
    claim_type           VARCHAR(20)  NOT NULL DEFAULT 'ordinary',
    claim_text           TEXT         NOT NULL DEFAULT '',
    registration_no      VARCHAR(80),
    registration_status  VARCHAR(30)  NOT NULL DEFAULT 'demo_placeholder',
    age_min              INTEGER      NOT NULL DEFAULT 12,
    usage                TEXT         NOT NULL DEFAULT '',
    cautions             TEXT         NOT NULL DEFAULT '',
    description          TEXT         NOT NULL DEFAULT '',
    is_demo              BOOLEAN      NOT NULL DEFAULT TRUE,
    data_source          VARCHAR(80)  NOT NULL DEFAULT 'synthetic_demo_dataset',
    demo_notice          TEXT         NOT NULL DEFAULT '',
    purchase_url         TEXT,
    review_status        VARCHAR(20)  NOT NULL DEFAULT 'pending'
                         CHECK (review_status IN ('pending', 'approved', 'rejected', 'needs_changes')),
    is_active            BOOLEAN      NOT NULL DEFAULT TRUE,
    content_hash         VARCHAR(64)  NOT NULL,
    search_text          TEXT         NOT NULL DEFAULT '',
    search_vector        TSVECTOR,
    raw                  JSONB        NOT NULL DEFAULT '{}'::jsonb,
    created_at           TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at           TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT uq_reco_products_version_uid UNIQUE (dataset_version_id, product_uid),
    CONSTRAINT ck_reco_demo_product_no_purchase_url CHECK ((NOT is_demo) OR purchase_url IS NULL),
    CONSTRAINT ck_reco_price_cents CHECK (price_cents BETWEEN 0 AND 100000000)
);

CREATE INDEX IF NOT EXISTS ix_reco_products_version_status
    ON reco_products (dataset_version_id, review_status, is_active);
CREATE INDEX IF NOT EXISTS ix_reco_products_brand_code ON reco_products (brand_code);
CREATE INDEX IF NOT EXISTS ix_reco_products_category ON reco_products (category);
CREATE INDEX IF NOT EXISTS ix_reco_products_price ON reco_products (price_cents);
CREATE INDEX IF NOT EXISTS ix_reco_products_search_fts
    ON reco_products USING GIN (search_vector);

-- 商品成分（按标签顺序保存，位置越小含量通常越高）
CREATE TABLE IF NOT EXISTS reco_product_ingredients (
    id               BIGSERIAL PRIMARY KEY,
    product_id       UUID         NOT NULL REFERENCES reco_products(id) ON DELETE CASCADE,
    position         INTEGER      NOT NULL,
    inci_name        VARCHAR(160) NOT NULL,
    display_name     VARCHAR(160) NOT NULL,
    canonical_group  VARCHAR(80),
    functions        JSONB        NOT NULL DEFAULT '[]'::jsonb,
    safety_flags     JSONB        NOT NULL DEFAULT '[]'::jsonb,
    is_key_active    BOOLEAN      NOT NULL DEFAULT FALSE,
    note             TEXT         NOT NULL DEFAULT '',
    CONSTRAINT uq_reco_product_ingredient_pos UNIQUE (product_id, position)
);

CREATE INDEX IF NOT EXISTS ix_reco_ingredients_group ON reco_product_ingredients (canonical_group);
CREATE INDEX IF NOT EXISTS ix_reco_ingredients_inci_lower ON reco_product_ingredients (lower(inci_name));

-- 商品级向量（商品文档的整体向量，用于召回）
CREATE TABLE IF NOT EXISTS reco_product_embeddings (
    id              BIGSERIAL PRIMARY KEY,
    product_id      UUID         NOT NULL REFERENCES reco_products(id) ON DELETE CASCADE,
    provider        VARCHAR(40)  NOT NULL,
    model           VARCHAR(80)  NOT NULL,
    dimension       INTEGER      NOT NULL,
    is_demo_vector  BOOLEAN      NOT NULL DEFAULT TRUE,
    semantic        BOOLEAN      NOT NULL DEFAULT FALSE,
    content_hash    VARCHAR(64)  NOT NULL,
    embedding       VECTOR(1024) NOT NULL,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT uq_reco_product_embedding UNIQUE (product_id, provider, model)
);

CREATE INDEX IF NOT EXISTS ix_reco_product_embeddings_hnsw
    ON reco_product_embeddings USING hnsw (embedding vector_cosine_ops);

-- -----------------------------------------------------------------------------
-- 四大专业知识库：文档 + 分块 + 分块向量
--   kb_code: ingredient（成分知识库） / scalp_hair（头皮与发质护理知识库）
--            regulation（法规与合规知识库） / care_routine（洗护方法与功效证据知识库）
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS reco_kb_documents (
    id                 BIGSERIAL PRIMARY KEY,
    dataset_version_id BIGINT       NOT NULL REFERENCES reco_dataset_versions(id) ON DELETE CASCADE,
    doc_uid            VARCHAR(80)  NOT NULL,
    kb_code            VARCHAR(30)  NOT NULL
                       CHECK (kb_code IN ('ingredient', 'scalp_hair', 'regulation', 'care_routine')),
    title              VARCHAR(200) NOT NULL,
    section            VARCHAR(120) NOT NULL DEFAULT '',
    tags               JSONB        NOT NULL DEFAULT '[]'::jsonb,
    content            TEXT         NOT NULL,
    source_type        VARCHAR(40)  NOT NULL DEFAULT 'curated_general_knowledge',
    source_citation    TEXT         NOT NULL DEFAULT '',
    content_origin     VARCHAR(60)  NOT NULL DEFAULT 'project_curated',
    verification_note  TEXT         NOT NULL DEFAULT '',
    is_demo            BOOLEAN      NOT NULL DEFAULT FALSE,
    review_status      VARCHAR(20)  NOT NULL DEFAULT 'pending'
                       CHECK (review_status IN ('pending', 'approved', 'rejected', 'needs_changes')),
    is_active          BOOLEAN      NOT NULL DEFAULT TRUE,
    content_hash       VARCHAR(64)  NOT NULL,
    metadata           JSONB        NOT NULL DEFAULT '{}'::jsonb,
    raw                JSONB        NOT NULL DEFAULT '{}'::jsonb,
    created_at         TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT uq_reco_kb_documents_version_uid UNIQUE (dataset_version_id, doc_uid)
);

CREATE INDEX IF NOT EXISTS ix_reco_kb_documents_version_kb
    ON reco_kb_documents (dataset_version_id, kb_code, review_status, is_active);

CREATE TABLE IF NOT EXISTS reco_kb_chunks (
    id                 BIGSERIAL PRIMARY KEY,
    document_id        BIGINT       NOT NULL REFERENCES reco_kb_documents(id) ON DELETE CASCADE,
    dataset_version_id BIGINT       NOT NULL REFERENCES reco_dataset_versions(id) ON DELETE CASCADE,
    kb_code            VARCHAR(30)  NOT NULL,
    doc_uid            VARCHAR(80)  NOT NULL,
    chunk_index        INTEGER      NOT NULL,
    section_path       VARCHAR(240) NOT NULL DEFAULT '',
    content            TEXT         NOT NULL,
    char_count         INTEGER      NOT NULL,
    content_hash       VARCHAR(64)  NOT NULL,
    review_status      VARCHAR(20)  NOT NULL DEFAULT 'pending'
                       CHECK (review_status IN ('pending', 'approved', 'rejected', 'needs_changes')),
    is_active          BOOLEAN      NOT NULL DEFAULT TRUE,
    search_text        TEXT         NOT NULL DEFAULT '',
    search_vector      TSVECTOR,
    created_at         TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT uq_reco_kb_chunk_doc_index UNIQUE (document_id, chunk_index)
);

CREATE INDEX IF NOT EXISTS ix_reco_kb_chunks_version_kb
    ON reco_kb_chunks (dataset_version_id, kb_code, review_status, is_active);
CREATE INDEX IF NOT EXISTS ix_reco_kb_chunks_search_fts
    ON reco_kb_chunks USING GIN (search_vector);

CREATE TABLE IF NOT EXISTS reco_kb_chunk_embeddings (
    id              BIGSERIAL PRIMARY KEY,
    chunk_id        BIGINT       NOT NULL REFERENCES reco_kb_chunks(id) ON DELETE CASCADE,
    provider        VARCHAR(40)  NOT NULL,
    model           VARCHAR(80)  NOT NULL,
    dimension       INTEGER      NOT NULL,
    is_demo_vector  BOOLEAN      NOT NULL DEFAULT TRUE,
    semantic        BOOLEAN      NOT NULL DEFAULT FALSE,
    content_hash    VARCHAR(64)  NOT NULL,
    embedding       VECTOR(1024) NOT NULL,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT uq_reco_kb_chunk_embedding UNIQUE (chunk_id, provider, model)
);

CREATE INDEX IF NOT EXISTS ix_reco_kb_chunk_embeddings_hnsw
    ON reco_kb_chunk_embeddings USING hnsw (embedding vector_cosine_ops);

-- -----------------------------------------------------------------------------
-- 审核记录（商品与知识文档各一条；审核通过后才可发布/被推荐）
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS reco_review_records (
    id                  BIGSERIAL PRIMARY KEY,
    dataset_version_id  BIGINT       NOT NULL REFERENCES reco_dataset_versions(id) ON DELETE CASCADE,
    target_type         VARCHAR(20)  NOT NULL CHECK (target_type IN ('product', 'kb_document')),
    target_ref          VARCHAR(80)  NOT NULL,
    target_uid          VARCHAR(80)  NOT NULL,
    target_label        VARCHAR(240) NOT NULL DEFAULT '',
    decision            VARCHAR(20)  NOT NULL DEFAULT 'pending'
                        CHECK (decision IN ('pending', 'approved', 'rejected', 'needs_changes')),
    suggested_decision  VARCHAR(20)  NOT NULL DEFAULT 'approved'
                        CHECK (suggested_decision IN ('approved', 'rejected', 'needs_changes')),
    auto_checks         JSONB        NOT NULL DEFAULT '{}'::jsonb,
    issues              JSONB        NOT NULL DEFAULT '[]'::jsonb,
    reviewer            VARCHAR(80),
    review_note         TEXT         NOT NULL DEFAULT '',
    created_at          TIMESTAMPTZ  NOT NULL DEFAULT now(),
    decided_at          TIMESTAMPTZ,
    CONSTRAINT uq_reco_review_target UNIQUE (dataset_version_id, target_type, target_ref)
);

CREATE INDEX IF NOT EXISTS ix_reco_review_version_decision
    ON reco_review_records (dataset_version_id, decision);

-- -----------------------------------------------------------------------------
-- 索引元数据 / 管道运行记录
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS reco_index_meta (
    id                 BIGSERIAL PRIMARY KEY,
    dataset_type       VARCHAR(20)  NOT NULL UNIQUE CHECK (dataset_type IN ('product', 'knowledge')),
    dataset_version_id BIGINT       REFERENCES reco_dataset_versions(id) ON DELETE SET NULL,
    index_version      INTEGER      NOT NULL DEFAULT 0,
    status             VARCHAR(20)  NOT NULL DEFAULT 'empty',
    detail             JSONB        NOT NULL DEFAULT '{}'::jsonb,
    updated_at         TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS reco_pipeline_runs (
    id                  BIGSERIAL PRIMARY KEY,
    dataset_type        VARCHAR(20)  NOT NULL,
    dataset_version_id  BIGINT       REFERENCES reco_dataset_versions(id) ON DELETE SET NULL,
    operation           VARCHAR(30)  NOT NULL,
    status              VARCHAR(20)  NOT NULL DEFAULT 'running',
    actor               VARCHAR(80)  NOT NULL DEFAULT 'system',
    stats               JSONB        NOT NULL DEFAULT '{}'::jsonb,
    error_message       TEXT,
    started_at          TIMESTAMPTZ  NOT NULL DEFAULT now(),
    finished_at         TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS ix_reco_pipeline_runs_type_time
    ON reco_pipeline_runs (dataset_type, started_at DESC);

-- -----------------------------------------------------------------------------
-- 推荐结果快照与用户反馈
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS reco_recommendations (
    id                 UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    user_key           VARCHAR(80)  NOT NULL,
    dataset_version_id BIGINT       NOT NULL REFERENCES reco_dataset_versions(id) ON DELETE CASCADE,
    index_version      INTEGER      NOT NULL DEFAULT 0,
    engine_version     VARCHAR(20)  NOT NULL,
    request_hash       VARCHAR(64)  NOT NULL,
    request_json       JSONB        NOT NULL,
    response_json      JSONB        NOT NULL,
    created_at         TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_reco_recommendations_user_time
    ON reco_recommendations (user_key, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_reco_recommendations_hash
    ON reco_recommendations (request_hash);

CREATE TABLE IF NOT EXISTS reco_feedback (
    id                 UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    recommendation_id  UUID         REFERENCES reco_recommendations(id) ON DELETE SET NULL,
    user_key           VARCHAR(80)  NOT NULL,
    product_id         UUID         NOT NULL REFERENCES reco_products(id) ON DELETE CASCADE,
    product_uid        VARCHAR(64)  NOT NULL,
    action             VARCHAR(30)  NOT NULL
                       CHECK (action IN ('like', 'dislike', 'not_suitable', 'irritation',
                                         'purchased', 'would_repurchase', 'neutral')),
    rating             SMALLINT     CHECK (rating IS NULL OR rating BETWEEN 1 AND 5),
    reason_tags        JSONB        NOT NULL DEFAULT '[]'::jsonb,
    comment            TEXT         NOT NULL DEFAULT '',
    created_at         TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_reco_feedback_user_time
    ON reco_feedback (user_key, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_reco_feedback_product ON reco_feedback (product_id);
