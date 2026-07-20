"""APG task-set contracts, persistence, batching, and evaluation."""

from .apg_task_batching import APGCollatedTaskBatch, APGTaskBatchSampler, collate_apg_tasks
from .apg_task_evaluation import (
    APGEvaluationSummary,
    APGTaskEvaluation,
    APGTaskEvaluationConfig,
    APGTaskEvaluator,
)
from .apg_task_io import APGTaskSetManifest, load_apg_task_set, save_apg_task_set
from .apg_tasks import (
    APGMapSpec,
    APGOracleAudit,
    APGTask,
    APGTaskFamily,
    APGTaskSet,
    APGTaskSetConfig,
    APGTaskSplit,
    canonical_maps,
    generate_apg_task_set,
    map_content_hash,
    task_content_signature,
)

__all__ = [
    "APGCollatedTaskBatch", "APGEvaluationSummary", "APGMapSpec", "APGOracleAudit",
    "APGTask", "APGTaskBatchSampler", "APGTaskEvaluation", "APGTaskEvaluationConfig",
    "APGTaskEvaluator", "APGTaskFamily", "APGTaskSet", "APGTaskSetConfig",
    "APGTaskSetManifest", "APGTaskSplit", "canonical_maps", "collate_apg_tasks",
    "generate_apg_task_set", "load_apg_task_set", "map_content_hash",
    "save_apg_task_set", "task_content_signature",
]
