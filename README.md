# update-image-services

Automated updater for ArcGIS Mosaic Datasets backed by **Azure Blob Storage** and **PostgreSQL**.
Designed for geospatial data pipelines that publish raster image services through ArcGIS Enterprise.

---

## Table of Contents

1. [What it does](#what-it-does)
2. [Architecture](#architecture)
3. [Information flow](#information-flow)
4. [Project structure](#project-structure)
5. [Provider matrix](#provider-matrix)
6. [Quick start (local dev)](#quick-start-local-dev)
7. [Quick start (Docker)](#quick-start-docker)
8. [Running with ArcGIS Pro](#running-with-arcgis-pro)
9. [Configuration reference](#configuration-reference)
10. [Adding a new provider](#adding-a-new-provider)
11. [Database schema](#database-schema)

---

## What it does

The service reads a **task queue** in PostgreSQL, picks the next available update task,
downloads a JSON config from Azure Blob Storage, and updates up to three related
ArcGIS Mosaic Datasets:

| Mosaic type | Strategy |
|---|---|
| **Historical** (`*Historico`) | Append one new raster, keep all existing ones |
| **Previous** (`*Anterior`) | Add the current period, remove the oldest |
| **Current** (`*Actual`) | Full replacement — delete all, re-add the latest set |

After updating, it rebuilds overviews, recalculates statistics, regenerates
multidimensional info, and synchronizes the mosaic so the ArcGIS Image Service
reflects the new data immediately.

---

## Architecture

```
┌──────────────────────────────────────────────────────────┐
│                    HEXAGONAL BOUNDARY                    │
│                                                          │
│  ┌─────────────────────────────────────────────────┐    │
│  │                DOMAIN LAYER                     │    │
│  │  models/         ports/                         │    │
│  │  - MosaicType    - DatabasePort (interface)     │    │
│  │  - UpdateTask    - StoragePort  (interface)     │    │
│  │  - TaskDetails   - GISPort      (interface)     │    │
│  └─────────────────────────────────────────────────┘    │
│                                                          │
│  ┌─────────────────────────────────────────────────┐    │
│  │              APPLICATION LAYER                  │    │
│  │  update_use_case.py   (orchestration)           │    │
│  │  mosaic_updaters.py   (Template Method)         │    │
│  │    ├── HistoricalMosaicUpdater                  │    │
│  │    ├── PreviousMosaicUpdater                    │    │
│  │    └── CurrentMosaicUpdater                     │    │
│  └─────────────────────────────────────────────────┘    │
│                                                          │
└──────────────────────────────────────────────────────────┘
         │                   │                  │
         ▼                   ▼                  ▼
┌─────────────┐   ┌──────────────────┐  ┌──────────────┐
│  DATABASE   │   │    STORAGE       │  │     GIS      │
│  ADAPTERS   │   │    ADAPTERS      │  │   ADAPTERS   │
│             │   │                  │  │              │
│ PostgreSQL  │   │ AzureBlob        │  │ ArcPy        │
│ SQLite      │   │ LocalFilesystem  │  │ MockGIS      │
└─────────────┘   └──────────────────┘  └──────────────┘
```

**Patterns used:**

| Pattern | Where | Why |
|---|---|---|
| Hexagonal (Ports & Adapters) | Entire codebase | Infrastructure-independent domain logic |
| Factory Method | `MosaicUpdaterFactory` | Create the right updater for each mosaic type |
| Template Method | `MosaicUpdater` base class | Shared update skeleton, variable image strategy |
| Abstract Factory | `AdapterFactory` | Swap DB / Storage / GIS providers via env |

---

## Information flow

```
.env
 │
 ▼
AppSettings.from_env()
 │
 ▼
AdapterFactory
 ├── DatabasePort  ──► PostgreSQL / SQLite
 ├── StoragePort   ──► Azure Blob / Local filesystem
 └── GISPort       ──► arcpy / Mock
 │
 ▼
UpdateMosaicsUseCase.execute()
 │
 ├─1─ GIS: reset() + initialize(SDE path)
 │
 ├─2─ DB: get_next_available_task()
 │         └─► SELECT ... WHERE estado='DISPONIBLE' LIMIT 1
 │
 ├─3─ DB: get_task_details(module_id, system_id, threat_id)
 │         └─► JOIN GEN_Actualizador_JSON + GEN_Amenaza → mosaic URLs
 │
 ├─4─ GIS: list_datasets() → match URLs to Historico/Anterior/Actual
 │
 ├─5─ DB: log_execution_start() + mark_task_in_progress()
 │
 ├─6─ For each MosaicType:
 │     MosaicUpdaterFactory.create(type, name)
 │       └─► MosaicUpdater.update(path_json)
 │             │
 │             ├── Storage: download_json() from Azure → local temp folder
 │             ├── GIS: create_cloud_storage_connection() → .acs file
 │             ├── [type-specific] add / remove rasters
 │             ├── GIS: update_mosaic_attributes() (cursor callback)
 │             ├── GIS: build_overviews()
 │             ├── GIS: calculate_statistics()
 │             ├── GIS: build_multidimensional_info()
 │             ├── GIS: synchronize_mosaic()
 │             └── cleanup temp folder
 │
 ├─7─ Storage: delete_blob() (cleanup JSON trigger)
 │
 └─8─ DB: mark_task_complete() + log_execution_end() + log_orchestrator_ok()
```

On any unhandled exception the flow calls:
`DB: log_execution_error() + mark_task_available() + log_orchestrator_error()`
This resets the task to `DISPONIBLE` so the next run picks it up.

---

## Project structure

```
update-image-services/
├── .env.example                        ← copy to .env, fill values
├── .gitignore
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── scripts/
│   └── init_db.sql                     ← dev DB seed schema
├── data/
│   └── input/                          ← local mock storage root
└── src/
    └── update_image_services/
        ├── main.py                     ← entry point
        ├── config/
        │   └── settings.py             ← AppSettings + dataclasses, loaded from .env
        ├── domain/
        │   ├── models/
        │   │   ├── mosaic.py           ← MosaicType, MosaicDataset, MosaicUpdateConfig
        │   │   └── task.py             ← UpdateTask, TaskDetails
        │   └── ports/
        │       ├── database_port.py    ← DatabasePort (ABC)
        │       ├── storage_port.py     ← StoragePort (ABC)
        │       └── gis_port.py         ← GISPort (ABC)
        ├── application/
        │   ├── mosaic_updaters.py      ← MosaicUpdater base + 3 concrete classes
        │   └── update_use_case.py      ← UpdateMosaicsUseCase
        ├── adapters/
        │   ├── database/
        │   │   ├── postgresql.py       ← parameterized queries, connection pooling
        │   │   └── sqlite.py           ← in-memory/file, auto-bootstraps schema
        │   ├── storage/
        │   │   ├── azure_blob.py       ← BlobServiceClient wrapper
        │   │   └── local.py            ← filesystem mirror of Azure structure
        │   └── gis/
        │       ├── arcpy_adapter.py    ← lazy arcpy import, thin wrapper
        │       └── mock_gis.py         ← records calls, zero external dependencies
        └── infrastructure/
            ├── adapter_factory.py      ← maps settings → concrete adapters
            └── mosaic_factory.py       ← maps MosaicType → concrete updater class
```

---

## Provider matrix

Set these three variables in `.env` to control which implementations are loaded at runtime.
No code changes required.

| `GIS_PROVIDER` | `DB_PROVIDER` | `STORAGE_PROVIDER` | Use case |
|---|---|---|---|
| `arcpy` | `postgresql` | `azure` | **Production** |
| `mock` | `postgresql` | `azure` | DB/Azure integration test without ArcGIS |
| `mock` | `sqlite` | `local` | **Fully offline dev / unit tests** |
| `mock` | `postgresql` | `local` | Docker dev with real DB |

---

## Quick start (local dev)

```bash
# 1. Clone and create your env file
git clone https://github.com/your-user/update-image-services.git
cd update-image-services
cp .env.example .env
# Edit .env — at minimum set INPUT_PATH, DB credentials, TASK_ID

# 2. Install dependencies (use ArcGIS Pro's Python or a regular venv for mock mode)
pip install -r requirements.txt

# 3. Run
python -m update_image_services.main
```

---

## Quick start (Docker)

Docker runs in **mock GIS + local storage** mode by default so no ArcGIS license is needed.

```bash
# Start PostgreSQL + the updater app
docker compose up

# Start with pgAdmin for DB inspection
docker compose --profile tools up

# Run just the app against an already-running DB
docker compose run --rm app

# Rebuild after source changes
docker compose build app
```

The `scripts/init_db.sql` script is executed automatically by PostgreSQL on first start,
creating the required schemas and inserting a sample task.

---

## Running with ArcGIS Pro

arcpy is bundled with ArcGIS Pro and is **not available on PyPI**.
To use `GIS_PROVIDER=arcpy`:

1. Use the Python environment that ships with ArcGIS Pro
   (`C:\Program Files\ArcGIS\Pro\bin\Python\envs\arcgispro-py3\python.exe`).
2. Install the additional dependencies inside that environment:
   ```
   conda install -c conda-forge psycopg2
   pip install python-dotenv azure-storage-blob
   ```
3. Set `GIS_PROVIDER=arcpy` and `SDE_CONNECTION_PATH` in your `.env`.
4. Run from an ArcGIS Pro Python prompt:
   ```
   python -m update_image_services.main
   ```

---

## Configuration reference

| Variable | Required | Default | Description |
|---|---|---|---|
| `GIS_PROVIDER` | | `arcpy` | `arcpy` or `mock` |
| `DB_PROVIDER` | | `postgresql` | `postgresql` or `sqlite` |
| `STORAGE_PROVIDER` | | `azure` | `azure` or `local` |
| `DB_HOST` | prod | — | PostgreSQL host |
| `DB_PORT` | | `5432` | PostgreSQL port |
| `DB_NAME` | yes | — | Database name |
| `DB_USER` | yes | — | Database user |
| `DB_PASSWORD` | yes | — | Database password |
| `DB_SSLMODE` | | `require` | `disable`, `allow`, `require` |
| `SDE_CONNECTION_PATH` | arcpy | — | Full path to `.sde` connection file |
| `RASTER_PROXIES_PATH` | arcpy | — | ESRI raster proxies directory |
| `INPUT_PATH` | yes | — | Temp working directory for downloads |
| `AZURE_PATHS_JSON` | azure | — | Local JSON mapping datasets to Azure paths |
| `AZURE_ACCOUNT_URL` | azure | — | `https://<account>.blob.core.windows.net` |
| `AZURE_ACCOUNT_KEY` | azure | — | Storage account access key |
| `AZURE_CONN_STRING` | azure | — | Full connection string (used for raster listing) |
| `AZURE_ACCOUNT_NAME` | azure | — | Storage account name |
| `AZURE_STAGING_CONTAINER` | | `stagging` | Blob container for JSON configs |
| `TASK_ID` | yes | — | Identifier logged to `Log_Principal` |
| `SYSTEM_NAME` | yes | — | Value written to `GROUPNAME`/`VARIABLE` fields |
| `OVERVIEW_EXTENT` | | *(SIGRA extent)* | Bounding box in map units for overview tiles |
| `OVERVIEW_TILE_ROWS` | | `5120` | Overview tile height in pixels |
| `OVERVIEW_TILE_COLS` | | `5120` | Overview tile width in pixels |
| `LOG_LEVEL` | | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` |

---

## Adding a new provider

Example: add a **SQL Server** database adapter.

1. Create `src/update_image_services/adapters/database/sqlserver.py`
   implementing every method of `DatabasePort`.

2. Add the enum value in `config/settings.py`:
   ```python
   class DatabaseProvider(str, Enum):
       POSTGRESQL = "postgresql"
       SQLITE     = "sqlite"
       SQLSERVER  = "sqlserver"   # ← new
   ```

3. Register it in `infrastructure/adapter_factory.py`:
   ```python
   if settings.db.provider == DatabaseProvider.SQLSERVER:
       from ..adapters.database.sqlserver import SQLServerAdapter
       return SQLServerAdapter(settings.db)
   ```

4. Set `DB_PROVIDER=sqlserver` in `.env`. Done.

---

## Database schema

See [`scripts/init_db.sql`](scripts/init_db.sql) for the full DDL.

Key tables:

| Table | Purpose |
|---|---|
| `Transversal.GEN_Actualizador_JSON` | Task queue — each row is one update job |
| `Transversal.GEN_Amenaza` | Maps tasks to mosaic URLs per context |
| `Transversal.GEN_Orquestadores` | Orchestrator status log (OK / ERROR per run) |
| `Log.Log_Principal` | Execution lifecycle log |
| `Log.Log_Errores` | Per-step error detail |
