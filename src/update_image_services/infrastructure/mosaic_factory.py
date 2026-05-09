from ..application.mosaic_updaters import (
    CurrentMosaicUpdater,
    HistoricalMosaicUpdater,
    MosaicUpdater,
    PreviousMosaicUpdater,
)
from ..config.settings import AppSettings
from ..domain.models.mosaic import MosaicType
from ..domain.ports.gis_port import GISPort
from ..domain.ports.storage_port import StoragePort


class MosaicUpdaterFactory:
    """
    Factory Method: maps MosaicType to the concrete updater class.
    To support a new mosaic type, register it in `_registry` and create the class.
    """

    _registry = {
        MosaicType.HISTORICAL: HistoricalMosaicUpdater,
        MosaicType.PREVIOUS: PreviousMosaicUpdater,
        MosaicType.CURRENT: CurrentMosaicUpdater,
    }

    def __init__(self, gis: GISPort, storage: StoragePort, settings: AppSettings):
        self._gis = gis
        self._storage = storage
        self._settings = settings

    def create(self, mosaic_type: MosaicType, mosaic_name: str) -> MosaicUpdater:
        cls = self._registry.get(mosaic_type)
        if cls is None:
            raise ValueError(
                f"Tipo de mosaico '{mosaic_type}' no registrado. "
                f"Disponibles: {list(self._registry)}"
            )
        return cls(mosaic_name, self._gis, self._storage, self._settings)
