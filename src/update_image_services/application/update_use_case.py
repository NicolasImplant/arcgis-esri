import datetime
import logging
from typing import Dict, Optional

from ..config.settings import AppSettings
from ..domain.models.mosaic import MosaicType
from ..domain.models.task import TaskDetails, UpdateTask
from ..domain.ports.database_port import DatabasePort
from ..domain.ports.gis_port import GISPort
from ..domain.ports.storage_port import StoragePort
from ..infrastructure.mosaic_factory import MosaicUpdaterFactory

logger = logging.getLogger(__name__)


class UpdateMosaicsUseCase:
    def __init__(
        self,
        db: DatabasePort,
        storage: StoragePort,
        gis: GISPort,
        settings: AppSettings,
    ) -> None:
        self._db = db
        self._storage = storage
        self._gis = gis
        self._settings = settings
        self._factory = MosaicUpdaterFactory(gis, storage, settings)

    def execute(self) -> None:
        task: Optional[UpdateTask] = None
        try:
            self._gis.reset()
            self._gis.initialize(self._settings.gis.sde_connection_path)

            task = self._db.get_next_available_task()
            if task is None:
                logger.info("No hay tareas disponibles.")
                return

            details = self._db.get_task_details(
                task.module_id, task.system_id, task.threat_id
            )
            if details is None:
                raise RuntimeError(f"Detalles no encontrados para tarea id={task.id}")

            mosaics = self._resolve_mosaics(details)
            self._run_updates(task, details, mosaics)
            self._finalize(task, details)

        except Exception as exc:
            logger.exception("Fallo en la actualizacion de mosaicos")
            self._handle_failure(task, exc)
            raise

    # ------------------------------------------------------------------

    def _resolve_mosaics(self, details: TaskDetails) -> Dict[MosaicType, Optional[str]]:
        identifiers = [url.strip().split("/")[-2] for url in details.mosaic_urls]
        datasets = self._gis.list_datasets()
        if not datasets:
            raise RuntimeError(
                "La geodatabase no retorno datasets. Verifica la conexion SDE."
            )
        result: Dict[MosaicType, Optional[str]] = {t: None for t in MosaicType}
        for identifier in identifiers:
            for ds in datasets:
                if ds.split(".")[2] == identifier:
                    for mosaic_type in MosaicType:
                        if ds.endswith(mosaic_type.value):
                            result[mosaic_type] = ds
        return result

    def _run_updates(
        self,
        task: UpdateTask,
        details: TaskDetails,
        mosaics: Dict[MosaicType, Optional[str]],
    ) -> None:
        self._db.log_execution_start(self._settings.task_id)
        self._db.mark_task_in_progress(task.id)

        for mosaic_type in (MosaicType.HISTORICAL, MosaicType.PREVIOUS, MosaicType.CURRENT):
            mosaic_name = mosaics.get(mosaic_type)
            if not mosaic_name:
                logger.info(f"Mosaico {mosaic_type.value} no encontrado, omitiendo.")
                continue
            try:
                updater = self._factory.create(mosaic_type, mosaic_name)
                updater.update(details.update_context)
            except Exception as exc:
                logger.error(f"Error en {mosaic_type.value}: {exc}")
                self._gis.log_error(str(exc))
                if mosaic_type is MosaicType.CURRENT:
                    raise

    def _finalize(self, task: UpdateTask, details: TaskDetails) -> None:
        today = datetime.date.today().strftime("%Y-%m-%d")
        self._storage.delete_blob(
            self._settings.azure.staging_container,
            details.update_context,
        )
        self._db.mark_task_complete(task.id)
        self._db.log_execution_end(self._settings.task_id)
        self._db.log_orchestrator_ok(details.system_id, today, details.threat_id)
        self._gis.reset()

    def _handle_failure(
        self, task: Optional[UpdateTask], exc: Exception
    ) -> None:
        today = datetime.date.today().strftime("%Y-%m-%d")
        try:
            self._db.log_execution_error(self._settings.task_id, str(exc))
            if task is not None:
                self._db.mark_task_available(task.id)
                self._db.log_orchestrator_error(task.system_id, today, task.threat_id)
        except Exception as db_exc:
            logger.error(f"No se pudo registrar el fallo en la DB: {db_exc}")
        finally:
            self._gis.reset()
