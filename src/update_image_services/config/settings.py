import os
from dataclasses import dataclass
from enum import Enum

from dotenv import load_dotenv

load_dotenv()


class DatabaseProvider(str, Enum):
    POSTGRESQL = "postgresql"
    SQLITE = "sqlite"


class StorageProvider(str, Enum):
    AZURE = "azure"
    LOCAL = "local"


class GISProvider(str, Enum):
    ARCPY = "arcpy"
    MOCK = "mock"


@dataclass(frozen=True)
class DatabaseSettings:
    provider: DatabaseProvider
    host: str
    port: int
    name: str
    user: str
    password: str
    sslmode: str


@dataclass(frozen=True)
class AzureSettings:
    account_url: str
    account_key: str
    conn_string: str
    account_name: str
    staging_container: str


@dataclass(frozen=True)
class GISSettings:
    sde_connection_path: str
    raster_proxies_path: str
    input_path: str
    azure_paths_json: str
    overview_extent: str
    overview_tile_rows: int
    overview_tile_cols: int


@dataclass(frozen=True)
class AppSettings:
    task_id: int
    system_name: str
    gis_provider: GISProvider
    storage_provider: StorageProvider
    log_level: str
    db: DatabaseSettings
    azure: AzureSettings
    gis: GISSettings

    @classmethod
    def from_env(cls) -> "AppSettings":
        return cls(
            task_id=int(_require("TASK_ID")),
            system_name=_require("SYSTEM_NAME"),
            gis_provider=GISProvider(os.getenv("GIS_PROVIDER", "arcpy")),
            storage_provider=StorageProvider(os.getenv("STORAGE_PROVIDER", "azure")),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
            db=DatabaseSettings(
                provider=DatabaseProvider(os.getenv("DB_PROVIDER", "postgresql")),
                host=_require("DB_HOST"),
                port=int(os.getenv("DB_PORT", "5432")),
                name=_require("DB_NAME"),
                user=_require("DB_USER"),
                password=_require("DB_PASSWORD"),
                sslmode=os.getenv("DB_SSLMODE", "require"),
            ),
            azure=AzureSettings(
                account_url=os.getenv("AZURE_ACCOUNT_URL", ""),
                account_key=os.getenv("AZURE_ACCOUNT_KEY", ""),
                conn_string=os.getenv("AZURE_CONN_STRING", ""),
                account_name=os.getenv("AZURE_ACCOUNT_NAME", ""),
                staging_container=os.getenv("AZURE_STAGING_CONTAINER", "stagging"),
            ),
            gis=GISSettings(
                sde_connection_path=os.getenv("SDE_CONNECTION_PATH", ""),
                raster_proxies_path=os.getenv("RASTER_PROXIES_PATH", ""),
                input_path=_require("INPUT_PATH"),
                azure_paths_json=os.getenv("AZURE_PATHS_JSON", ""),
                overview_extent=os.getenv(
                    "OVERVIEW_EXTENT",
                    "-8796512.516 -469123.7848 -7494074.4422 1272909.9113",
                ),
                overview_tile_rows=int(os.getenv("OVERVIEW_TILE_ROWS", "5120")),
                overview_tile_cols=int(os.getenv("OVERVIEW_TILE_COLS", "5120")),
            ),
        )


def _require(key: str) -> str:
    value = os.getenv(key)
    if not value:
        raise EnvironmentError(f"Variable de entorno requerida no encontrada: {key}")
    return value
