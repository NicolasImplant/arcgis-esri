import json
import os
import secrets
import time
from abc import ABC, abstractmethod
from contextlib import contextmanager
from typing import List, Optional

from ..config.settings import AppSettings
from ..domain.ports.gis_port import GISPort
from ..domain.ports.storage_port import StoragePort


@contextmanager
def _timed(label: str, gis: GISPort):
    t0 = time.perf_counter()
    yield
    gis.log(f"  {label}: {time.perf_counter() - t0:.1f}s")


class MosaicUpdater(ABC):
    """
    Template Method base class for mosaic dataset updates.
    Subclasses override `_process_images` and optionally `_build_attribute_row`.
    """

    FIELDS_TO_UPDATE: List[str] = [
        "Anio", "CenterX", "CenterY", "GroupName",
        "Mes", "Periodo", "ProductName", "Raster", "Shape", "Tag", "ZOrder",
    ]
    MULTIDIM_FIELDS: str = "anio # #;mes # #;periodo # #"
    ATTRIBUTE_FIELDS: List[str] = ["NAME", "GROUPNAME", "ANIO", "MES", "PERIODO", "VARIABLE"]

    def __init__(
        self,
        mosaic_name: str,
        gis: GISPort,
        storage: StoragePort,
        settings: AppSettings,
    ):
        self.mosaic_name = mosaic_name
        self.gis = gis
        self.storage = storage
        self.settings = settings
        self.local_path: Optional[str] = None
        self.storage_connection: Optional[str] = None
        self.json_data: Optional[dict] = None
        self.azure_bucket: Optional[str] = None
        self.azure_folder: Optional[str] = None

    # ------------------------------------------------------------------
    # Template Method — fixed skeleton
    # ------------------------------------------------------------------

    def update(self, path_json: str) -> None:
        total = time.perf_counter()
        self.gis.log(f"\n=== Actualizando: {self.mosaic_name} ===")

        with _timed("Directorio temporal", self.gis):
            self._setup_workspace()

        with _timed("Configuracion JSON", self.gis):
            self._download_config(path_json)

        with _timed("Conexion Azure Storage", self.gis):
            self._setup_storage_connection()

        self._process_images()

        with _timed("Tabla de atributos", self.gis):
            self.gis.update_mosaic_attributes(
                self.mosaic_name, self.ATTRIBUTE_FIELDS, self._build_attribute_row
            )

        with _timed("Overviews", self.gis):
            self.gis.build_overviews(
                self.mosaic_name,
                self.settings.gis.overview_extent,
                self.settings.gis.overview_tile_rows,
                self.settings.gis.overview_tile_cols,
            )

        with _timed("Estadisticas", self.gis):
            self.gis.calculate_statistics(self.mosaic_name)

        with _timed("Info multidimensional", self.gis):
            self.gis.build_multidimensional_info(
                self.mosaic_name, "Groupname", self.MULTIDIM_FIELDS
            )

        with _timed("Sincronizacion", self.gis):
            self.gis.synchronize_mosaic(self.mosaic_name, self.FIELDS_TO_UPDATE)

        with _timed("Limpieza", self.gis):
            self._cleanup()

        elapsed_min = (time.perf_counter() - total) / 60
        self.gis.log(f"Tiempo total: {elapsed_min:.1f} min\n")

    # ------------------------------------------------------------------
    # Abstract hook — each subclass implements its image strategy
    # ------------------------------------------------------------------

    @abstractmethod
    def _process_images(self) -> None: ...

    # ------------------------------------------------------------------
    # Shared helpers
    # ------------------------------------------------------------------

    def _setup_workspace(self) -> None:
        code = secrets.token_urlsafe(12)
        self.local_path = os.path.join(
            self.settings.gis.input_path,
            f"{type(self).__name__}_{code}",
        )
        os.makedirs(self.local_path, exist_ok=True)

    def _download_config(self, path_json: str) -> None:
        ok = self.storage.download_json(
            self.settings.azure.staging_container, path_json, self.local_path
        )
        if not ok:
            raise RuntimeError(f"No se descargo el JSON de configuracion: {path_json}")
        candidates = [f for f in os.listdir(self.local_path) if f.endswith(".json")]
        if not candidates:
            raise RuntimeError("No se encontro archivo JSON en el directorio local.")
        with open(os.path.join(self.local_path, candidates[0])) as f:
            self.json_data = json.load(f)

    def _setup_storage_connection(self) -> None:
        paths_info = self._load_azure_paths()
        dataset = self.mosaic_name.split(".")[2]
        parts = dataset.split("_")
        type_ = parts[1]
        mod = parts[3] if "RagrP" in dataset else parts[2]
        sys_code = next(p for p in parts if "0" in p)
        context = f"{parts[-2]}_{parts[-1]}"

        self.azure_bucket = paths_info["contenedor"]
        self.azure_folder = paths_info[type_][mod][sys_code][context]
        self.storage_connection = self.gis.create_cloud_storage_connection(
            folder=self.local_path,
            name=dataset,
            account_name=self.settings.azure.account_name,
            account_key=self.settings.azure.account_key,
            bucket=self.azure_bucket,
            subfolder=self.azure_folder,
        )

    def _load_azure_paths(self) -> dict:
        with open(self.settings.gis.azure_paths_json) as f:
            return json.load(f)

    def _cleanup(self) -> None:
        from shutil import rmtree
        if self.local_path and os.path.isdir(self.local_path):
            rmtree(self.local_path)

    def _cache_path(self) -> str:
        return os.path.join(self.settings.gis.raster_proxies_path, self.mosaic_name)

    def _build_attribute_row(self, row: list) -> Optional[list]:
        name: str = row[0]
        if name.startswith("Ov") or name.startswith("Base_"):
            return None
        if row[1] != "":
            return None
        period = int(name[-1:] if ("P" in name[-2:] or "D" in name[-2:]) else name[-2:])
        row[1] = self.settings.system_name
        row[2] = int(name[-8:-4])
        row[3] = int(name[-4:-2])
        row[4] = period
        row[5] = self.settings.system_name
        return row


