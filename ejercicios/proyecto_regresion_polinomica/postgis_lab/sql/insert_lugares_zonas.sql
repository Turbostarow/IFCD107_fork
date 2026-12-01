CREATE TABLE aprendizaje.rutas (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre TEXT NOT NULL,
    tipo TEXT,
    geom geometry(LineString, 25830) NOT NULL
);

INSERT INTO aprendizaje.lugares (nombre, categoria, geom)
VALUES
-- Zona Centro
('Biblioteca Central', 'cultura',
 ST_SetSRID(ST_MakePoint(440200, 4470200), 25830)),
('Centro de Salud Centro', 'salud',
 ST_SetSRID(ST_MakePoint(440450, 4470350), 25830)),
('Colegio Central', 'educacion',
 ST_SetSRID(ST_MakePoint(440700, 4470600), 25830)),
('Mercado Centro', 'comercio',
 ST_SetSRID(ST_MakePoint(440850, 4470850), 25830)),

-- Zona Norte
('Biblioteca Norte', 'cultura',
 ST_SetSRID(ST_MakePoint(440250, 4471200), 25830)),
('Centro de Salud Norte', 'salud',
 ST_SetSRID(ST_MakePoint(440500, 4471400), 25830)),
('Polideportivo Norte', 'deporte',
 ST_SetSRID(ST_MakePoint(440750, 4471650), 25830)),
('Estación Norte', 'transporte',
 ST_SetSRID(ST_MakePoint(440850, 4471850), 25830)),

-- Zona Este
('Centro Cultural Este', 'cultura',
 ST_SetSRID(ST_MakePoint(441200, 4470200), 25830)),
('Farmacia Este', 'salud',
 ST_SetSRID(ST_MakePoint(441450, 4470350), 25830)),
('Instituto Este', 'educacion',
 ST_SetSRID(ST_MakePoint(441700, 4470600), 25830)),
('Mercado Este', 'comercio',
 ST_SetSRID(ST_MakePoint(441850, 4470850), 25830)),

-- Zona Sur
('Polideportivo Sur', 'deporte',
 ST_SetSRID(ST_MakePoint(440200, 4469200), 25830)),
('Centro de Salud Sur', 'salud',
 ST_SetSRID(ST_MakePoint(440450, 4469400), 25830)),
('Estación Sur', 'transporte',
 ST_SetSRID(ST_MakePoint(440700, 4469600), 25830)),
('Biblioteca Sur', 'cultura',
 ST_SetSRID(ST_MakePoint(440850, 4469850), 25830));
 
INSERT INTO aprendizaje.zonas (nombre, geom)
VALUES
(
    'Centro',
    ST_GeomFromText(
        'MULTIPOLYGON(((440000 4470000, 441000 4470000, 441000 4471000, 440000 4471000, 440000 4470000)))',
        25830
    )
),
(
    'Norte',
    ST_GeomFromText(
        'MULTIPOLYGON(((440000 4471000, 441000 4471000, 441000 4472000, 440000 4472000, 440000 4471000)))',
        25830
    )
),
(
    'Este',
    ST_GeomFromText(
        'MULTIPOLYGON(((441000 4470000, 442000 4470000, 442000 4471000, 441000 4471000, 441000 4470000)))',
        25830
    )
),
(
    'Sur',
    ST_GeomFromText(
        'MULTIPOLYGON(((440000 4469000, 441000 4469000, 441000 4470000, 440000 4470000, 440000 4469000)))',
        25830
    )
);

INSERT INTO aprendizaje.rutas (nombre, tipo, geom)
VALUES
(
    'Ruta Centro',
    'peatonal',
    ST_GeomFromText(
        'LINESTRING(440100 4470100, 440400 4470300, 440650 4470500, 440900 4470900)',
        25830
    )
),
(
    'Ruta Norte',
    'autobus',
    ST_GeomFromText(
        'LINESTRING(440100 4471100, 440300 4471350, 440550 4471600, 440900 4471900)',
        25830
    )
),
(
    'Ruta Este',
    'bicicleta',
    ST_GeomFromText(
        'LINESTRING(441100 4470100, 441350 4470350, 441650 4470600, 441900 4470900)',
        25830
    )
),
(
    'Ruta Sur',
    'peatonal',
    ST_GeomFromText(
        'LINESTRING(440100 4469100, 440300 4469350, 440550 4469600, 440900 4469900)',
        25830
    )
),
(
    'Ruta Centro-Norte',
    'autobus',
    ST_GeomFromText(
        'LINESTRING(440800 4470500, 440800 4470900, 440800 4471300, 440800 4471800)',
        25830
    )
);