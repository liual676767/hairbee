"""发小蜜 HairBee · 第四阶段：推荐引擎 / 四大专业知识库 / 商品数据库（feature/04-recommendation）。

模块边界：本包只读写 reco_* 前缀表（PostgreSQL + pgvector），不修改其他阶段的模型与表结构。
对外入口：
  * app.recommendation.api:router        —— FastAPI 路由（挂载到 /api/v1）
  * app.recommendation.engine:RecommendationEngine
  * app.recommendation.pipeline:PipelineService
  * app.recommendation.knowledge_search:KnowledgeSearchService
"""
from .constants import ENGINE_VERSION

__all__ = ["ENGINE_VERSION"]