# ------------------------------------------------------------------
# Concrete updaters
# ------------------------------------------------------------------

class HistoricalMosaicUpdater(MosaicUpdater):
    """Appends a single raster to the historical mosaic (no deletions)."""

    def _process_images(self) -> None:
        image_to_add: Optional[str] = self.json_data["DataSet_Hist"]["image_to_add"]
        if not image_to_add:
            self.gis.log("  Sin imagen nueva para mosaico historico.")
            return
        with _timed(f"Agregando {image_to_add}", self.gis):
            self.gis.add_rasters_to_mosaic(
                mosaic=self.mosaic_name,
                input_path=self.storage_connection,
                filter_pattern=f"*{image_to_add}*",
                cache_path=self._cache_path(),
            )


class PreviousMosaicUpdater(MosaicUpdater):
    """Adds the current period and removes the oldest one from the anterior mosaic."""

    def _process_images(self) -> None:
        image_to_add: Optional[str] = self.json_data["DataSet_Ant"]["image_to_add"]
        image_to_del: Optional[str] = self.json_data["DataSet_Ant"]["image_to_del"]

        if image_to_add:
            with _timed(f"Agregando {image_to_add}", self.gis):
                self.gis.add_rasters_to_mosaic(
                    mosaic=self.mosaic_name,
                    input_path=self.storage_connection,
                    filter_pattern=f"*{image_to_add}*",
                    cache_path=self._cache_path(),
                )
        if image_to_del:
            with _timed(f"Eliminando {image_to_del}", self.gis):
                self.gis.remove_rasters_from_mosaic(
                    mosaic=self.mosaic_name,
                    where_clause=f"Name = '{image_to_del[:-4]}'",
                )


class CurrentMosaicUpdater(MosaicUpdater):
    """Fully replaces the current mosaic with the latest set of rasters."""

    FIELDS_TO_UPDATE = [
        "Anio", "CenterX", "CenterY", "GroupName", "Mes", "Periodo",
        "Version_filtro", "ProductName", "Raster", "Shape", "Tag", "ZOrder",
    ]
    MULTIDIM_FIELDS = "anio # #;mes # #;periodo # #;Version_filtro # #"
    ATTRIBUTE_FIELDS = [
        "NAME", "GROUPNAME", "ANIO", "MES", "PERIODO", "VERSION_FILTRO", "VARIABLE"
    ]
    _BATCH_SIZE = 29

    def _process_images(self) -> None:
        raster_paths = self.storage.list_raster_paths(
            self.azure_bucket, self.azure_folder
        )
        normalized = [
            os.path.normpath(
                p.replace(self.azure_folder, str(self.storage_connection) + "\\")
            )
            for p in raster_paths
        ]

        with _timed("Eliminando mosaico actual", self.gis):
            self.gis.remove_rasters_from_mosaic(
                mosaic=self.mosaic_name,
                where_clause="Name IS NOT NULL",
            )

        batches = [
            ";".join(normalized[i : i + self._BATCH_SIZE])
            for i in range(0, len(normalized), self._BATCH_SIZE)
        ]
        for idx, batch in enumerate(batches, 1):
            with _timed(f"Batch {idx}/{len(batches)}", self.gis):
                self.gis.add_rasters_to_mosaic(
                    mosaic=self.mosaic_name,
                    input_path=batch,
                    filter_pattern="*.TIF",
                    cache_path=self._cache_path(),
                )

    def _build_attribute_row(self, row: list) -> Optional[list]:
        name: str = row[0]
        if name.startswith("Ov") or name.startswith("Base_"):
            return None
        if row[1] != "":
            return None
        period = int(
            name[-10:-9] if ("P" in name[-11:-9] or "D" in name[-11:-9]) else name[-11:-9]
        )
        row[1] = self.settings.system_name
        row[2] = int(name[-17:-13])
        row[3] = int(name[-13:-11])
        row[4] = period
        row[5] = int(name[-8:])
        row[6] = self.settings.system_name
        return row
