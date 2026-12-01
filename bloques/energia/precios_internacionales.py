"""
Bloque 2, energía: precio internacional del petróleo (Brent spot FOB, EIA): diario, mensual y anual.

Qué hace (Paso 3d, como contexto de precios de la nota 1; criterios, sección 8.2; el resto de los
    precios internacionales va en el Paso 7):
    - Tres series de la EIA (RBRTE), en USD corrientes por barril, tal como las publica la EIA:
        * diaria, desde el 20/05/1987 (RBRTEd.xls);
        * mensual, desde 05/1987 (RBRTEm.xls);
        * anual, desde 1987 (RBRTEa.xls; solo años cerrados; 1987 empieza el 20/05). Es la serie anual
          oficial (decisión 2 del 01/12/2026, al auditar el 3d-3). El promedio de un período parcial del
          año (por ejemplo, enero a octubre) se calcula con los diarios, que es el mismo método: lo hace
          cada nota con la serie diaria.
      Control (uso = control): el promedio simple de los 12 meses de cada año.
      En dólares corrientes: deflactar es una decisión de cada nota (sección 9, con el CPI-U).
    - Controles: períodos sin faltantes ni repetidos; sin valores no positivos; el mensual es el promedio
      de los diarios (últimos 24 meses); el anual de la EIA es el promedio de sus diarios en los últimos 10
      años (bloqueante). En todos los años no lo es (DIFERENCIAS, verificado el 01/12/2026: 23 de 39 años no
      cierran, el último en 2014; en 1993-2007 el archivo diario tiene menos días con dato).

Fuente: EIA, https://www.eia.gov/dnav/pet/hist/RBRTEd.htm (RBRTEd.xls, RBRTEm.xls y RBRTEa.xls; dominio público).
Genera (lo escribe actualizar.py): datos/series/energia/precios_internacionales_{diario,mensual,anual}.csv y
    datos/validacion/energia/brent_*.csv.
"""

from __future__ import annotations

import pandas as pd

from lectores import eia

_COMUN = {"unidad": "USD corrientes por barril", "tipo": "nivel", "precios": "corrientes", "ajuste_estacional": "original",
          "organismo": "EIA (EE.UU.)", "rotulo": "oficial", "lector": "lectores/eia.py", "estimados": "no",
          "tiene_revisiones": "no", "discontinuada": "no", "con_reservas": "no"}
SERIES = [
    {"archivo": "precios_internacionales_diario.csv", "columna": "brent_usd_bbl", "frecuencia": "diaria", "uso": "base",
     "nombre": "Petróleo Brent, precio spot FOB (Europa), diario", "fuente_id": "RBRTE (RBRTEd.xls)",
     "fuente_url": "https://www.eia.gov/dnav/pet/hist/RBRTEd.htm",
     "criterio": "§8.2 Precios de energía: Brent spot FOB de la EIA. Los promedios de períodos parciales del año se calculan con los diarios "
                 "(el mismo método que el anual de la EIA; decisión del 01/12/2026)",
     "informe_validacion": "datos/validacion/energia/brent_anual_vs_diario_y_meses.csv", **_COMUN},
    {"archivo": "precios_internacionales_mensual.csv", "columna": "brent_usd_bbl", "frecuencia": "mensual", "uso": "base",
     "nombre": "Petróleo Brent, precio spot FOB (Europa), promedio mensual", "fuente_id": "RBRTE (RBRTEm.xls)",
     "fuente_url": "https://www.eia.gov/dnav/pet/hist/RBRTEm.htm", "criterio": "§8.2 Precios de energía: Brent spot FOB de la EIA, mensual",
     "informe_validacion": "datos/validacion/energia/brent_mensual_vs_diario.csv", **_COMUN},
    {"archivo": "precios_internacionales_anual.csv", "columna": "brent_usd_bbl", "frecuencia": "anual", "uso": "base",
     "nombre": "Petróleo Brent, precio spot FOB (Europa), promedio anual de la EIA", "fuente_id": "RBRTE (RBRTEa.xls)",
     "fuente_url": "https://www.eia.gov/dnav/pet/hist/RBRTEa.htm",
     "criterio": "§8.2 Precios de energía: Brent spot FOB, promedio anual oficial de la EIA (decisión del 01/12/2026). 1987 empieza el 20/05",
     "informe_validacion": "datos/validacion/energia/brent_anual_vs_diario_y_meses.csv", **_COMUN},
    {"archivo": "precios_internacionales_anual.csv", "columna": "brent_promedio_meses_usd_bbl", "frecuencia": "anual", "uso": "control",
     "nombre": "Petróleo Brent, promedio simple de los 12 meses (control)", "fuente_id": "RBRTE (RBRTEm.xls), promedio simple de los 12 meses",
     "fuente_url": "https://www.eia.gov/dnav/pet/hist/RBRTEm.htm",
     "criterio": "§8.2: control del promedio anual (decisión del 01/12/2026: el promedio simple de los meses queda como control)",
     "informe_validacion": "datos/validacion/energia/brent_anual_vs_diario_y_meses.csv", **_COMUN},
]
FORMATO = {"precios_internacionales_diario.csv": "%.4f", "precios_internacionales_mensual.csv": "%.4f",
           "precios_internacionales_anual.csv": "%.4f"}
