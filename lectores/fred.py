"""
FRED (Banco de la Reserva Federal de St. Louis): series de control (Paso 3d).

Qué hace:
    - descargar_serie() y leer_serie(): baja el CSV de una serie de FRED (fredgraph.csv) y la lee tal
      como viene (fecha y valor; los meses sin dato vienen vacíos). Se usa solo como control: por
      ejemplo, el CPI-U sin desestacionalizar (CPIAUCNS), que FRED republica del BLS, para contrastar
      la serie que bajamos de la API del BLS.
    El servidor no responde pedidos HEAD: los encabezados (Last-Modified y tamaño) se piden con GET
    (comun/descargas.metadatos_get).
    Lector (sin criterios económicos).

Fuente: https://fred.stlouisfed.org/graph/fredgraph.csv?id=<serie> (Federal Reserve Bank of St. Louis;
    el CPI es del BLS, dominio público). Uso: solo control de validación, no dato de la base.
Genera: las versiones en datos/crudos/fred/versiones/ (con su registro en datos/registros/versiones_crudos.csv).
"""

from __future__ import annotations

import pandas as pd

from comun.descargas import descargar_condicional, leer_bytes, metadatos_get

URL_SERIE = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={serie}"


def descargar_serie(serie: str) -> dict:
    return descargar_condicional(URL_SERIE.format(serie=serie), "fred", f"{serie}.csv", obtener_metadatos=metadatos_get)


def leer_serie(registro: dict) -> pd.Series:
    tabla = pd.read_csv(leer_bytes(registro["version"]))
    tabla = tabla.rename(columns={tabla.columns[0]: "fecha", tabla.columns[1]: "valor"})
    tabla["fecha"] = pd.to_datetime(tabla["fecha"])
    serie = pd.to_numeric(tabla.set_index("fecha")["valor"], errors="coerce")
    return serie
