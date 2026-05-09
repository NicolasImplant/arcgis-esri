-- ---------------------------------------------------------------
-- Development seed schema for update-image-services
-- Mirrors the production PostgreSQL schema intent.
-- Run automatically by Docker Compose on first postgres startup.
-- ---------------------------------------------------------------

CREATE SCHEMA IF NOT EXISTS "Transversal";
CREATE SCHEMA IF NOT EXISTS "Log";

-- Task queue
CREATE TABLE IF NOT EXISTS "Transversal"."GEN_Actualizador_JSON" (
    id                    SERIAL PRIMARY KEY,
    id_modulo             INTEGER NOT NULL,
    id_sistema_productivo INTEGER NOT NULL,
    id_amenaza            INTEGER NOT NULL,
    id_riesgo             INTEGER,
    actualizador_contexto TEXT,
    estado                TEXT    NOT NULL DEFAULT 'DISPONIBLE',
    fecha_disponible      TIMESTAMPTZ DEFAULT now(),
    fecha_fin             TIMESTAMPTZ
);

-- Mosaic URL registry
CREATE TABLE IF NOT EXISTS "Transversal"."GEN_Amenaza" (
    id_modulo             INTEGER NOT NULL,
    id_sistema_productivo INTEGER NOT NULL,
    id_amenaza            INTEGER NOT NULL,
    id_contexto           INTEGER NOT NULL,
    url_mosaico           TEXT NOT NULL,
    PRIMARY KEY (id_modulo, id_sistema_productivo, id_amenaza, id_contexto)
);

-- Orchestrator status log
CREATE TABLE IF NOT EXISTS "Transversal"."GEN_Orquestadores" (
    id                  SERIAL PRIMARY KEY,
    estado              TEXT,
    orquestador         TEXT,
    sistema_productivo  INTEGER,
    fecha_siembra       DATE,
    id_amenaza          INTEGER,
    created_at          TIMESTAMPTZ DEFAULT now()
);

-- Execution log
CREATE TABLE IF NOT EXISTS "Log"."Log_Principal" (
    id_ejecucion  SERIAL PRIMARY KEY,
    id_tarea      INTEGER,
    estado        TEXT,
    fecha_inicio  TIMESTAMPTZ DEFAULT now(),
    fecha_fin     TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS "Log"."Log_Errores" (
    id          SERIAL PRIMARY KEY,
    id_ejecucion INTEGER REFERENCES "Log"."Log_Principal"(id_ejecucion),
    id_tarea    INTEGER,
    error       TEXT,
    tabla       TEXT,
    paso        TEXT,
    created_at  TIMESTAMPTZ DEFAULT now()
);

-- Sample task for testing
INSERT INTO "Transversal"."GEN_Actualizador_JSON"
    (id_modulo, id_sistema_productivo, id_amenaza, id_riesgo, actualizador_contexto, estado)
VALUES
    (1, 1, 1, 1, 'test/path/json', 'DISPONIBLE')
ON CONFLICT DO NOTHING;
