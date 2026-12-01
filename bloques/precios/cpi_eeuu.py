"""
Bloque 3, precios: índice de precios al consumidor de EE.UU. (CPI-U), deflactor de las series en dólares.

Qué hace (Paso 3d; criterios, sección 9; instructivo, Paso 5, punto 4):
    - Serie mensual desde 01/2004 del CPI-U (BLS, serie CUUR0000SA0: nivel general, promedio de
      ciudades, sin desestacionalizar), base 1982-84 = 100, tal como la publica el BLS.
    - Octubre de 2025: el BLS no lo publicó (cierre del gobierno federal: "Data unavailable due to the
      2025 lapse in appropriations"). Se completa con la media geométrica de septiembre y noviembre de
      2025 (sección 9: método de la hoja "Approximating missing data" del BLS). Columna `fuente`: dice
      qué meses son del BLS y cuál es estimado. Ese mes es una excepción: el control "Meses sin dato del
      BLS completados" queda en REVISAR y frena el armado salvo que haya una excepción aprobada en
      datos/registros/excepciones.csv (mismo bloque, control y alcance 2025-10). La fila 1 la aprobó
      Agustín el 01/12/2026, al auditar el Paso 3d-2.
    - Validación: contra la serie CPIAUCNS que republica FRED (Banco de la Reserva Federal de St. Louis),
      mes por mes.

Fuentes: BLS, API pública (lectores/bls.py); FRED, solo como control (lectores/fred.py).
Genera (lo escribe actualizar.py): datos/series/precios/cpi_eeuu_mensual.csv y datos/validacion/precios/cpi_eeuu_*.csv.
"""

from __future__ import annotations

import math

import pandas as pd

from lectores import bls, fred

MES_FALTANTE = pd.Timestamp("2025-10-01")
CONTROL_COMPLETADO = "Meses sin dato del BLS completados (media geométrica de los meses vecinos, sección 9)"
SERIES = [{"archivo": "cpi_eeuu_mensual.csv", "columna": "cpi_u_indice", "frecuencia": "mensual",
           "nombre": "Índice de precios al consumidor de EE.UU. (CPI-U, nivel general, sin desestacionalizar)",
           "unidad": "índice, base 1982-84 = 100", "tipo": "índice", "precios": "no aplica", "ajuste_estacional": "original",
           "uso": "base", "organismo": "BLS (EE.UU.)", "rotulo": "oficial", "fuente_id": "CUUR0000SA0",
           "fuente_url": "https://api.bls.gov/publicAPI/v2/timeseries/data/CUUR0000SA0", "lector": "lectores/bls.py",
           "criterio": "§9 Deflactor de las series en dólares: CPI-U sin desestacionalizar; octubre de 2025 por media geométrica de septiembre y noviembre",
           "estimados": "sí: 10/2025 (media geométrica de 09/2025 y 11/2025; excepción en datos/registros/excepciones.csv)",
           "tiene_revisiones": "no (la serie sin desestacionalizar no se revisa)", "discontinuada": "no", "con_reservas": "no",
           "informe_validacion": "datos/validacion/precios/cpi_eeuu_vs_fred.csv"}]
AUXILIARES = {"cpi_eeuu_mensual.csv": ["fuente"]}
FORMATO = {"cpi_eeuu_mensual.csv": "%.6f"}


def completar(serie: pd.Series) -> tuple[pd.Series, pd.Series, list[dict]]:
    """Completa los meses sin dato con la media geométrica del mes anterior y el siguiente (si los dos
    tienen dato). Devuelve (serie completa, fuente de cada mes, detalle de cada mes completado)."""
    completa, fuente, detalle = serie.copy(), pd.Series("BLS", index=serie.index), []
    for mes in serie[serie.isna()].index:
        anterior, siguiente = mes - pd.DateOffset(months=1), mes + pd.DateOffset(months=1)
        if anterior in serie.index and siguiente in serie.index and pd.notna(serie[anterior]) and pd.notna(serie[siguiente]):
            completa[mes] = math.sqrt(serie[anterior] * serie[siguiente])
            fuente[mes] = f"estimado: media geométrica de {anterior:%m/%Y} y {siguiente:%m/%Y} (sección 9)"
            detalle.append({"mes": mes, "anterior": serie[anterior], "siguiente": serie[siguiente], "completado": completa[mes]})
    return completa, fuente, detalle


def armar() -> dict:
    registros = bls.descargar_cpi()
    leida = bls.leer_cpi(registros).loc["2004":]
    completa, fuente, completados = completar(leida["valor"])
    tabla = pd.DataFrame({"cpi_u_indice": completa, "fuente": fuente})
    tabla.index.name = "fecha"

    registro_fred = fred.descargar_serie("CPIAUCNS")
    control_fred = fred.leer_serie(registro_fred).reindex(tabla.index)
    comparacion = pd.DataFrame({"bls": leida["valor"], "fred": control_fred})
    comparacion["diferencia"] = comparacion["bls"] - comparacion["fred"]
    comparables = comparacion.dropna()

    sin_dato = leida[leida["valor"].isna()]
    esperado = pd.date_range(tabla.index.min(), tabla.index.max(), freq="MS")
    controles = [
        {"control": "Meses sin faltantes ni repetidos (después de completar)", "estado": "OK" if esperado.equals(tabla.index) and tabla["cpi_u_indice"].notna().all() else "REVISAR",
         "detalle": f"{tabla.index.min():%m/%Y} a {tabla.index.max():%m/%Y}"},
        {"control": "BLS contra FRED (CPIAUCNS), meses con dato en los dos", "estado": "OK" if comparables["diferencia"].abs().max() < 0.0005 else "REVISAR",
         "detalle": f"{len(comparables)} meses; máxima diferencia {comparables['diferencia'].abs().max():.4f}"},
    ]
    for fila in completados:
        controles.append({"control": CONTROL_COMPLETADO, "estado": "REVISAR", "alcance": f"{fila['mes']:%Y-%m}",
                          "detalle": f"{fila['mes']:%m/%Y} = raíz({fila['anterior']} x {fila['siguiente']}) = {fila['completado']:.6f}; "
                                     f"nota del BLS: {leida.loc[fila['mes'], 'nota_bls']}"})
    otros = [m for m in sin_dato.index if m not in [f["mes"] for f in completados]]
    if otros:
        controles.append({"control": "Meses sin dato del BLS que no se pueden completar", "estado": "REVISAR", "detalle": str(otros)})
    return {
        "series": {"cpi_eeuu_mensual.csv": tabla},
        "controles": pd.DataFrame(controles),
        "validacion": {"cpi_eeuu_vs_fred.csv": (comparacion, {"float_format": "%.4f"}),
                       "cpi_eeuu_meses_completados.csv": (pd.DataFrame(completados), {"index": False, "float_format": "%.6f"})},
        "registros": registros + [registro_fred],
    }
