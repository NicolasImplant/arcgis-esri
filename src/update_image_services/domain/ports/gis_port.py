from abc import ABC, abstractmethod
from typing import Any, Callable, List, Optional


class GISPort(ABC):
    # --- Environment ---

    @abstractmethod
    def initialize(self, workspace: str) -> None:
        """Set active workspace and prepare the GIS environment."""
        ...

    @abstractmethod
    def reset(self) -> None:
        """Reset all environments and clear workspace cache."""
        ...

    @abstractmethod
    def list_datasets(self) -> List[str]:
        """Return dataset names in the current workspace."""
        ...

    @abstractmethod
    def list_users(self) -> List[Any]:
        """Return active connections for SDE connection ID resolution."""
        ...

    # --- Cloud storage ---

    @abstractmethod
    def create_cloud_storage_connection(
        self,
        folder: str,
        name: str,
        account_name: str,
        account_key: str,
        bucket: str,
        subfolder: str,
    ) -> str:
        """Create a .acs cloud storage connection file and return its path."""
        ...

    # --- Mosaic operations ---

    @abstractmethod
    def add_rasters_to_mosaic(
        self,
        mosaic: str,
        input_path: str,
        filter_pattern: str,
        cache_path: str,
    ) -> None: ...

    @abstractmethod
    def remove_rasters_from_mosaic(
        self, mosaic: str, where_clause: str
    ) -> None: ...

    @abstractmethod
    def build_overviews(
        self,
        mosaic: str,
        extent: str,
        tile_rows: int,
        tile_cols: int,
    ) -> None: ...

    @abstractmethod
    def calculate_statistics(self, mosaic: str) -> None: ...

    @abstractmethod
    def build_multidimensional_info(
        self, mosaic: str, variable_field: str, dimension_fields: str
    ) -> None: ...

    @abstractmethod
    def synchronize_mosaic(
        self, mosaic: str, fields_to_update: List[str]
    ) -> None: ...

    @abstractmethod
    def update_mosaic_attributes(
        self,
        mosaic: str,
        fields: List[str],
        update_fn: Callable[[List], Optional[List]],
    ) -> None:
        """Iterate the mosaic attribute table.
        `update_fn(row)` returns the modified row to commit, or None to skip."""
        ...

    # --- Logging ---

    @abstractmethod
    def log(self, message: str) -> None: ...

    @abstractmethod
    def log_error(self, message: str) -> None: ...
