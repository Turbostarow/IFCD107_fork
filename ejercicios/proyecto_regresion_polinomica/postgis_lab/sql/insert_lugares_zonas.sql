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