"""
BLS (Bureau of Labor Statistics, EE.UU.): índice de precios al consumidor CPI-U (Paso 3d; criterios, sección 9).

Qué hace:
    - descargar_cpi(): la serie CUUR0000SA0 (CPI-U, nivel general, promedio de ciudades, sin
      desestacionalizar) de la API v2 del BLS (hasta 10 años por consulta), en tres ventanas fijas:
      2004-2013, 2014-2023 y 2024-2033 (la última se completa con los años que vayan saliendo).
      Decisión del 01/12/2026 (revisión de fuentes, regla 11 precisada): la API se usa con la clave de la
      v2 que registra Agustín, en la variable de entorno BLS_API_KEY o en una línea BLS_API_KEY=... del
      archivo .env de la raíz del repositorio (Git no lo sube; nunca va al repositorio ni a un informe).
      Mientras no haya clave, no se consulta el BLS: se usan las versiones guardadas. Con clave, el uso
      queda frenado hasta que Code lo habilite y lo pruebe (paso pendiente).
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
import os

import pandas as pd

from comun.descargas import (CRUDOS, RAIZ, DescargaFrenada, descargar_condicional, leer_bytes, metadatos_get,  # noqa: F401
                             version_registrada)

SERIE_CPI_U = "CUUR0000SA0"
URL_API = "https://api.bls.gov/publicAPI/v2/timeseries/data/{serie}?startyear={desde}&endyear={hasta}"
VENTANAS = [(2004, 2013), (2014, 2023), (2024, 2033)]
VARIABLE_CLAVE = "BLS_API_KEY"
# User-Agent para el BLS (ok explícito de Agustín, 01/12/2026): honesto, con el repositorio público como
# contacto, sin correo ni otros datos. Se usa cuando se habilite la API con clave.
USER_AGENT_BLS = "descarga-datos-publicos/1.0 (+https://github.com/agustinvisceglie/la-base-de-babel)"


def clave_api() -> str | None:
    """La clave de la API v2: de la variable de entorno BLS_API_KEY o del archivo .env de la raíz (que Git
    no sube). None si no hay. Nunca se imprime ni se guarda en un registro."""
    clave = os.environ.get(VARIABLE_CLAVE, "").strip()
    if clave:
        return clave
    archivo = RAIZ / ".env"
    if archivo.exists():
        for linea in archivo.read_text(encoding="utf-8").splitlines():
            nombre, _, valor = linea.partition("=")
            if nombre.strip() == VARIABLE_CLAVE and valor.strip():
                return valor.strip().strip('"').strip("'")
    return None


def nombres_de_archivo(serie: str = SERIE_CPI_U) -> list[str]:
    return [f"{serie}_{desde}_{hasta}.json" for desde, hasta in VENTANAS]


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
    """Las tres ventanas: sin clave, las versiones guardadas (sin consultar el BLS); con clave, frena hasta
    que el uso con clave esté habilitado (decisión del 01/12/2026). Devuelve los registros."""
    if clave_api() is None:
        return [version_registrada(CRUDOS / "bls" / nombre) for nombre in nombres_de_archivo(serie)]
    # Cuando se habilite: v2 con la clave, un User-Agent honesto y la URL sin la clave en los registros.
    raise DescargaFrenada("Hay clave de la API v2 del BLS, pero el uso con clave todavía no está habilitado: "
                          "lo habilita Code, con el sitio fuera de SITIOS_FRENADOS (decisión del 01/12/2026)")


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
