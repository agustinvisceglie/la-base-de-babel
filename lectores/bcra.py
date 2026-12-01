"""
BCRA: balance cambiario, tipo de cambio de referencia (Com. A 3500) y REM (Paso 3d).

Qué hace:
    - leer_balance_cambiario(): de la hoja "Balance Cambiario" del anexo estadístico del mercado de
      cambios, la serie mensual de cada columna (códigos bal001 a bal053, en millones de USD) y los
      totales anuales que publica la misma hoja. Signo del BCRA: los ingresos de divisas son
      positivos y las salidas, negativas (hoja "Observaciones", nota 1). Elegir columnas, dar vuelta
      el signo o sumar lo hace el armador.
    - leer_mercado_cambios_por_sector(): de la hoja larga "Datos Mercado de Cambios" (mes, sector,
      monto en USD y concepto en cuatro niveles A, B, C y D), la suma mensual de un sector y de un
      concepto de nivel B, en USD, con el signo del BCRA.
    - leer_tcnpm() y leer_a3500_diario(): del archivo com3500.xls, el tipo de cambio nominal promedio
      mensual (TCNPM) y el tipo de cambio de referencia diario de la Com. A 3500 ($ por USD).
    - leer_rem(): de la "Base de Datos Completa" del histórico del REM, todas las encuestas en formato
      largo (fecha de pronóstico, variable, referencia, período, mediana y demás estadísticos).
    Lector (sin criterios económicos): baja con descarga condicional (comun/descargas.py: los
    archivos del BCRA informan Last-Modified y ETag) y lee la versión guardada (.gz).

Fuentes (BCRA; reutilización permitida con fines informativos, educativos o académicos citando la
    fuente, aviso legal https://www.bcra.gob.ar/aviso-legal/, punto 3):
    - https://www.bcra.gob.ar/estadisticas-estandarizadas-sobre-la-evolucion-del-mercado-de-cambios/
    - https://www.bcra.gob.ar/tipo-cambio-referencia-comunicacion-a-3500-tcnpm/
    - https://www.bcra.gob.ar/relevamiento-expectativas-mercado-rem/
Genera: las versiones en datos/crudos/bcra/versiones/ (con su registro en datos/registros/versiones_crudos.csv).
"""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

import openpyxl
import pandas as pd
import xlrd

from comun.descargas import RAIZ, descargar_condicional, leer_bytes, metadatos_get

URL_ARCHIVOS = "https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/"
URL_ANEXO_CAMBIARIO = URL_ARCHIVOS + "informes/anexo-estadistico-mercado-cambios-balance-cambiario.xlsx"
URL_COM3500 = URL_ARCHIVOS + "com3500.xls"
URL_REM_HISTORICO = URL_ARCHIVOS + "informes/relevamiento-expectativas-mercado-historico.xlsx"


def descargar(url: str) -> tuple[Path, dict]:
    """Baja (si cambió) un archivo del BCRA y devuelve (ruta de la versión guardada, registro)."""
    registro = descargar_condicional(url, "bcra", Path(url).name)
    return RAIZ / registro["version"], registro


# API de estadísticas del BCRA, v4.0 (documentación:
# https://www.bcra.gob.ar/archivos/Catalogo/Content/files/pdf/principales-variables-v4.pdf). Sin clave; tráfico
# limitado por IP. No informa el tamaño de la respuesta: se consulta con el tope de 5 MB de la regla 8 (c) y
# pidiendo solo el rango de fechas necesario (aprobado por Agustín el 01/12/2026).
URL_API = "https://api.bcra.gob.ar/estadisticas/v4.0/"


def descargar_api(ruta: str, nombre: str) -> dict:
    """Una consulta a la API (por ejemplo "monetarias" o "monetarias/27?desde=...&hasta=..."), versionada como
    datos/crudos/bcra/<nombre>. Devuelve el registro."""
    return descargar_condicional(URL_API + ruta, "bcra", nombre, obtener_metadatos=metadatos_get, es_api=True)


def leer_api(registro: dict) -> dict:
    """El JSON de una respuesta de la API guardada."""
    import json
    return json.loads(leer_bytes(registro["version"]).read().decode("utf-8"))


def _libro_xlsx(ruta: Path) -> openpyxl.Workbook:
    return openpyxl.load_workbook(leer_bytes(ruta), read_only=True, data_only=True)


def leer_balance_cambiario(ruta: Path) -> dict:
    """Lee la hoja "Balance Cambiario". Las columnas se identifican por el código de la fila de
    códigos (bal000 = mes, bal001...). Devuelve {"mensual": tabla con índice `fecha` y una columna por
    código, "anual": tabla con índice `anio` (filas debajo de "Totales anuales")}, en millones de USD."""
    hoja = _libro_xlsx(ruta)["Balance Cambiario"]
    codigos, mensual, anual, en_anuales = None, [], [], False
    for fila in hoja.iter_rows(values_only=True):
        if fila and fila[0] == "bal000":
            codigos = list(fila)
            continue
        if codigos is None or not fila or fila[0] is None:
            continue
        if fila[0] == "Totales anuales":
            en_anuales = True
            continue
        valores = {c: v for c, v in zip(codigos, fila) if c and c != "bal000" and isinstance(v, (int, float))}
        if isinstance(fila[0], dt.datetime) and not en_anuales:
            mensual.append({"fecha": pd.Timestamp(fila[0]), **valores})
        elif en_anuales and str(fila[0]).strip().isdigit():
            anual.append({"anio": int(str(fila[0]).strip()), **valores})
    if codigos is None:
        raise ValueError(f"{ruta.name}: no se encontró la fila de códigos (bal000) en la hoja Balance Cambiario")
    tabla_mensual = pd.DataFrame(mensual).set_index("fecha").sort_index()
    if tabla_mensual.index.duplicated().any():
        raise ValueError(f"{ruta.name}: meses repetidos en el balance cambiario")
    return {"mensual": tabla_mensual, "anual": pd.DataFrame(anual).set_index("anio").sort_index()}


