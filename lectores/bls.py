"""
BLS (Bureau of Labor Statistics, EE.UU.): índice de precios al consumidor CPI-U (Paso 3d; criterios, sección 9).

Qué hace:
    - descargar_cpi(): baja la serie CUUR0000SA0 (CPI-U, nivel general, promedio de ciudades, sin
      desestacionalizar) de la API pública del BLS, sin clave (hasta 10 años por consulta), en tres
      ventanas fijas: 2004-2013, 2014-2023 y 2024-2033 (la última se completa con los años que vayan saliendo).
      La API no informa fecha ni ETag (regla 8 a: son archivos chicos y el tamaño viene en el
      Content-Length): se bajan y se comparan con la última versión. Como cada respuesta trae su
      tiempo de respuesta ("responseTime"), el hash cambia siempre: por eso se comparan los datos
      (Results) y, si son los mismos, no se guarda otra versión (comun/descargas.py, mismo_contenido).
    - leer_cpi(): lee las versiones guardadas y devuelve la serie mensual tal como viene: el valor y
      las notas del BLS (por ejemplo, octubre de 2025 viene sin valor y con la nota "Data unavailable
      due to the 2025 lapse in appropriations"). Completar meses faltantes lo hace el armador, con la
      regla aprobada y la excepción registrada.
    Lector (sin criterios económicos).

Fuente: https://api.bls.gov/publicAPI/v2/timeseries/data/CUUR0000SA0 (BLS, organismo oficial de EE.UU.;
    obra del gobierno de EE.UU., dominio público: no verificado en la página del BLS, que pide un
    contacto en el User-Agent y no se lo mandamos).
Genera: las versiones en datos/crudos/bls/versiones/ (con su registro en datos/registros/versiones_crudos.csv).
"""

from __future__ import annotations

import json

import pandas as pd

from comun.descargas import DescargaFrenada, descargar_condicional, leer_bytes, metadatos_get

SERIE_CPI_U = "CUUR0000SA0"
URL_API = "https://api.bls.gov/publicAPI/v2/timeseries/data/{serie}?startyear={desde}&endyear={hasta}"
VENTANAS = [(2004, 2013), (2014, 2023), (2024, 2033)]


def _datos(contenido: bytes) -> list:
    """Los datos de una respuesta de la API, en un orden fijo (sin el "sobre": responseTime, message)."""
    respuesta = json.loads(contenido)
    if respuesta.get("status") != "REQUEST_SUCCEEDED":
        raise DescargaFrenada(f"La API del BLS no devolvió datos: {respuesta.get('status')} {respuesta.get('message')}")
    return sorted((s["seriesID"], d["year"], d["period"], d["value"],
                   tuple(sorted(n.get("text", "") for n in d.get("footnotes", []) if n)))
                  for s in respuesta["Results"]["series"] for d in s["data"])


def _mismos_datos(viejo: bytes, nuevo: bytes) -> bool:
    return _datos(viejo) == _datos(nuevo)


def descargar_cpi(serie: str = SERIE_CPI_U) -> list[dict]:
    """Baja (o verifica) las tres ventanas y devuelve sus registros de descarga."""
    registros = []
    for desde, hasta in VENTANAS:
        url = URL_API.format(serie=serie, desde=desde, hasta=hasta)
        registros.append(descargar_condicional(url, "bls", f"{serie}_{desde}_{hasta}.json",
                                               obtener_metadatos=metadatos_get, mismo_contenido=_mismos_datos))
    return registros


def leer_cpi(registros: list[dict]) -> pd.DataFrame:
    """Serie mensual (índice `fecha`) con columnas valor (None si el BLS no lo publicó) y nota_bls."""
    filas = []
    for registro in registros:
        respuesta = json.loads(leer_bytes(registro["version"]).read())
        for serie in respuesta["Results"]["series"]:
            for d in serie["data"]:
                if not d["period"].startswith("M") or d["period"] == "M13":  # M13 = promedio anual
                    continue
                valor = d["value"].strip()
                filas.append({"fecha": pd.Timestamp(int(d["year"]), int(d["period"][1:]), 1),
                              "valor": float(valor) if valor not in ("-", "") else None,
                              "nota_bls": "; ".join(n.get("text", "") for n in d.get("footnotes", []) if n and n.get("text"))})
    tabla = pd.DataFrame(filas).set_index("fecha").sort_index()
    if tabla.index.duplicated().any():
        raise ValueError("CPI del BLS: meses repetidos entre ventanas")
    return tabla
