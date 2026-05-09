import logging
from contextlib import contextmanager
from typing import Optional

import psycopg2
import psycopg2.extensions

from ...config.settings import DatabaseSettings
from ...domain.models.task import TaskDetails, UpdateTask
from ...domain.ports.database_port import DatabasePort

logger = logging.getLogger(__name__)


class PostgreSQLAdapter(DatabasePort):
    def __init__(self, settings: DatabaseSettings) -> None:
        self._settings = settings
        self._conn: Optional[psycopg2.extensions.connection] = None

    # ------------------------------------------------------------------
    # Connection management
    # ------------------------------------------------------------------

    def _get_connection(self) -> psycopg2.extensions.connection:
        if self._conn is None or self._conn.closed:
            self._conn = psycopg2.connect(
                dbname=self._settings.name,
                user=self._settings.user,
                password=self._settings.password,
                host=self._settings.host,
                port=self._settings.port,
                sslmode=self._settings.sslmode,
            )
        return self._conn

    @contextmanager
    def _cursor(self):
        conn = self._get_connection()
        with conn.cursor() as cur:
            try:
                yield cur
                conn.commit()
            except Exception:
                conn.rollback()
                raise

    def close(self) -> None:
        if self._conn and not self._conn.closed:
            self._conn.close()

    # ------------------------------------------------------------------
    # Task management
    # ------------------------------------------------------------------

    def get_next_available_task(self) -> Optional[UpdateTask]:
        with self._cursor() as cur:
            cur.execute("""
                SELECT id, id_modulo, id_sistema_productivo, id_amenaza
                FROM "Transversal"."GEN_Actualizador_JSON"
                WHERE estado = 'DISPONIBLE'
                ORDER BY fecha_disponible ASC
                LIMIT 1
            """)
            row = cur.fetchone()
        if row is None:
            return None
        return UpdateTask(id=row[0], module_id=row[1], system_id=row[2], threat_id=row[3])

    def get_task_details(
        self, module_id: int, system_id: int, threat_id: int
    ) -> Optional[TaskDetails]:
        with self._cursor() as cur:
            cur.execute("""
                SELECT
                    aj.id_riesgo,
                    aj.id_modulo,
                    aj.id_sistema_productivo,
                    aj.id_amenaza,
                    aj.actualizador_contexto,
                    array_agg(am.url_mosaico ORDER BY am.id_contexto)
                FROM "Transversal"."GEN_Actualizador_JSON" AS aj
                JOIN "Transversal"."GEN_Amenaza" AS am
                    ON  aj.id_modulo              = am.id_modulo
                    AND aj.id_sistema_productivo  = am.id_sistema_productivo
                    AND aj.id_amenaza             = am.id_amenaza
                WHERE aj.id_modulo              = %s
                  AND aj.id_sistema_productivo  = %s
                  AND aj.id_amenaza             = %s
                GROUP BY
                    aj.id_riesgo, aj.id_modulo, aj.id_sistema_productivo,
                    aj.id_amenaza, aj.actualizador_contexto
                ORDER BY aj.actualizador_contexto
            """, (module_id, system_id, threat_id))
            row = cur.fetchone()
        if row is None:
            return None
        return TaskDetails(
            risk_id=row[0],
            module_id=row[1],
            system_id=row[2],
            threat_id=row[3],
            update_context=row[4],
            mosaic_urls=list(row[5]),
        )

    def mark_task_in_progress(self, task_id: int) -> None:
        with self._cursor() as cur:
            cur.execute(
                'UPDATE "Transversal"."GEN_Actualizador_JSON" SET estado = %s WHERE id = %s',
                ("EN_EJECUCION", task_id),
            )

    def mark_task_complete(self, task_id: int) -> None:
        with self._cursor() as cur:
            cur.execute(
                """UPDATE "Transversal"."GEN_Actualizador_JSON"
                   SET estado = 'TERMINADO', fecha_fin = now() AT TIME ZONE 'CDT'
                   WHERE id = %s""",
                (task_id,),
            )

    def mark_task_available(self, task_id: int) -> None:
        with self._cursor() as cur:
            cur.execute(
                'UPDATE "Transversal"."GEN_Actualizador_JSON" SET estado = %s WHERE id = %s',
                ("DISPONIBLE", task_id),
            )

    # ------------------------------------------------------------------
    # Logging
    # ------------------------------------------------------------------

    def log_execution_start(self, task_id: int) -> None:
        with self._cursor() as cur:
            cur.execute(
                'INSERT INTO "Log"."Log_Principal" (id_tarea, estado) VALUES (%s, %s)',
                (task_id, "En ejecucion"),
            )

    def log_execution_end(self, task_id: int) -> None:
        with self._cursor() as cur:
            cur.execute(
                """UPDATE "Log"."Log_Principal"
                   SET fecha_fin = now() AT TIME ZONE 'CDT', estado = 'Finalizado OK'
                   WHERE id_tarea = %s
                     AND fecha_inicio = (
                         SELECT max(fecha_inicio)
                         FROM "Log"."Log_Principal"
                         WHERE id_tarea = %s
                     )""",
                (task_id, task_id),
            )

    def log_execution_error(self, task_id: int, error: str) -> None:
        with self._cursor() as cur:
            cur.execute(
                """INSERT INTO "Log"."Log_Errores"
                       (id_ejecucion, id_tarea, error, tabla, paso)
                   SELECT id_ejecucion, %s, %s,
                          'Actualizador de mosaicos', 'Calculo final'
                   FROM "Log"."Log_Principal"
                   WHERE id_tarea = %s
                     AND fecha_inicio = (
                         SELECT max(fecha_inicio)
                         FROM "Log"."Log_Principal"
                         WHERE id_tarea = %s
                     )""",
                (task_id, error, task_id, task_id),
            )
            cur.execute(
                """UPDATE "Log"."Log_Principal"
                   SET fecha_fin = now() AT TIME ZONE 'CDT', estado = 'Finalizado en Error'
                   WHERE id_tarea = %s
                     AND fecha_inicio = (
                         SELECT max(fecha_inicio)
                         FROM "Log"."Log_Principal"
                         WHERE id_tarea = %s
                     )""",
                (task_id, task_id),
            )

    def log_orchestrator_ok(self, system_id: int, date: str, threat_id: int) -> None:
        self._log_orchestrator("OK", system_id, date, threat_id)

    def log_orchestrator_error(self, system_id: int, date: str, threat_id: int) -> None:
        self._log_orchestrator("ERROR", system_id, date, threat_id)

    def _log_orchestrator(
        self, status: str, system_id: int, date: str, threat_id: int
    ) -> None:
        with self._cursor() as cur:
            cur.execute(
                """INSERT INTO "Transversal"."GEN_Orquestadores"
                       (estado, orquestador, sistema_productivo, fecha_siembra, id_amenaza)
                   VALUES (%s, 'Actualizador de servicios', %s, %s, %s)""",
                (status, system_id, date, threat_id),
            )
