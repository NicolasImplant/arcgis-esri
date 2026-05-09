from abc import ABC, abstractmethod
from typing import Optional

from ..models.task import UpdateTask, TaskDetails


class DatabasePort(ABC):
    @abstractmethod
    def get_next_available_task(self) -> Optional[UpdateTask]: ...

    @abstractmethod
    def get_task_details(
        self, module_id: int, system_id: int, threat_id: int
    ) -> Optional[TaskDetails]: ...

    @abstractmethod
    def mark_task_in_progress(self, task_id: int) -> None: ...

    @abstractmethod
    def mark_task_complete(self, task_id: int) -> None: ...

    @abstractmethod
    def mark_task_available(self, task_id: int) -> None: ...

    @abstractmethod
    def log_execution_start(self, task_id: int) -> None: ...

    @abstractmethod
    def log_execution_end(self, task_id: int) -> None: ...

    @abstractmethod
    def log_execution_error(self, task_id: int, error: str) -> None: ...

    @abstractmethod
    def log_orchestrator_ok(
        self, system_id: int, date: str, threat_id: int
    ) -> None: ...

    @abstractmethod
    def log_orchestrator_error(
        self, system_id: int, date: str, threat_id: int
    ) -> None: ...

    @abstractmethod
    def close(self) -> None: ...
