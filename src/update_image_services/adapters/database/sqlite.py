import sqlite3
from typing import Optional

from ...config.settings import DatabaseSettings
from ...domain.models.task import TaskDetails, UpdateTask
from ...domain.ports.database_port import DatabasePort


class SQLiteAdapter(DatabasePort):
    """
    SQLite adapter — for local development and testing without a PostgreSQL server.
    Uses a flat schema that mirrors the intent of the production tables.
    """

    def __init__(self, settings: DatabaseSettings) -> None:
        path = settings.name if settings.name.endswith(".db") else ":memory:"
        self._conn = sqlite3.connect(path)
        self._conn.row_factory = sqlite3.Row
        self._bootstrap()

    def _bootstrap(self) -> None:
        self._conn.executescript("""
            CREATE TABLE IF NOT EXISTS actualizador_json (
                id                   INTEGER PRIMARY KEY,
                id_modulo            INTEGER,
                id_sistema_productivo INTEGER,
                id_amenaza           INTEGER,
                id_riesgo            INTEGER,
                actualizador_contexto TEXT,
                urls_mosaico         TEXT,
                estado               TEXT DEFAULT 'DISPONIBLE',
                fecha_disponible     TEXT,
                fecha_fin            TEXT
            );
            CREATE TABLE IF NOT EXISTS log_principal (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                id_tarea     INTEGER,
                estado       TEXT,
                fecha_inicio TEXT DEFAULT (datetime('now')),
                fecha_fin    TEXT
            );
            CREATE TABLE IF NOT EXISTS log_errores (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                id_tarea INTEGER,
                error    TEXT
            );
            CREATE TABLE IF NOT EXISTS orchestrators (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                estado    TEXT,
                system_id INTEGER,
                fecha     TEXT,
                threat_id INTEGER
            );
        """)
        self._conn.commit()

    # ------------------------------------------------------------------

    def get_next_available_task(self) -> Optional[UpdateTask]:
        row = self._conn.execute(
            "SELECT id, id_modulo, id_sistema_productivo, id_amenaza "
            "FROM actualizador_json WHERE estado='DISPONIBLE' "
            "ORDER BY fecha_disponible ASC LIMIT 1"
        ).fetchone()
        if row is None:
            return None
        return UpdateTask(id=row[0], module_id=row[1], system_id=row[2], threat_id=row[3])

    def get_task_details(
        self, module_id: int, system_id: int, threat_id: int
    ) -> Optional[TaskDetails]:
        row = self._conn.execute(
            "SELECT id_riesgo, id_modulo, id_sistema_productivo, id_amenaza, "
            "actualizador_contexto, urls_mosaico "
            "FROM actualizador_json "
            "WHERE id_modulo=? AND id_sistema_productivo=? AND id_amenaza=?",
            (module_id, system_id, threat_id),
        ).fetchone()
        if row is None:
            return None
        urls = row[5].split(",") if row[5] else []
        return TaskDetails(
            risk_id=row[0], module_id=row[1], system_id=row[2],
            threat_id=row[3], update_context=row[4], mosaic_urls=urls,
        )

    def mark_task_in_progress(self, task_id: int) -> None:
        self._exec("UPDATE actualizador_json SET estado='EN_EJECUCION' WHERE id=?", (task_id,))

    def mark_task_complete(self, task_id: int) -> None:
        self._exec(
            "UPDATE actualizador_json SET estado='TERMINADO', "
            "fecha_fin=datetime('now') WHERE id=?", (task_id,)
        )

    def mark_task_available(self, task_id: int) -> None:
        self._exec("UPDATE actualizador_json SET estado='DISPONIBLE' WHERE id=?", (task_id,))

    def log_execution_start(self, task_id: int) -> None:
        self._exec(
            "INSERT INTO log_principal (id_tarea, estado) VALUES (?, 'En ejecucion')",
            (task_id,),
        )

    def log_execution_end(self, task_id: int) -> None:
        self._exec(
            "UPDATE log_principal SET estado='Finalizado OK', fecha_fin=datetime('now') "
            "WHERE id_tarea=?", (task_id,)
        )

    def log_execution_error(self, task_id: int, error: str) -> None:
        self._exec(
            "INSERT INTO log_errores (id_tarea, error) VALUES (?, ?)", (task_id, error)
        )
        self._exec(
            "UPDATE log_principal SET estado='Finalizado en Error', fecha_fin=datetime('now') "
            "WHERE id_tarea=?", (task_id,)
        )

    def log_orchestrator_ok(self, system_id: int, date: str, threat_id: int) -> None:
        self._log("OK", system_id, date, threat_id)

    def log_orchestrator_error(self, system_id: int, date: str, threat_id: int) -> None:
        self._log("ERROR", system_id, date, threat_id)

    def _log(self, status: str, system_id: int, date: str, threat_id: int) -> None:
        self._exec(
            "INSERT INTO orchestrators (estado, system_id, fecha, threat_id) VALUES (?,?,?,?)",
            (status, system_id, date, threat_id),
        )

    def _exec(self, sql: str, params: tuple = ()) -> None:
        self._conn.execute(sql, params)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()
