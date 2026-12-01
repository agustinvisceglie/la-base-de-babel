"""
EIA (Energy Information Administration, EE.UU.): precios spot del petróleo (Paso 3d; criterios, sección 8.2).

Qué hace:
    - descargar(): baja (si cambió el Last-Modified o el ETag) un archivo de la serie histórica de la
      EIA: RBRTEd.xls (Brent spot FOB, diario), RBRTEm.xls (mensual) o RBRTEa.xls (anual).
    - leer_serie(): lee la hoja "Data 1" (fecha y valor, en USD por barril). La EIA fecha cada mes el
      día 15 y cada año el 30 de junio: se devuelven con el primer día del mes y el 1 de enero del año;
      el diario, con su fecha. El archivo anual trae solo años cerrados (verificado el 01/12/2026).
    Lector (sin criterios económicos).

Fuente: https://www.eia.gov/dnav/pet/hist/RBRTEm.htm (EIA, organismo oficial de EE.UU.; dominio público:
    "U.S. government publications are in the public domain", https://www.eia.gov/about/copyrights_reuse.php).
Genera: las versiones en datos/crudos/eia/versiones/ (con su registro en datos/registros/versiones_crudos.csv).
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import xlrd

from comun.descargas import RAIZ, descargar_condicional, leer_bytes

URL_HISTORICO = "https://www.eia.gov/dnav/pet/hist_xls/"
BRENT_MENSUAL = URL_HISTORICO + "RBRTEm.xls"
BRENT_DIARIO = URL_HISTORICO + "RBRTEd.xls"
BRENT_ANUAL = URL_HISTORICO + "RBRTEa.xls"
FRECUENCIAS = ("diaria", "mensual", "anual")


def descargar(url: str) -> tuple[Path, dict]:
    registro = descargar_condicional(url, "eia", Path(url).name)
    return RAIZ / registro["version"], registro


def leer_serie(ruta: Path, frecuencia: str) -> pd.Series:
    """Hoja "Data 1": verifica que la fila 2 diga el código de la serie (Sourcekey) y lee fecha y valor.
    `frecuencia` ("diaria", "mensual" o "anual") dice cómo normalizar la fecha."""
    if frecuencia not in FRECUENCIAS:
        raise ValueError(f"frecuencia {frecuencia!r}: tiene que ser una de {FRECUENCIAS}")
    hoja = xlrd.open_workbook(file_contents=leer_bytes(ruta).read()).sheet_by_name("Data 1")
    if str(hoja.cell_value(1, 0)).strip() != "Sourcekey":
        raise ValueError(f"{ruta.name}: la hoja Data 1 no tiene la fila Sourcekey donde se esperaba")
    valores = {}
    for r in range(3, hoja.nrows):
        fecha, valor = hoja.cell(r, 0), hoja.cell(r, 1)
        if fecha.ctype != xlrd.XL_CELL_DATE or not isinstance(valor.value, float):
            continue
        dia = pd.Timestamp(xlrd.xldate.xldate_as_datetime(fecha.value, 0))
        valores[{"diaria": dia, "mensual": dia.replace(day=1), "anual": dia.replace(month=1, day=1)}[frecuencia]] = valor.value
    serie = pd.Series(valores, name=str(hoja.cell_value(1, 1)).strip()).sort_index()
    serie.index.name = "fecha"
    if serie.index.duplicated().any():
        raise ValueError(f"{ruta.name}: fechas repetidas")
    return serie
