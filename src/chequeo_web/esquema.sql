-- Historial de auditorías. Sirve para el seguimiento de cada cliente y para el estudio
-- «Estado web de los negocios de Arequipa» (exportable a Power BI).

CREATE TABLE IF NOT EXISTS auditoria (
    id                 INTEGER PRIMARY KEY,
    fecha              TEXT NOT NULL,          -- ISO 8601, hora local
    negocio            TEXT,
    rubro              TEXT,                   -- restaurante, ferretería, clínica...
    distrito           TEXT,
    url                TEXT NOT NULL,
    url_final          TEXT,
    puntaje            INTEGER,                -- NULL si el sitio no se pudo abrir
    con_navegador      INTEGER NOT NULL DEFAULT 0,
    segundos_auditoria REAL,
    error              TEXT                    -- motivo si el sitio no se pudo abrir
);

CREATE TABLE IF NOT EXISTS hallazgo (
    auditoria_id INTEGER NOT NULL REFERENCES auditoria(id) ON DELETE CASCADE,
    codigo       TEXT NOT NULL,                -- https, whatsapp, viewport...
    categoria    TEXT NOT NULL,
    estado       TEXT NOT NULL CHECK (estado IN ('ok', 'aviso', 'falla', 'omitido')),
    puntos       REAL NOT NULL,
    maximo       REAL NOT NULL,
    titulo       TEXT NOT NULL,
    PRIMARY KEY (auditoria_id, codigo)
);

-- La auditoría más reciente de cada sitio (el estudio no debe contar dos veces a nadie).
CREATE VIEW IF NOT EXISTS v_ultima_auditoria AS
SELECT *
FROM (
    SELECT a.*,
           ROW_NUMBER() OVER (PARTITION BY url ORDER BY fecha DESC, id DESC) AS orden
    FROM auditoria a
)
WHERE orden = 1;

-- Qué problemas son más comunes entre los negocios auditados.
CREATE VIEW IF NOT EXISTS v_problemas_frecuentes AS
SELECT h.codigo,
       h.categoria,
       COUNT(*)                                            AS sitios_medidos,
       SUM(h.estado = 'falla')                             AS fallas,
       SUM(h.estado = 'aviso')                             AS avisos,
       ROUND(100.0 * SUM(h.estado IN ('falla', 'aviso')) / COUNT(*), 1) AS pct_con_problema
FROM hallazgo h
JOIN v_ultima_auditoria u ON u.id = h.auditoria_id
WHERE h.estado <> 'omitido'
GROUP BY h.codigo, h.categoria
ORDER BY pct_con_problema DESC;
