"""
Bloque 8, expectativas: medianas del Relevamiento de Expectativas de Mercado (REM) del BCRA.

Qué hace (Paso 3d: solo los insumos de la regla del PIB nominal de la sección 24.2; el resto del REM
    va en el Paso 12):
    - Inflación mensual esperada (IPC nivel general, INDEC): para cada mes, la mediana del relevamiento
      más reciente que lo pronostica (columna auxiliar fecha_pronostico).
    - Crecimiento real esperado del PIB, variación del promedio anual: para cada año, la mediana del
      relevamiento más reciente.
    - Validación: el último relevamiento contra las tablas del informe de ese mes
      (relevamiento-expectativas-mercado-tablas-AAAA-MM.xlsx), otra publicación del BCRA.

Fuente: BCRA, REM, https://www.bcra.gob.ar/relevamiento-expectativas-mercado-rem/ (histórico y tablas
    del mes; reutilización citando al BCRA).
Genera (lo escribe actualizar.py): datos/series/expectativas/rem_{ipc_mensual,pib_anual}.csv y
    datos/validacion/expectativas/rem_*.csv.
"""

from __future__ import annotations

import re

import pandas as pd

from comun.descargas import descargar_condicional, leer_bytes
from lectores import bcra

PAGINA_REM = "https://www.bcra.gob.ar/relevamiento-expectativas-mercado-rem/"
VARIABLE_IPC = "Precios minoristas (IPC nivel general; INDEC)"
VARIABLE_PIB = "PIB a precios constantes"
_COMUN = {"ajuste_estacional": "original", "uso": "base", "organismo": "BCRA (REM)", "rotulo": "oficial", "tipo": "variación",
          "precios": "no aplica", "fuente_url": PAGINA_REM, "lector": "lectores/bcra.py",
          "criterio": "§24.2: trimestres futuros del PIB nominal con las medianas del REM (decisión 4 del 01/12/2026)",
          "estimados": "son pronósticos (medianas de los participantes del REM)", "tiene_revisiones": "sí: cada relevamiento actualiza los pronósticos",
          "discontinuada": "no", "con_reservas": "no", "informe_validacion": "datos/validacion/expectativas/rem_vs_tablas_del_mes.csv"}
SERIES = [
    {"archivo": "rem_ipc_mensual.csv", "columna": "rem_ipc_var_mensual_mediana_pct", "frecuencia": "mensual",
     "nombre": "REM: inflación mensual esperada (IPC nivel general), mediana del relevamiento más reciente",
     "unidad": "% respecto del mes anterior", "fuente_id": f"histórico del REM, variable '{VARIABLE_IPC}', referencia 'var. % mensual'", **_COMUN},
    {"archivo": "rem_pib_anual.csv", "columna": "rem_pib_var_prom_anual_mediana_pct", "frecuencia": "anual",
     "nombre": "REM: crecimiento real esperado del PIB (variación del promedio anual), mediana del relevamiento más reciente",
     "unidad": "% respecto del promedio del año anterior", "fuente_id": f"histórico del REM, variable '{VARIABLE_PIB}', referencia 'var. % prom. anual'", **_COMUN},
]
AUXILIARES = {"rem_ipc_mensual.csv": ["fecha_pronostico"], "rem_pib_anual.csv": ["fecha_pronostico"]}
FORMATO = {"rem_ipc_mensual.csv": "%.6f", "rem_pib_anual.csv": "%.6f"}


def ultimo_pronostico(largo: pd.DataFrame, variable: str, referencia: str, normalizar) -> pd.DataFrame:
    """Para cada período, la mediana del relevamiento más reciente que lo pronostica. El histórico trae el
    período con tipos mezclados según el relevamiento (fecha, texto "2026" o número 2026): `normalizar`
    lo lleva a una sola clave antes de agrupar."""
    filas = largo[(largo["variable"] == variable) & (largo["referencia"] == referencia)].copy()
    filas["periodo"] = filas["periodo"].map(normalizar)
    filas = filas.sort_values("fecha_pronostico").groupby("periodo", as_index=False).last()
    return filas[["periodo", "mediana", "fecha_pronostico"]]