TOLERANCIA_REDONDEO = 0.006  # la EIA publica 2 decimales
# Los promedios parciales del año (enero al mes de corte) se calculan con los diarios: se exige que, en los
# últimos 10 años cerrados, el anual oficial sea el promedio de los diarios. Antes no siempre lo es: verificado
# el 01/12/2026, no cierran 23 de 39 años (el último, 2014; en 1993-2007 el archivo diario tiene huecos).
ANIOS_VERIFICADOS = 10


def armar() -> dict:
    ruta_m, registro_m = eia.descargar(eia.BRENT_MENSUAL)
    ruta_d, registro_d = eia.descargar(eia.BRENT_DIARIO)
    ruta_a, registro_a = eia.descargar(eia.BRENT_ANUAL)
    mensual, diario = eia.leer_serie(ruta_m, "mensual"), eia.leer_serie(ruta_d, "diaria")
    anual_eia = eia.leer_serie(ruta_a, "anual")
    tabla = mensual.rename("brent_usd_bbl").to_frame()
    tabla.index.name = "fecha"
    tabla_diaria = diario.rename("brent_usd_bbl").to_frame()
    tabla_diaria.index.name = "fecha"

    meses_por_anio = tabla["brent_usd_bbl"].groupby(tabla.index.year).agg(["mean", "count"])
    anual = pd.DataFrame({"brent_usd_bbl": anual_eia.groupby(anual_eia.index.year).first()})
    anual["brent_promedio_meses_usd_bbl"] = meses_por_anio.loc[meses_por_anio["count"] == 12, "mean"].reindex(anual.index)
    anual.index.name = "anio"

    # Validación del anual: promedio de los diarios del año (mismo método) y promedio simple de los meses (control)
    diarios_por_anio = diario.groupby(diario.index.year).agg(["mean", "count"])
    validacion_anual = pd.DataFrame({"anual_eia": anual["brent_usd_bbl"], "promedio_diarios_eia": diarios_por_anio["mean"].reindex(anual.index),
                                     "dias_con_dato": diarios_por_anio["count"].reindex(anual.index),
                                     "promedio_simple_meses": anual["brent_promedio_meses_usd_bbl"]})
    validacion_anual["dif_anual_menos_diarios"] = validacion_anual["anual_eia"] - validacion_anual["promedio_diarios_eia"]
    validacion_anual["dif_anual_menos_meses"] = validacion_anual["anual_eia"] - validacion_anual["promedio_simple_meses"]
    dif_diarios = validacion_anual["dif_anual_menos_diarios"].abs()
    dif_meses = validacion_anual["dif_anual_menos_meses"].abs().dropna()

    promedio = diario.groupby(diario.index.to_period("M")).mean()
    promedio.index = promedio.index.to_timestamp()
    ultimos = tabla.index[-24:]
    validacion = pd.DataFrame({"mensual_eia": tabla.loc[ultimos, "brent_usd_bbl"], "promedio_diario_eia": promedio.reindex(ultimos)})
    validacion["diferencia"] = validacion["mensual_eia"] - validacion["promedio_diario_eia"]
    esperado = pd.date_range(tabla.index.min(), tabla.index.max(), freq="MS")
    anios_esperados = pd.RangeIndex(anual.index.min(), anual.index.max() + 1)
    controles = pd.DataFrame([
        {"control": "Mensual: meses sin faltantes ni repetidos", "estado": "OK" if esperado.equals(tabla.index) else "REVISAR",
         "detalle": f"{tabla.index.min():%m/%Y} a {tabla.index.max():%m/%Y}"},
        {"control": "Anual: años sin faltantes ni repetidos", "estado": "OK" if list(anual.index) == list(anios_esperados) else "REVISAR",
         "detalle": f"{anual.index.min()} a {anual.index.max()} (solo años cerrados)"},
        {"control": "Diaria, mensual y anual: sin valores no positivos",
         "estado": "OK" if (diario > 0).all() and (tabla["brent_usd_bbl"] > 0).all() and (anual["brent_usd_bbl"] > 0).all() else "REVISAR",
         "detalle": f"diaria: {diario.index.min():%d/%m/%Y} a {diario.index.max():%d/%m/%Y}, {len(diario)} días"},
        {"control": "Últimos 24 meses: mensual = promedio de los diarios de la EIA (redondeo a 2 decimales)",
         "estado": "OK" if validacion["diferencia"].abs().max() <= TOLERANCIA_REDONDEO else "REVISAR",
         "detalle": f"máxima diferencia {validacion['diferencia'].abs().max():.4f} USD"},
        {"control": "Anual de la EIA = promedio de los diarios del año, todos los años",
         "estado": "OK" if dif_diarios.max() <= TOLERANCIA_REDONDEO else "DIFERENCIAS",
         "detalle": f"{(dif_diarios > TOLERANCIA_REDONDEO).sum()} de {len(dif_diarios)} años no cierran; máxima diferencia {dif_diarios.max():.4f} USD "
                    f"({dif_diarios.idxmax()}); último año que no cierra: {dif_diarios[dif_diarios > TOLERANCIA_REDONDEO].index.max()}. "
                    "En 1993-2007 el archivo diario tiene menos días con dato (columna dias_con_dato): el anual oficial no coincide con el promedio de ese archivo"},
        {"control": f"Anual de la EIA = promedio de los diarios, últimos {ANIOS_VERIFICADOS} años (el método de los períodos parciales que usan las notas)",
         "estado": "OK" if dif_diarios.iloc[-ANIOS_VERIFICADOS:].max() <= TOLERANCIA_REDONDEO else "REVISAR",
         "detalle": f"{dif_diarios.index[-ANIOS_VERIFICADOS]} a {dif_diarios.index[-1]}: máxima diferencia {dif_diarios.iloc[-ANIOS_VERIFICADOS:].max():.4f} USD"},
        {"control": "Anual de la EIA contra el promedio simple de los 12 meses (control)", "estado": "EVIDENCIA",
         "detalle": f"{len(dif_meses)} años; máxima diferencia {dif_meses.max():.4f} USD ({dif_meses.idxmax()}); "
                    f"{anual.index.max()}: {anual['brent_usd_bbl'].iloc[-1]:.2f} contra {anual['brent_promedio_meses_usd_bbl'].iloc[-1]:.4f}"},
    ])
    return {"series": {"precios_internacionales_diario.csv": tabla_diaria, "precios_internacionales_mensual.csv": tabla,
                       "precios_internacionales_anual.csv": anual},
            "controles": controles,
            "validacion": {"brent_mensual_vs_diario.csv": (validacion, {"float_format": "%.4f"}),
                           "brent_anual_vs_diario_y_meses.csv": (validacion_anual, {"float_format": "%.4f"})},
            "registros": [registro_m, registro_d, registro_a]}