def leer_mercado_cambios_por_sector(ruta: Path, sector: str, concepto_b: str) -> pd.DataFrame:
    """Suma mensual, en USD y con el signo del BCRA, de la hoja "Datos Mercado de Cambios" para un
    sector (columna "Sector", por ejemplo "Personas Humanas") y un concepto de nivel B (por ejemplo
    "03- Compra-venta de billetes y transferencia de divisas sin fines específicos"). Devuelve una
    tabla con índice `fecha` y columnas por concepto de nivel C (ingresos y egresos) y "neto"."""
    hoja = _libro_xlsx(ruta)["Datos Mercado de Cambios"]
    encabezado, filas = None, []
    for fila in hoja.iter_rows(values_only=True):
        if encabezado is None:
            if fila and fila[0] == "Anexo":
                encabezado = list(fila)
            continue
        registro = dict(zip(encabezado, fila))
        if registro.get("Sector") == sector and registro.get("B") == concepto_b:
            filas.append({"fecha": pd.Timestamp(registro["Mes"]), "C": registro["C"], "monto_usd": registro["Monto"] or 0})
    if encabezado is None:
        raise ValueError(f"{ruta.name}: no se encontró el encabezado de la hoja Datos Mercado de Cambios")
    if not filas:
        raise ValueError(f"{ruta.name}: no hay filas para el sector '{sector}' y el concepto '{concepto_b}'")
    largo = pd.DataFrame(filas)
    tabla = largo.pivot_table(index="fecha", columns="C", values="monto_usd", aggfunc="sum").sort_index()
    tabla["neto"] = tabla.sum(axis=1)
    return tabla


MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def _mes_de_celda(celda: xlrd.sheet.Cell) -> pd.Timestamp | None:
    """El mes de una celda de la columna "Mes" de la hoja de TCNPM. La hoja trae fechas que no siempre
    caen el día 1 (por ejemplo, 02/04/2005 para abril de 2005) y algunos meses de 2009 escritos como
    texto ("Enero-09", "abril-09"): se normalizan al primer día del mes."""
    if celda.ctype == xlrd.XL_CELL_DATE:
        return pd.Timestamp(xlrd.xldate.xldate_as_datetime(celda.value, 0)).replace(day=1)
    texto = str(celda.value).strip().lower()
    encontrado = re.fullmatch(r"([a-z]+)-(\d{2})", texto)
    if encontrado and encontrado.group(1) in MESES:
        return pd.Timestamp(2000 + int(encontrado.group(2)), MESES.index(encontrado.group(1)) + 1, 1)
    return None


def leer_tcnpm(ruta: Path) -> pd.Series:
    """Hoja "Serie de TCNPM" de com3500.xls: tipo de cambio nominal promedio mensual ($ por USD),
    con índice `fecha` (primer día del mes). Frena si dos filas caen en el mismo mes."""
    hoja = xlrd.open_workbook(file_contents=leer_bytes(ruta).read()).sheet_by_name("Serie de TCNPM")
    valores = {}
    for r in range(hoja.nrows):
        mes, valor = _mes_de_celda(hoja.cell(r, 1)), hoja.cell(r, 2)
        if mes is None or not isinstance(valor.value, float):
            continue
        if mes in valores:
            raise ValueError(f"{ruta.name}: dos filas para {mes:%m/%Y} en la hoja Serie de TCNPM")
        valores[mes] = valor.value
    serie = pd.Series(valores, name="tcnpm").sort_index()
    serie.index.name = "fecha"
    return serie


def leer_a3500_diario(ruta: Path) -> pd.Series:
    """Hoja "TCR diario y TCNPM" de com3500.xls: tipo de cambio de referencia diario ($ por USD)."""
    hoja = xlrd.open_workbook(file_contents=leer_bytes(ruta).read()).sheet_by_name("TCR diario y TCNPM")
    valores = {}
    for r in range(hoja.nrows):
        fecha, valor = hoja.cell(r, 2), hoja.cell(r, 3)
        if fecha.ctype == xlrd.XL_CELL_DATE and isinstance(valor.value, float):
            valores[pd.Timestamp(xlrd.xldate.xldate_as_datetime(fecha.value, 0))] = valor.value
    serie = pd.Series(valores, name="a3500").sort_index()
    serie.index.name = "fecha"
    return serie


def leer_rem(ruta: Path) -> pd.DataFrame:
    """Hoja "Base de Datos Completa" del histórico del REM, en formato largo, con columnas
    fecha_pronostico, variable, referencia, periodo (fecha o texto, como viene) y mediana."""
    tabla = pd.read_excel(leer_bytes(ruta), sheet_name="Base de Datos Completa", header=1)
    tabla = tabla.rename(columns={tabla.columns[0]: "fecha_pronostico", tabla.columns[1]: "variable",
                                  tabla.columns[2]: "referencia", tabla.columns[3]: "periodo", tabla.columns[4]: "mediana"})
    tabla["fecha_pronostico"] = pd.to_datetime(tabla["fecha_pronostico"])
    return tabla[["fecha_pronostico", "variable", "referencia", "periodo", "mediana"]]