def leer_tablas_del_mes(ruta) -> dict:
    """De las tablas del informe mensual: las medianas de inflación mensual (por mes) y de crecimiento
    del PIB (promedio anual, por año), de la hoja "Cuadros de resultados"."""
    hoja = pd.read_excel(leer_bytes(ruta), sheet_name="Cuadros de resultados", header=None)
    hoja = hoja.dropna(axis=1, how="all")  # la primera columna de la hoja está vacía
    hoja.columns = range(hoja.shape[1])
    resultado, seccion = {"ipc": {}, "pib": {}}, None
    for fila in hoja.itertuples(index=False):
        primera, referencia = fila[0], fila[1]
        es_titulo = isinstance(primera, str) and primera.strip() and not re.fullmatch(r"\d{4}", primera.strip()) \
            and not primera.startswith(("Período", "Trim.", "Fuente")) and pd.isna(referencia)
        if es_titulo:  # cada cuadro empieza con el nombre de la variable en la primera columna
            seccion = ("ipc" if primera.startswith("Precios minoristas (IPC nivel general")
                       else "pib" if primera.startswith("PIB a precios constantes") else None)
            continue
        if seccion == "ipc" and referencia == "var. % mensual":
            resultado["ipc"][pd.Timestamp(primera).replace(day=1)] = float(fila[2])
        elif seccion == "pib" and referencia == "var. % prom. anual":
            resultado["pib"][int(str(primera).strip())] = float(fila[2])
    return resultado


def armar() -> dict:
    ruta, registro = bcra.descargar(bcra.URL_REM_HISTORICO)
    largo = bcra.leer_rem(ruta)
    ipc = ultimo_pronostico(largo, VARIABLE_IPC, "var. % mensual", lambda p: pd.Timestamp(p).replace(day=1))
    ipc = ipc.set_index("periodo").rename(columns={"mediana": "rem_ipc_var_mensual_mediana_pct"})
    ipc.index.name = "fecha"
    pib = ultimo_pronostico(largo, VARIABLE_PIB, "var. % prom. anual", lambda p: int(str(p).strip()[:4]))
    pib = pib.set_index("periodo").rename(columns={"mediana": "rem_pib_var_prom_anual_mediana_pct"})
    pib.index.name = "anio"
    ultimo = largo["fecha_pronostico"].max()

    pagina = descargar_condicional(PAGINA_REM, "bcra", "pagina_rem.html")
    html = leer_bytes(pagina["version"]).read().decode("utf-8", errors="replace")
    enlaces = sorted(set(re.findall(r"relevamiento-expectativas-mercado-tablas-(\d{4}-\d{2})\.xlsx", html)))
    filas, registros = [], [registro, pagina]
    if enlaces:
        mes = enlaces[-1]
        ruta_tablas, registro_tablas = bcra.descargar(f"{bcra.URL_ARCHIVOS}informes/relevamiento-expectativas-mercado-tablas-{mes}.xlsx")
        registros.append(registro_tablas)
        tablas = leer_tablas_del_mes(ruta_tablas)
        del_ultimo = largo[largo["fecha_pronostico"] == ultimo]
        for periodo, valor in tablas["ipc"].items():
            historico = del_ultimo[(del_ultimo["variable"] == VARIABLE_IPC) & (del_ultimo["referencia"] == "var. % mensual")
                                   & (pd.to_datetime(del_ultimo["periodo"], errors="coerce") == periodo)]["mediana"]
            filas.append({"tablas_del_mes": mes, "serie": "ipc_mensual", "periodo": f"{periodo:%Y-%m}", "tablas": valor,
                          "historico": historico.iloc[0] if len(historico) else None})
        for anio, valor in tablas["pib"].items():
            historico = del_ultimo[(del_ultimo["variable"] == VARIABLE_PIB) & (del_ultimo["referencia"] == "var. % prom. anual")
                                   & (del_ultimo["periodo"].astype(str).str[:4] == str(anio))]["mediana"]
            filas.append({"tablas_del_mes": mes, "serie": "pib_prom_anual", "periodo": str(anio), "tablas": valor,
                          "historico": historico.iloc[0] if len(historico) else None})
    validacion = pd.DataFrame(filas)
    if len(validacion):
        validacion["diferencia"] = validacion["historico"] - validacion["tablas"]
    bien = len(validacion) > 0 and validacion["historico"].notna().all() and (validacion["diferencia"].abs() < 1e-6).all()
    controles = pd.DataFrame([
        {"control": "Último relevamiento del histórico = tablas del informe del mes (medianas de inflación mensual y de crecimiento anual)",
         "estado": "OK" if bien else "REVISAR",
         "detalle": f"relevamiento del {ultimo:%d/%m/%Y}; {len(validacion)} valores comparados" if len(validacion) else "no se encontraron las tablas del mes"},
        {"control": "Hay pronóstico de inflación para los meses que siguen al último relevamiento", "estado": "OK" if ipc.index.max() > ultimo else "REVISAR",
         "detalle": f"último mes pronosticado: {ipc.index.max():%m/%Y}"},
    ])
    return {"series": {"rem_ipc_mensual.csv": ipc, "rem_pib_anual.csv": pib}, "controles": controles,
            "validacion": {"rem_vs_tablas_del_mes.csv": (validacion, {"index": False})}, "registros": registros}
