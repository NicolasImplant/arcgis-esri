import logging
from typing import Any, Callable, List, Optional

from ...domain.ports.gis_port import GISPort

logger = logging.getLogger(__name__)


class MockGISAdapter(GISPort):
    """
    In-memory GIS adapter for development and unit testing without ArcGIS Pro.
    Records all calls in `self.calls` for assertion in tests.
    """

    def __init__(self) -> None:
        self._workspace: Optional[str] = None
        self._datasets: List[str] = []
        self.calls: List[tuple] = []

    # --- Test helpers ---

    def seed_datasets(self, datasets: List[str]) -> None:
        self._datasets = datasets

    # --- GISPort implementation ---

    def initialize(self, workspace: str) -> None:
        self._workspace = workspace
        self.calls.append(("initialize", workspace))

    def reset(self) -> None:
        self.calls.append(("reset",))

    def list_datasets(self) -> List[str]:
        return list(self._datasets)

    def list_users(self) -> List[Any]:
        return [("mock_user", "MOCK", 1)]

    def create_cloud_storage_connection(
        self,
        folder: str,
        name: str,
        account_name: str,
        account_key: str,
        bucket: str,
        subfolder: str,
    ) -> str:
        path = f"{folder}/{name}.acs"
        self.calls.append(("create_cloud_storage_connection", name, bucket, subfolder))
        return path

    def add_rasters_to_mosaic(
        self,
        mosaic: str,
        input_path: str,
        filter_pattern: str,
        cache_path: str,
    ) -> None:
        self.calls.append(("add_rasters_to_mosaic", mosaic, filter_pattern))
        logger.debug(f"[MOCK GIS] add_rasters_to_mosaic: {mosaic} filter={filter_pattern}")

    def remove_rasters_from_mosaic(self, mosaic: str, where_clause: str) -> None:
        self.calls.append(("remove_rasters_from_mosaic", mosaic, where_clause))
        logger.debug(f"[MOCK GIS] remove_rasters_from_mosaic: {mosaic} where={where_clause}")

    def build_overviews(
        self, mosaic: str, extent: str, tile_rows: int, tile_cols: int
    ) -> None:
        self.calls.append(("build_overviews", mosaic))

    def calculate_statistics(self, mosaic: str) -> None:
        self.calls.append(("calculate_statistics", mosaic))

    def build_multidimensional_info(
        self, mosaic: str, variable_field: str, dimension_fields: str
    ) -> None:
        self.calls.append(("build_multidimensional_info", mosaic))

    def synchronize_mosaic(self, mosaic: str, fields_to_update: List[str]) -> None:
        self.calls.append(("synchronize_mosaic", mosaic))

    def update_mosaic_attributes(
        self,
        mosaic: str,
        fields: List[str],
        update_fn: Callable[[List], Optional[List]],
    ) -> None:
        self.calls.append(("update_mosaic_attributes", mosaic))

    def log(self, message: str) -> None:
        logger.info(f"[GIS] {message}")

    def log_error(self, message: str) -> None:
        logger.error(f"[GIS ERROR] {message}")
