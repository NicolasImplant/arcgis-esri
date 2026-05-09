from dataclasses import dataclass
from typing import List


@dataclass(frozen=True)
class UpdateTask:
    id: int
    module_id: int
    system_id: int
    threat_id: int


@dataclass(frozen=True)
class TaskDetails:
    risk_id: int
    module_id: int
    system_id: int
    threat_id: int
    update_context: str
    mosaic_urls: List[str]
