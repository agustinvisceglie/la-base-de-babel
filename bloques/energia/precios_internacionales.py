"""
Bloque 2, energía: precio internacional del petróleo (Brent spot FOB, EIA), mensual.

Qué hace (Paso 3d, como contexto de precios de la nota 1; criterios, sección 8.2; el resto de los
    precios internacionales va en el Paso 7):
    - Serie mensual desde 05/1987, en USD por barril, tal como la publica la EIA (serie RBRTE). En
      dólares corrientes: deflactar es una decisión de cada nota (sección 9, con el CPI-U).
    - Controles: meses sin faltantes ni repetidos; sin valores no positivos.
    - Validación: los últimos 24 meses contra el promedio de los valores diarios que publica la misma
      EIA (RBRTEd), otra tabla de la misma fuente.

Fuente: EIA, https://www.eia.gov/dnav/pet/hist/RBRTEm.htm (RBRTEm.xls y RBRTEd.xls; dominio público).
Genera (lo escribe actualizar.py): datos/series/energia/precios_internacionales_mensual.csv y
    datos/validacion/energia/brent_mensual_vs_diario.csv.
"""

from __future__ import annotations

import pandas as pd

from lectores import eia

SERIES = [{"archivo": "precios_internacionales_mensual.csv", "columna": "brent_usd_bbl", "frecuencia": "mensual",
           "nombre": "Petróleo Brent, precio spot FOB (Europa), promedio mensual", "unidad": "USD corrientes por barril",
           "tipo": "nivel", "precios": "corrientes", "ajuste_estacional": "original", "uso": "base", "organismo": "EIA (EE.UU.)",
           "rotulo": "oficial", "fuente_id": "RBRTE (RBRTEm.xls)", "fuente_url": "https://www.eia.gov/dnav/pet/hist/RBRTEm.htm",
           "lector": "lectores/eia.py", "criterio": "§8.2 Precios de energía: Brent spot FOB de la EIA, mensual",
           "estimados": "no", "tiene_revisiones": "no", "discontinuada": "no", "con_reservas": "no",
           "informe_validacion": "datos/validacion/energia/brent_mensual_vs_diario.csv"}]
FORMATO = {"precios_internacionales_mensual.csv": "%.4f"}


def armar() -> dict:
    ruta_m, registro_m = eia.descargar(eia.BRENT_MENSUAL)
    ruta_d, registro_d = eia.descargar(eia.BRENT_DIARIO)
    mensual, diario = eia.leer_serie(ruta_m, mensual=True), eia.leer_serie(ruta_d, mensual=False)
    tabla = mensual.rename("brent_usd_bbl").to_frame()
    tabla.index.name = "fecha"

    promedio = diario.groupby(diario.index.to_period("M")).mean()
    promedio.index = promedio.index.to_timestamp()
    ultimos = tabla.index[-24:]
    validacion = pd.DataFrame({"mensual_eia": tabla.loc[ultimos, "brent_usd_bbl"], "promedio_diario_eia": promedio.reindex(ultimos)})
    validacion["diferencia"] = validacion["mensual_eia"] - validacion["promedio_diario_eia"]
    esperado = pd.date_range(tabla.index.min(), tabla.index.max(), freq="MS")
    controles = pd.DataFrame([
        {"control": "Meses sin faltantes ni repetidos", "estado": "OK" if esperado.equals(tabla.index) else "REVISAR",
         "detalle": f"{tabla.index.min():%m/%Y} a {tabla.index.max():%m/%Y}"},
        {"control": "Sin valores no positivos", "estado": "OK" if (tabla["brent_usd_bbl"] > 0).all() else "REVISAR", "detalle": ""},
        {"control": "Últimos 24 meses: mensual = promedio de los diarios de la EIA (redondeo a 2 decimales)",
         "estado": "OK" if validacion["diferencia"].abs().max() <= 0.006 else "REVISAR",
         "detalle": f"máxima diferencia {validacion['diferencia'].abs().max():.4f} USD"},
    ])
    return {"series": {"precios_internacionales_mensual.csv": tabla}, "controles": controles,
            "validacion": {"brent_mensual_vs_diario.csv": (validacion, {"float_format": "%.4f"})}, "registros": [registro_m, registro_d]}
