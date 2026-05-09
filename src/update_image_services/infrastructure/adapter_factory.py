from ..config.settings import (
    AppSettings,
    DatabaseProvider,
    GISProvider,
    StorageProvider,
)
from ..domain.ports.database_port import DatabasePort
from ..domain.ports.gis_port import GISPort
from ..domain.ports.storage_port import StoragePort


class AdapterFactory:
    """
    Builds concrete adapters from AppSettings.
    Adding a new provider only requires a new adapter class and a new branch here.
    """

    @staticmethod
    def create_database(settings: AppSettings) -> DatabasePort:
        if settings.db.provider == DatabaseProvider.POSTGRESQL:
            from ..adapters.database.postgresql import PostgreSQLAdapter
            return PostgreSQLAdapter(settings.db)
        if settings.db.provider == DatabaseProvider.SQLITE:
            from ..adapters.database.sqlite import SQLiteAdapter
            return SQLiteAdapter(settings.db)
        raise ValueError(f"DB provider no soportado: {settings.db.provider}")

    @staticmethod
    def create_storage(settings: AppSettings) -> StoragePort:
        if settings.storage_provider == StorageProvider.AZURE:
            from ..adapters.storage.azure_blob import AzureBlobAdapter
            return AzureBlobAdapter(settings.azure)
        if settings.storage_provider == StorageProvider.LOCAL:
            from ..adapters.storage.local import LocalStorageAdapter
            return LocalStorageAdapter(settings.gis.input_path)
        raise ValueError(f"Storage provider no soportado: {settings.storage_provider}")

    @staticmethod
    def create_gis(settings: AppSettings) -> GISPort:
        if settings.gis_provider == GISProvider.ARCPY:
            from ..adapters.gis.arcpy_adapter import ArcPyAdapter
            return ArcPyAdapter(settings.gis)
        if settings.gis_provider == GISProvider.MOCK:
            from ..adapters.gis.mock_gis import MockGISAdapter
            return MockGISAdapter()
        raise ValueError(f"GIS provider no soportado: {settings.gis_provider}")
