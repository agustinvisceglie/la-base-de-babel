"""
Lectores, uno por organismo (por ejemplo, lectores/indec.py o lectores/secretaria_energia.py).

Un lector baja (con comun/descargas.py, versionando) y lee un archivo de la fuente, y lo devuelve como
tabla con las columnas y las unidades de la fuente. No convierte unidades, no agrupa, no suma y no
elige variantes: eso lo hacen los armadores de bloques/. Cada lector tiene tests contra valores
publicados por la fuente. Hoy: indec.py, indec_cuentas.py, indec_comex.py, api_series_tiempo.py,
secretaria_energia.py, bcra.py, bls.py, eia.py, ministerio_economia.py (PIB en dólares) y normas.py
(textos oficiales de las normas de los registros). FRED quedó fuera de las fuentes el 01/12/2026.
"""
