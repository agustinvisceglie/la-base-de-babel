"""
IDECBA (Instituto de Estadística y Censos de la Ciudad de Buenos Aires): IPCBA, para validar (Paso 5).

Qué hace:
    - descargar_evolucion(): baja (si cambió) el archivo del banco de datos "IPCBA. Evolución del nivel general,
      estacionales, regulados y resto IPCBA. Índices y variaciones porcentuales respecto del mes anterior.
      Ciudad de Buenos Aires. Julio de 2012 / febrero de 2022" (índice base julio 2011 - junio 2012 = 100).
    - leer_nivel_general(): el índice del nivel general, mensual.
    Uso (decisión 1 del 01/12/2026, Paso 5): solo para validar algunos meses del tramo CABA del empalme del IPC
    contra el publicador original. La serie que se carga sale del catálogo SSPM del Ministerio de Economía
    (CC BY 4.0). Este archivo queda como crudo local (no va a Git) y en la validación del repositorio va solo la
    diferencia, no sus valores: la Ley 6724 de la Ciudad pide autorización del IDECBA para que terceros
    publiquen sus datos sin editar.
    Regla 11 (revisado el 01/12/2026): estadisticaciudad.gob.ar no tiene robots.txt.

Fuente: https://www.estadisticaciudad.gob.ar/eyc/banco-datos/ipcba-evolucion-del-nivel-general-estacionales-regulados-y-resto-ipcba-indices-y-variaciones-porcentuales-respecto-del-mes-anterior-ciudad-de-buenos-aires-julio-de-2012-enero-de-2016/
Genera: las versiones en datos/crudos/idecba/versiones/ (registro en datos/registros/versiones_crudos.csv).
"""

from __future__ import annotations

import datetime as dt

import openpyxl
import pandas as pd

from comun.descargas import descargar_condicional, leer_bytes

URL_EVOLUCION = "https://www.estadisticaciudad.gob.ar/eyc/wp-content/uploads/2022/02/Evol_gral_estac_reg_resto.xlsx"


def descargar_evolucion() -> dict:
    return descargar_condicional(URL_EVOLUCION, "idecba", "Evol_gral_estac_reg_resto.xlsx")


def leer_nivel_general(version) -> pd.Series:
    """Hoja Evol_gral_estac_reg_resto: columna A (mes) y B (índice del nivel general). Frena si el encabezado no
    dice "Nivel General" o si hay meses repetidos."""
    libro = openpyxl.load_workbook(leer_bytes(version), read_only=True, data_only=True)
    hoja = libro["Evol_gral_estac_reg_resto"]
    filas = list(hoja.iter_rows(values_only=True))
    encabezado = next((i for i, fila in enumerate(filas) if fila[1] and str(fila[1]).strip() == "Nivel General"), None)
    if encabezado is None:
        raise ValueError("El archivo del IDECBA no tiene la columna 'Nivel General' donde se esperaba")
    valores = {}
    for fila in filas[encabezado + 1:]:
        if isinstance(fila[0], dt.datetime) and isinstance(fila[1], (int, float)):
            valores[pd.Timestamp(fila[0]).replace(day=1)] = float(fila[1])
    serie = pd.Series(valores).sort_index()
    if serie.index.duplicated().any():
        raise ValueError("El archivo del IDECBA tiene meses repetidos")
    serie.index.name = "fecha"
    return serie
