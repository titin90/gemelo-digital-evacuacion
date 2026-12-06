# Decisiones del 2026-12-06

## Isócronas del fuego (caso 2024)
- GOES-16 ABI-L2-FDCF (cada 10 min) — bucket público `noaa-goes16` de AWS, sin clave
- Sentinel-2 para el perímetro de la zona quemada (borde)
- Cronología de prensa para contraste (17:39, 18:20, 18:32, 18:37)
- FIRMS NO se usa (VIIRS pasa dos veces al día, no cubre la ventana crítica)

## Población por manzana
- Censo 2017 por manzana (no 2024 — se levantó después del incendio)
- Plan B: huellas de edificios (Google/Microsoft) × 3,1 personas
- Factor de presencia editable al 100%

## Polígono
- Dos polígonos: zona de evacuación + área del grafo (zona + 1,5 km buffer)
- Sectores automáticos por salida del cerro
- Destinos mixtos: 3 puntos físicos + sumideros

## Elevación
- Copernicus GLO-30 (plan B SRTM); si no funciona en 20 min, ignorar y declarar
- Tobler a pie; factor leve en autos (10% pendiente → mitad de velocidad)
- Escaleras a 0,5 m/s

## Aluvión Las Condes
- Pipeline simplificado: grafo propio, población por huellas × 3,1, 1-2 sectores, destinos laterales en altura
- Cierres escalonados a 3 m/s desde 16:50
- Calles nombradas + tramos a <50m del cauce
- Barrido 16:00-17:00

## Valores «a calibrar»
- Supuestos declarados con control de 75 min
- Weibull en S; salida espontánea por distancia al fuego (1 km)
- 3 escenarios: pesimista, base, optimista

## Campamentos
- Catastro Minvu/TECHO → polígonos desde imagen satelital → límite declarado
- Escenario pesimista por defecto
- Cifra aparte en la app
