"""
Ministerio de Economía (Subsecretaría de Programación Macroeconómica): PIB en dólares.

Qué hace (Paso 3d; criterios, sección 22, punto 2; decisión 2 del 01/12/2026, al auditar el Paso 3d-2):
    - descargar_pib_usd(): baja los dos CSV del dataset "Producto Interno Bruto en dólares, Producto
      Interno Bruto per cápita y población" (catálogo sspm de datos.gob.ar, dataset 9): anual
      (distribución 9.1) y trimestral (9.2). Descarga condicional: el servidor informa Last-Modified y ETag.
    - leer_pib_usd(ruta): devuelve la tabla tal como la publica el Ministerio, con la fecha como índice.

Qué trae cada CSV (verificado el 01/12/2026):
    indice_tiempo, pib_precios_corrientes (millones de pesos), pib_precios_2004 (millones de pesos de
    2004), tcn_pesos_dolares (pesos por dólar), pib_dolares_precios_corrientes (millones de USD),
    poblacion, pib_per_capita_pesos_corrientes, pib_per_capita_dolares_corrientes, indice_precios_constantes.
    - Anual: 2004 a 2025. El tipo de cambio es el promedio del año.
    - Trimestral: 1T 2004 a 2T 2026, con los valores ANUALIZADOS (como el INDEC): el PIB del trimestre
      en dólares es pib_dolares_precios_corrientes / 4. Se verifica en el armador
      (bloques/sector_externo/cocientes_pib.py): el PIB en pesos coincide con el trimestral anualizado
      del INDEC y el PIB en dólares es el PIB en pesos dividido por el tipo de cambio de la misma fila.
    - Los títulos de los recursos en el portal dicen "Base 1993", pero los nombres de los archivos y los
      valores son base 2004. Ni la página del dataset ni los metadatos de la API de Series de Tiempo
      describen el tipo de cambio (los criterios, sección 22, lo describen como el mayorista del BCRA).
      El armador lo compara con el TCNPM del BCRA (A 3500, promedio de los meses del período).

Fuente: https://datos.gob.ar/dataset/producto-interno-bruto-en-dolares-producto-interno-bruto-per-capita-y-poblacion1
    (licencia Creative Commons Attribution 4.0, según los metadatos del catálogo y del dataset;
    fuente declarada: INDEC y Secretaría de Política Económica, Ministerio de Economía).
Genera: las versiones en datos/crudos/ministerio_economia/versiones/ (registro en
    datos/registros/versiones_crudos.csv).
"""

from __future__ import annotations

import pandas as pd

from comun.descargas import descargar_condicional, leer_bytes

URL_DISTRIBUCIONES = "https://infra.datos.gob.ar/catalog/sspm/dataset/9/distribution/"
PIB_USD = {
    "anual": ("pib_dolares_anual.csv",
              URL_DISTRIBUCIONES + "9.1/download/producto-interno-bruto-precios-corrientes-valores-anuales-base-2004.csv"),
    "trimestral": ("pib_dolares_trimestral.csv",
                   URL_DISTRIBUCIONES + "9.2/download/producto-interno-bruto-precios-corrientes-valores-trimestrales-base-2004.csv"),
}
URL_DATASET = "https://datos.gob.ar/dataset/producto-interno-bruto-en-dolares-producto-interno-bruto-per-capita-y-poblacion1"
COLUMNAS = ["pib_precios_corrientes", "pib_precios_2004", "tcn_pesos_dolares", "pib_dolares_precios_corrientes"]


def descargar_pib_usd() -> dict[str, dict]:
    """Baja (si cambiaron) los CSV anual y trimestral. Devuelve {"anual": registro, "trimestral": registro}."""
    return {frecuencia: descargar_condicional(url, "ministerio_economia", nombre)
            for frecuencia, (nombre, url) in PIB_USD.items()}


URL_CATALOGO_SSPM = "https://infra.datos.gob.ar/catalog/sspm/dataset/"


def url_distribucion(distribucion: str, archivo: str) -> str:
    """URL de descarga de una distribución del catálogo SSPM, por ejemplo ("197.1", "indice-...csv")."""
    return f"{URL_CATALOGO_SSPM}{distribucion.split('.')[0]}/distribution/{distribucion}/download/{archivo}"


def descargar_distribucion(distribucion: str, archivo: str) -> dict:
    """Baja (si cambió: el servidor informa Last-Modified y ETag) un CSV del catálogo SSPM y lo versiona
    como datos/crudos/ministerio_economia/sspm_<distribución>.csv. Devuelve el registro."""
    return descargar_condicional(url_distribucion(distribucion, archivo), "ministerio_economia", f"sspm_{distribucion}.csv")


def leer_columna(version, columna: str) -> pd.Series:
    """Una columna de un CSV del catálogo SSPM, con la fecha (indice_tiempo) como índice y sin los vacíos.
    Frena si la columna no está o si hay fechas repetidas."""
    tabla = pd.read_csv(leer_bytes(version), parse_dates=["indice_tiempo"])
    if columna not in tabla.columns:
        raise ValueError(f"El CSV del catálogo SSPM no trae la columna {columna}")
    serie = tabla.set_index("indice_tiempo")[columna].astype(float).dropna().sort_index()
    if serie.index.duplicated().any():
        raise ValueError(f"El CSV del catálogo SSPM tiene fechas repetidas en {columna}")
    serie.index.name = "fecha"
    return serie


def leer_pib_usd(version) -> pd.DataFrame:
    """Lee una versión guardada (ruta del .gz) y devuelve las columnas de COLUMNAS, con la fecha
    (primer día del período) como índice. Frena si falta alguna columna o hay fechas repetidas."""
    tabla = pd.read_csv(leer_bytes(version), parse_dates=["indice_tiempo"])
    faltan = [c for c in COLUMNAS if c not in tabla.columns]
    if faltan:
        raise ValueError(f"El CSV del Ministerio de Economía no trae las columnas {faltan}")
    tabla = tabla.set_index("indice_tiempo")[COLUMNAS].astype(float)
    if tabla.index.duplicated().any():
        raise ValueError("El CSV del Ministerio de Economía tiene fechas repetidas")
    tabla.index.name = "fecha"
    return tabla.sort_index()
