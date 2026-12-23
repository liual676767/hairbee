"""数据库模型统一导出，供 Alembic 自动发现。

第六阶段合并说明（冲突 C-01）：
- 第一阶段把模型放在包 `app/models/`（`account.py`，使用 `app.core.database.Base`）；
- 第三阶段把模型放在模块 `app/models.py`（使用自己的 `Base`，含 pgvector 列）；
- 第五阶段 `app/user_center/models.py` 通过 `from ..models import Base, new_id` 复用第三阶段的 Base。

Python 在同一目录下同时存在 `models/` 包与 `models.py` 时会优先解析包，
因此第六阶段把第三阶段的 `app/models.py` 原样移动为 `app/models/ai_models.py`（内容零改动），
并在本文件里把它重新导出，使第三/五阶段所有 `from .models import ...` / `from ..models import ...`
语句无需修改即可继续工作。

两个 Base 保持分离、互不污染：
- `app.core.database.Base`（第一阶段）→ Alembic `target_metadata`，只含 13 张基础域表；
- `app.models.ai_models.Base`（第三阶段）→ 由 `Database.init_schema()` 幂等 `create_all`，
  含 analyses/photos/questionnaires/agent_runs/ai_calls/state_events/reports/knowledge_chunks
  以及第五阶段注册的 22 张 `uc_*` 表。
"""

from app.models.account import (
    AdminUser,
    AuditLog,
    DeletionRequest,
    Permission,
    RefreshToken,
    Role,
    SystemSetting,
    User,
    UserConsent,
    UserIdentity,
    UserPreference,
    UserProfile,
    role_permissions,
)
from app.models.ai_models import (
    AICall,
    AgentRun,
    Analysis,
    Base,
    KnowledgeChunk,
    Photo,
    Questionnaire,
    Report,
    StateEvent,
    new_id,
    utcnow,
)
from app.models.phase10 import (
    EvalRun,
    EvalSample,
    ModelVersion,
    ProductFeedback,
    TuningDataset,
    TuningSample,
)

__all__ = [
    # 第一阶段（基础域，Base = app.core.database.Base）
    "AdminUser",
    "AuditLog",
    "DeletionRequest",
    "Permission",
    "RefreshToken",
    "Role",
    "SystemSetting",
    "User",
    "UserConsent",
    "UserIdentity",
    "UserPreference",
    "UserProfile",
    "role_permissions",
    # 第三阶段（AI 域，Base = 本包 ai_models.Base）
    "AICall",
    "AgentRun",
    "Analysis",
    "Base",
    "KnowledgeChunk",
    "Photo",
    "Questionnaire",
    "Report",
    "StateEvent",
    "new_id",
    "utcnow",
    # 第十阶段（AI 域 Base）
    "EvalRun",
    "EvalSample",
    "ModelVersion",
    "ProductFeedback",
    "TuningDataset",
    "TuningSample",
]
