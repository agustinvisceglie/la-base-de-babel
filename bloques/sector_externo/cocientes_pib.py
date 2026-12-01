"""
Bloque 1, sector externo: cocientes en % del PIB (cuenta corriente y saldo energético).

Qué hace (Paso 3d; criterios, secciones 22.2 y 24.2; decisión 3 del 01/12/2026 al auditar el 3d-1 y
decisión 2 del 01/12/2026 al auditar el 3d-2):
    - Fuente principal del PIB en dólares: el Ministerio de Economía (Subsecretaría de Programación
      Macroeconómica, dataset 9 de datos.gob.ar; lectores/ministerio_economia.py). Es oficial y es el que
      usa Cancillería para sus cocientes.
        * Trimestral: el Ministerio publica el PIB anualizado (como el INDEC); el PIB del trimestre es
          ese valor / 4. Se verifica con dos controles: su PIB en pesos es el trimestral anualizado del
          INDEC, y su PIB en dólares es ese PIB en pesos dividido por su tipo de cambio.
        * Anual (decisión 2.a): el PIB anual del Ministerio, al tipo de cambio promedio del año (convención
          del FMI, el Banco Mundial y la CEPAL). La suma de sus trimestres queda como control.
        * Año en curso (decisión 2.b): no se calcula el cociente de 2026 completo (haría falta proyectar el
          tipo de cambio). Para 2026 va el de los últimos 4 trimestres publicados, en el archivo trimestral
          (columnas ..._4_trimestres; hoy, a 2T 2026). Vale también para el saldo energético.
    - Cocientes: cuenta corriente (INDEC, balanza de pagos) y saldo energético (CyE - CyL, ICA del INDEC),
      del trimestre, de los últimos 4 trimestres y del año: suma del flujo / suma del PIB en dólares del
      mismo período x 100.
    - Control con el tipo de cambio A 3500 (uso = control): PIB nominal del INDEC (con la regla de la
      sección 24.2 para los trimestres sin dato) / 4 / TCNPM promedio de los tres meses del trimestre;
      solo trimestres con los tres meses de tipo de cambio (no se proyecta el tipo de cambio).
    - Advertencia (sección 22.2): en los períodos de cepo (sección 11) el PIB en dólares al tipo de cambio
      oficial queda sobrevaluado y el cociente, subestimado.
    - Validación: contra los cocientes de la cuenta corriente que publica Cancillería (2T 2026: 1,1%;
      1T 2026: -1,0%; 2025: -1,1%; informados por Agustín el 01/12/2026), con la cuenta corriente vigente
      y con la de la publicación del INDEC en la que salió cada período (cin_IV_2025.xls, cin_I_2026.xls y
      cin_II_2026.xls), para separar las revisiones del INDEC del método.

Fuentes: Ministerio de Economía (lectores/ministerio_economia.py); datos/series/actividad/pib_trimestral.csv y
    pib_nominal_trimestral.csv, datos/series/sector_externo/tipo_cambio_a3500_mensual.csv,
    balanza_pagos_{trimestral,anual}.csv y datos/series/energia/balanza_energetica_{mensual,anual}.csv.
Genera (lo escribe actualizar.py): datos/series/sector_externo/cocientes_pib_{trimestral,anual}.csv y
    datos/validacion/sector_externo/cocientes_pib_*.csv.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from comun.catalogo import leer_serie
from lectores import indec, indec_cuentas, ministerio_economia

CANCILLERIA = [("2026T2", "trimestre", 1.1), ("2026T1", "trimestre", -1.0), ("2025", "año", -1.1)]
# Excel de cuentas internacionales del INDEC en el que salió cada período por primera vez (siguen en el sitio).
PRIMERA_PUBLICACION = {"2026T2": indec.URL_CUADROS + "cin_II_2026.xls", "2026T1": indec.URL_CUADROS + "cin_I_2026.xls",
                       "2025": indec.URL_CUADROS + "cin_IV_2025.xls"}
TOLERANCIA_PP = 0.05  # Cancillería publica un decimal
TOLERANCIA_RELATIVA = 1e-6

_MECON = {"ajuste_estacional": "original", "organismo": "Ministerio de Economía (PIB en dólares) e INDEC", "rotulo": "oficial",
          "fuente_url": ministerio_economia.URL_DATASET, "lector": "lectores/ministerio_economia.py y lectores/indec_cuentas.py",
          "estimados": "no", "tiene_revisiones": "sí: las de sus insumos", "discontinuada": "no", "con_reservas": "no",
          "informe_validacion": "datos/validacion/sector_externo/cocientes_pib_vs_cancilleria.csv"}
_CRITERIO = ("§22.2: % del PIB con el PIB en dólares del Ministerio de Economía (decisión del 01/12/2026). Con cepo, el cociente "
             "queda subestimado")
_CONTROL = {"ajuste_estacional": "original", "uso": "control", "organismo": "INDEC y BCRA (cálculo propio)", "rotulo": "estimación propia",
            "fuente_url": "https://www.indec.gob.ar/Nivel4/Tema/3/35/45", "lector": "lectores/indec_cuentas.py y lectores/bcra.py",
            "criterio": "§22.2: control del PIB en dólares, PIB nominal del INDEC al A 3500, trimestre por trimestre (la fuente principal es "
                        "el Ministerio de Economía). Con cepo, el cociente queda subestimado",
            "estimados": "sí, si el PIB del trimestre es estimado (§24.2; ver la columna fuente_pib)", "tiene_revisiones": "sí: las de sus insumos",
            "discontinuada": "no", "con_reservas": "no", "informe_validacion": "datos/validacion/sector_externo/cocientes_pib_vs_cancilleria.csv"}
_PCT = {"tipo": "tasa", "precios": "no aplica"}
TRIM, ANUAL = "cocientes_pib_trimestral.csv", "cocientes_pib_anual.csv"
SERIES = [
    # Trimestral: Ministerio de Economía (base)
    {"archivo": TRIM, "columna": "pib_usd_anualizado_mecon_musd", "frecuencia": "trimestral", "tipo": "nivel", "precios": "corrientes", "uso": "base",
     "nombre": "PIB en dólares del trimestre, anualizado (Ministerio de Economía)", "unidad": "millones de USD corrientes (anualizado: el PIB del trimestre es este valor / 4)",
     "fuente_id": "datos.gob.ar, catálogo sspm, distribución 9.2, columna pib_dolares_precios_corrientes",
     "criterio": "§22.2: PIB en dólares del Ministerio de Economía (decisión del 01/12/2026); publicado anualizado, como el INDEC", **_MECON},
    {"archivo": TRIM, "columna": "cuenta_corriente_pct_pib_trimestre", "frecuencia": "trimestral", "uso": "base", **_PCT,
     "nombre": "Cuenta corriente en % del PIB, trimestre", "unidad": "% del PIB del trimestre",
     "fuente_id": "balanza_pagos_trimestral.csv / (pib_usd_anualizado_mecon_musd / 4)", "criterio": _CRITERIO, **_MECON},
    {"archivo": TRIM, "columna": "cuenta_corriente_pct_pib_4_trimestres", "frecuencia": "trimestral", "uso": "base", **_PCT,
     "nombre": "Cuenta corriente en % del PIB, últimos 4 trimestres", "unidad": "% del PIB de los últimos 4 trimestres",
     "fuente_id": "suma de 4 trimestres de balanza_pagos_trimestral.csv / suma de 4 trimestres de pib_usd_anualizado_mecon_musd / 4",
     "criterio": _CRITERIO + ". Para el año en curso va este cociente, no el del año completo (decisión 2.b del 01/12/2026)", **_MECON},
    {"archivo": TRIM, "columna": "saldo_energetico_pct_pib_4_trimestres", "frecuencia": "trimestral", "uso": "base", **_PCT,
     "nombre": "Saldo energético (CyE - CyL) en % del PIB, últimos 4 trimestres", "unidad": "% del PIB de los últimos 4 trimestres",
     "fuente_id": "suma de 12 meses de balanza_energetica_mensual.csv / suma de 4 trimestres de pib_usd_anualizado_mecon_musd / 4",
     "criterio": _CRITERIO + ". Para el año en curso va este cociente, no el del año completo (decisión 2.b del 01/12/2026)", **_MECON},
    # Trimestral: control A 3500
    {"archivo": TRIM, "columna": "pib_usd_trimestre_control_musd", "frecuencia": "trimestral", "tipo": "nivel", "precios": "corrientes",
     "nombre": "PIB del trimestre en dólares al A 3500 (control)", "unidad": "millones de USD corrientes (PIB del trimestre, sin anualizar)",
     "fuente_id": "pib_nominal_trimestral.csv / 4 / promedio trimestral de tipo_cambio_a3500_mensual.csv", **_CONTROL},
    {"archivo": TRIM, "columna": "cuenta_corriente_pct_pib_trimestre_control", "frecuencia": "trimestral", **_PCT,
     "nombre": "Cuenta corriente en % del PIB, trimestre (control A 3500)", "unidad": "% del PIB del trimestre",
     "fuente_id": "balanza_pagos_trimestral.csv y pib_usd_trimestre_control_musd", **_CONTROL},
    {"archivo": TRIM, "columna": "cuenta_corriente_pct_pib_4_trimestres_control", "frecuencia": "trimestral", **_PCT,
     "nombre": "Cuenta corriente en % del PIB, últimos 4 trimestres (control A 3500)", "unidad": "% del PIB de los últimos 4 trimestres",
     "fuente_id": "balanza_pagos_trimestral.csv y pib_usd_trimestre_control_musd", **_CONTROL},
    {"archivo": TRIM, "columna": "saldo_energetico_pct_pib_4_trimestres_control", "frecuencia": "trimestral", **_PCT,
     "nombre": "Saldo energético (CyE - CyL) en % del PIB, últimos 4 trimestres (control A 3500)", "unidad": "% del PIB de los últimos 4 trimestres",
     "fuente_id": "balanza_energetica_mensual.csv y pib_usd_trimestre_control_musd", **_CONTROL},
    # Anual: Ministerio de Economía (base)
    {"archivo": ANUAL, "columna": "pib_usd_anual_mecon_musd", "frecuencia": "anual", "tipo": "nivel", "precios": "corrientes", "uso": "base",
     "nombre": "PIB anual en dólares, al tipo de cambio promedio del año (Ministerio de Economía)", "unidad": "millones de USD corrientes",
     "fuente_id": "datos.gob.ar, catálogo sspm, distribución 9.1, columna pib_dolares_precios_corrientes",
     "criterio": "§22.2: PIB anual del Ministerio de Economía, tipo de cambio promedio del año (decisión 2.a del 01/12/2026)", **_MECON},
    {"archivo": ANUAL, "columna": "cuenta_corriente_pct_pib", "frecuencia": "anual", "uso": "base", **_PCT,
     "nombre": "Cuenta corriente en % del PIB, anual", "unidad": "% del PIB",
     "fuente_id": "balanza_pagos_anual.csv / pib_usd_anual_mecon_musd", "criterio": _CRITERIO + " (decisión 2.a)", **_MECON},
    {"archivo": ANUAL, "columna": "saldo_energetico_pct_pib", "frecuencia": "anual", "uso": "base", **_PCT,
     "nombre": "Saldo energético (CyE - CyL) en % del PIB, anual", "unidad": "% del PIB",
     "fuente_id": "balanza_energetica_anual.csv / pib_usd_anual_mecon_musd", "criterio": _CRITERIO + " (decisión 2.a)", **_MECON},
    # Anual: controles (suma de los trimestres del Ministerio y A 3500)
    {"archivo": ANUAL, "columna": "pib_usd_suma_trimestres_mecon_musd", "frecuencia": "anual", "tipo": "nivel", "precios": "corrientes",
     "nombre": "PIB anual en dólares, suma de los 4 trimestres del Ministerio de Economía (control)", "unidad": "millones de USD corrientes",
     "fuente_id": "suma de pib_usd_anualizado_mecon_musd / 4", **{**_MECON, "uso": "control"},
     "criterio": "§22.2: control del cociente anual (decisión 2.a del 01/12/2026: la suma de los trimestres queda como control)"},
    {"archivo": ANUAL, "columna": "cuenta_corriente_pct_pib_suma_trimestres_control", "frecuencia": "anual", **_PCT,
     "nombre": "Cuenta corriente en % del PIB, anual, con la suma de los trimestres del Ministerio (control)", "unidad": "% del PIB",
     "fuente_id": "balanza_pagos_anual.csv / pib_usd_suma_trimestres_mecon_musd", **{**_MECON, "uso": "control"},
     "criterio": "§22.2: control del cociente anual (decisión 2.a del 01/12/2026)"},
    {"archivo": ANUAL, "columna": "saldo_energetico_pct_pib_suma_trimestres_control", "frecuencia": "anual", **_PCT,
     "nombre": "Saldo energético en % del PIB, anual, con la suma de los trimestres del Ministerio (control)", "unidad": "% del PIB",
     "fuente_id": "balanza_energetica_anual.csv / pib_usd_suma_trimestres_mecon_musd", **{**_MECON, "uso": "control"},
     "criterio": "§22.2: control del cociente anual (decisión 2.a del 01/12/2026)"},
    {"archivo": ANUAL, "columna": "pib_usd_anual_control_musd", "frecuencia": "anual", "tipo": "nivel", "precios": "corrientes",
     "nombre": "PIB anual en dólares al A 3500, suma de los 4 trimestres (control)", "unidad": "millones de USD corrientes",
     "fuente_id": "suma de pib_usd_trimestre_control_musd", **_CONTROL},
    {"archivo": ANUAL, "columna": "cuenta_corriente_pct_pib_control", "frecuencia": "anual", **_PCT,
     "nombre": "Cuenta corriente en % del PIB, anual (control A 3500)", "unidad": "% del PIB",
     "fuente_id": "balanza_pagos_anual.csv y pib_usd_anual_control_musd", **_CONTROL},
    {"archivo": ANUAL, "columna": "saldo_energetico_pct_pib_control", "frecuencia": "anual", **_PCT,
     "nombre": "Saldo energético (CyE - CyL) en % del PIB, anual (control A 3500)", "unidad": "% del PIB",
     "fuente_id": "balanza_energetica_anual.csv y pib_usd_anual_control_musd", **_CONTROL},
]
AUXILIARES = {TRIM: ["fuente_pib_control"], ANUAL: ["fuente_pib_control"]}
DEPENDE_DE = ["actividad.pib_trimestral.pib_corrientes_mill_pesos", "actividad.pib_nominal_trimestral.pib_nominal_mill_pesos",
              "sector_externo.tipo_cambio_a3500_mensual.tcnpm_pesos_por_usd",
              "sector_externo.balanza_pagos_trimestral.cuenta_corriente_musd", "sector_externo.balanza_pagos_anual.cuenta_corriente_musd",
              "energia.balanza_energetica_mensual.saldo_cye_cyl_musd", "energia.balanza_energetica_anual.saldo_cye_cyl_musd"]
FORMATO = {TRIM: "%.6f", ANUAL: "%.6f"}


def _suma_4(serie: pd.Series) -> pd.Series:
    """Suma de los últimos 4 trimestres, solo si los 4 tienen dato (índice trimestral completo)."""
    completa = serie.reindex(pd.date_range(serie.index.min(), serie.index.max(), freq="QS"))
    return completa.rolling(4, min_periods=4).sum()


def _trimestral_completo(mensual: pd.Series) -> pd.Series:
    agrupado = mensual.resample("QS").agg(["sum", "count"])
    return agrupado.loc[agrupado["count"] == 3, "sum"]


def _relativa(a: pd.Series, b: pd.Series) -> pd.Series:
    return (a / b - 1).dropna()


def armar() -> dict:
    registros_mecon = ministerio_economia.descargar_pib_usd()
    mecon_trim = ministerio_economia.leer_pib_usd(registros_mecon["trimestral"]["version"])
    mecon_anual = ministerio_economia.leer_pib_usd(registros_mecon["anual"]["version"])
    mecon_anual.index = mecon_anual.index.year
    pib_indec = leer_serie("actividad", "pib_trimestral.csv")
    pib_nominal = leer_serie("actividad", "pib_nominal_trimestral.csv")
    tc = leer_serie("sector_externo", "tipo_cambio_a3500_mensual.csv")["tcnpm_pesos_por_usd"]
    bp = leer_serie("sector_externo", "balanza_pagos_trimestral.csv")
    bp_anual = leer_serie("sector_externo", "balanza_pagos_anual.csv", indice_fecha=False)
    energia = leer_serie("energia", "balanza_energetica_mensual.csv")["saldo_cye_cyl_musd"]
    energia_anual = leer_serie("energia", "balanza_energetica_anual.csv", indice_fecha=False)["saldo_cye_cyl_musd"]

    # --- Trimestral -------------------------------------------------------------------------------------
    pib_q = mecon_trim["pib_dolares_precios_corrientes"] / 4  # PIB del trimestre (el Ministerio lo publica anualizado)
    cc = bp["cuenta_corriente_musd"]
    saldo_q = _trimestral_completo(energia)
    tc_meses = tc.resample("QS").agg(["mean", "count"])
    tc_trimestral = tc_meses.loc[tc_meses["count"] == 3, "mean"]
    pib_q_control = (pib_nominal["pib_nominal_mill_pesos"] / 4 / tc_trimestral).dropna()
    indice = pib_q.index.union(pib_q_control.index)
    trimestral = pd.DataFrame(index=pd.date_range(indice.min(), indice.max(), freq="QS"))
    trimestral["pib_usd_anualizado_mecon_musd"] = mecon_trim["pib_dolares_precios_corrientes"]
    trimestral["cuenta_corriente_pct_pib_trimestre"] = cc / pib_q * 100
    trimestral["cuenta_corriente_pct_pib_4_trimestres"] = _suma_4(cc) / _suma_4(pib_q) * 100
    trimestral["saldo_energetico_pct_pib_4_trimestres"] = _suma_4(saldo_q) / _suma_4(pib_q) * 100
    trimestral["pib_usd_trimestre_control_musd"] = pib_q_control
    trimestral["cuenta_corriente_pct_pib_trimestre_control"] = cc / pib_q_control * 100
    trimestral["cuenta_corriente_pct_pib_4_trimestres_control"] = _suma_4(cc) / _suma_4(pib_q_control) * 100
    trimestral["saldo_energetico_pct_pib_4_trimestres_control"] = _suma_4(saldo_q) / _suma_4(pib_q_control) * 100
    trimestral["fuente_pib_control"] = pib_nominal["fuente"].reindex(trimestral.index).where(trimestral["pib_usd_trimestre_control_musd"].notna())
    trimestral = trimestral.dropna(how="all", subset=[s["columna"] for s in SERIES if s["archivo"] == TRIM])
    trimestral.index.name = "fecha"

    # --- Anual ------------------------------------------------------------------------------------------
    cc_anual = bp_anual["cuenta_corriente_musd"]
    suma_trim = pib_q.groupby(pib_q.index.year).agg(["sum", "count"])
    suma_trim = suma_trim.loc[suma_trim["count"] == 4, "sum"]
    control_completo = pib_q_control.groupby(pib_q_control.index.year).agg(["sum", "count"])
    control_completo = control_completo[control_completo["count"] == 4]
    fuente_control = pib_nominal["fuente"].groupby(pib_nominal.index.year).agg(lambda s: "INDEC" if (s == "INDEC").all() else "estimado")
    anual = pd.DataFrame({"pib_usd_anual_mecon_musd": mecon_anual["pib_dolares_precios_corrientes"]})
    anual = anual.reindex(anual.index.union(control_completo.index))
    anual["cuenta_corriente_pct_pib"] = cc_anual.reindex(anual.index) / anual["pib_usd_anual_mecon_musd"] * 100
    anual["saldo_energetico_pct_pib"] = energia_anual.reindex(anual.index) / anual["pib_usd_anual_mecon_musd"] * 100
    anual["pib_usd_suma_trimestres_mecon_musd"] = suma_trim.reindex(anual.index)
    anual["cuenta_corriente_pct_pib_suma_trimestres_control"] = cc_anual.reindex(anual.index) / anual["pib_usd_suma_trimestres_mecon_musd"] * 100
    anual["saldo_energetico_pct_pib_suma_trimestres_control"] = energia_anual.reindex(anual.index) / anual["pib_usd_suma_trimestres_mecon_musd"] * 100
    anual["pib_usd_anual_control_musd"] = control_completo["sum"].reindex(anual.index)
    anual["cuenta_corriente_pct_pib_control"] = cc_anual.reindex(anual.index) / anual["pib_usd_anual_control_musd"] * 100
    anual["saldo_energetico_pct_pib_control"] = energia_anual.reindex(anual.index) / anual["pib_usd_anual_control_musd"] * 100
    anual["fuente_pib_control"] = fuente_control.reindex(anual.index).where(anual["pib_usd_anual_control_musd"].notna())
    anual.index.name = "anio"

    # --- Verificaciones del dato del Ministerio ------------------------------------------------------------
    indec_anualizado = pib_indec["pib_corrientes_mill_pesos"]
    indec_anual = indec_anualizado.groupby(indec_anualizado.index.year).agg(["mean", "count"])
    indec_anual = indec_anual.loc[indec_anual["count"] == 4, "mean"]
    tc_anual = tc.groupby(tc.index.year).agg(["mean", "count"])
    tc_anual = tc_anual.loc[tc_anual["count"] == 12, "mean"]
    verificacion = pd.concat([
        pd.DataFrame({"frecuencia": "trimestral", "periodo": [f"{f.year}T{(f.month + 2) // 3}" for f in mecon_trim.index],
                      "pib_pesos_mecon": mecon_trim["pib_precios_corrientes"].values,
                      "pib_pesos_indec": indec_anualizado.reindex(mecon_trim.index).values,
                      "tcn_mecon": mecon_trim["tcn_pesos_dolares"].values, "tcnpm_bcra_promedio": tc_trimestral.reindex(mecon_trim.index).values,
                      "pib_usd_mecon": mecon_trim["pib_dolares_precios_corrientes"].values}),
        pd.DataFrame({"frecuencia": "anual", "periodo": [str(a) for a in mecon_anual.index],
                      "pib_pesos_mecon": mecon_anual["pib_precios_corrientes"].values,
                      "pib_pesos_indec": indec_anual.reindex(mecon_anual.index).values,
                      "tcn_mecon": mecon_anual["tcn_pesos_dolares"].values, "tcnpm_bcra_promedio": tc_anual.reindex(mecon_anual.index).values,
                      "pib_usd_mecon": mecon_anual["pib_dolares_precios_corrientes"].values}),
    ], ignore_index=True)
    verificacion["dif_rel_pib_pesos_mecon_vs_indec"] = verificacion["pib_pesos_mecon"] / verificacion["pib_pesos_indec"] - 1
    verificacion["dif_rel_tcn_mecon_vs_tcnpm"] = verificacion["tcn_mecon"] / verificacion["tcnpm_bcra_promedio"] - 1
    verificacion["dif_rel_pib_usd_vs_pesos_sobre_tcn"] = verificacion["pib_usd_mecon"] / (verificacion["pib_pesos_mecon"] / verificacion["tcn_mecon"]) - 1

    def maxima(frecuencia, columna):
        valores = verificacion.loc[verificacion["frecuencia"] == frecuencia, ["periodo", columna]].dropna()
        fila = valores.loc[valores[columna].abs().idxmax()]
        return abs(fila[columna]), fila["periodo"], len(valores)

    controles = []
    for frecuencia, que in (("trimestral", "trimestral anualizado del INDEC (cuadro 8)"), ("anual", "promedio de los 4 trimestres anualizados del INDEC")):
        dif, periodo, n = maxima(frecuencia, "dif_rel_pib_pesos_mecon_vs_indec")
        controles.append({"control": f"PIB en pesos del Ministerio ({frecuencia}) = {que}", "estado": "OK" if dif < TOLERANCIA_RELATIVA else "DIFERENCIAS",
                          "detalle": f"{n} períodos; máxima diferencia relativa {dif:.2e} ({periodo})"
                                     + ("; confirma que el trimestral viene anualizado" if frecuencia == "trimestral" else "")})
        dif, periodo, n = maxima(frecuencia, "dif_rel_pib_usd_vs_pesos_sobre_tcn")
        controles.append({"control": f"PIB en dólares del Ministerio ({frecuencia}) = PIB en pesos / su tipo de cambio", "estado": "OK" if dif < TOLERANCIA_RELATIVA else "REVISAR",
                          "detalle": f"{n} períodos; máxima diferencia relativa {dif:.2e} ({periodo})"})
        dif, periodo, n = maxima(frecuencia, "dif_rel_tcn_mecon_vs_tcnpm")
        controles.append({"control": f"Tipo de cambio del Ministerio ({frecuencia}) contra el TCNPM del BCRA (A 3500, promedio de los meses)", "estado": "EVIDENCIA",
                          "detalle": f"{n} períodos; máxima diferencia relativa {dif:.2%} ({periodo}); el portal no describe el tipo de cambio que usa"})

    filas, registros = [], list(registros_mecon.values())
    for periodo, tipo, valor in CANCILLERIA:
        # La cuenta corriente de la publicación del INDEC en la que salió ese período por primera vez
        # (separa la revisión del INDEC del método).
        ruta, registro = indec.descargar_archivo(PRIMERA_PUBLICACION[periodo])
        registros.append(registro)
        primera = indec_cuentas.leer_balanza_pagos(ruta)
        if tipo == "trimestre":
            fecha = pd.Timestamp(int(periodo[:4]), 3 * int(periodo[-1]) - 2, 1)
            mecon, control = trimestral.loc[fecha, "cuenta_corriente_pct_pib_trimestre"], trimestral.loc[fecha, "cuenta_corriente_pct_pib_trimestre_control"]
            cc_vigente, cc_primera = cc[fecha], primera["resumen"].loc[fecha, "1. Cuenta corriente"]
            pib_usd = pib_q[fecha]
        else:
            anio = int(periodo)
            mecon, control = anual.loc[anio, "cuenta_corriente_pct_pib"], anual.loc[anio, "cuenta_corriente_pct_pib_control"]
            cc_vigente, cc_primera = cc_anual[anio], primera["resumen_anual"].loc[anio, "1. Cuenta corriente"]
            pib_usd = anual.loc[anio, "pib_usd_anual_mecon_musd"]
        filas.append({"periodo": periodo, "cancilleria_pct": valor, "mecon_pct": mecon, "diferencia_pp": mecon - valor,
                      "control_a3500_pct": control, "cc_vigente_musd": cc_vigente, "pib_usd_mecon_musd": pib_usd,
                      "primera_publicacion": Path(PRIMERA_PUBLICACION[periodo]).name, "cc_primera_publicacion_musd": cc_primera,
                      "mecon_con_cc_primera_publicacion_pct": cc_primera / pib_usd * 100,
                      "diferencia_con_cc_primera_publicacion_pp": cc_primera / pib_usd * 100 - valor})
    validacion = pd.DataFrame(filas)
    bien_vigente = (validacion["diferencia_pp"].abs() <= TOLERANCIA_PP).all()
    bien_primera = (validacion["diferencia_con_cc_primera_publicacion_pp"].abs() <= TOLERANCIA_PP).all()
    controles.append({"control": "Cuenta corriente en % del PIB (Ministerio de Economía, cuenta corriente vigente) contra Cancillería (2T 2026, 1T 2026 y 2025)",
                      "estado": "OK" if bien_vigente else "DIFERENCIAS",
                      "detalle": "; ".join(f"{f.periodo}: {f.mecon_pct:.3f} contra {f.cancilleria_pct}" for f in validacion.itertuples())})
    controles.append({"control": "Lo mismo con la cuenta corriente de la publicación del INDEC en la que salió cada período",
                      "estado": "OK" if bien_primera else "DIFERENCIAS",
                      "detalle": "; ".join(f"{f.periodo}: {f.mecon_con_cc_primera_publicacion_pct:.3f} ({f.primera_publicacion}, {f.cc_primera_publicacion_musd:.1f})"
                                           for f in validacion.itertuples())})
    anuales = anual.dropna(subset=["cuenta_corriente_pct_pib", "cuenta_corriente_pct_pib_suma_trimestres_control"])
    dif_suma = (anuales["cuenta_corriente_pct_pib"] - anuales["cuenta_corriente_pct_pib_suma_trimestres_control"]).abs()
    controles.append({"control": "Cociente anual: PIB anual del Ministerio contra la suma de sus trimestres (cuenta corriente)", "estado": "EVIDENCIA",
                      "detalle": f"máxima diferencia {dif_suma.max():.3f} p.p. ({dif_suma.idxmax()}); 2025: {anual.loc[2025, 'cuenta_corriente_pct_pib']:.3f} "
                                 f"contra {anual.loc[2025, 'cuenta_corriente_pct_pib_suma_trimestres_control']:.3f}"})
    comparables = trimestral.dropna(subset=["cuenta_corriente_pct_pib_trimestre", "cuenta_corriente_pct_pib_trimestre_control"])
    dif_control = (comparables["cuenta_corriente_pct_pib_trimestre"] - comparables["cuenta_corriente_pct_pib_trimestre_control"]).abs()
    controles.append({"control": "Cuenta corriente en % del PIB del trimestre: Ministerio contra control A 3500", "estado": "EVIDENCIA",
                      "detalle": f"{len(comparables)} trimestres; máxima diferencia {dif_control.max():.3f} p.p. ({dif_control.idxmax():%Y-%m})"})
    ultimo = trimestral["cuenta_corriente_pct_pib_4_trimestres"].dropna().index.max()
    controles.append({"control": "Año en curso: sin cociente del año completo (decisión 2.b); va el de los últimos 4 trimestres publicados", "estado": "EVIDENCIA",
                      "detalle": f"último: 4 trimestres a {ultimo.year}T{(ultimo.month + 2) // 3}; años completos del Ministerio hasta {int(mecon_anual.index.max())}"})
    return {"series": {TRIM: trimestral, ANUAL: anual}, "controles": pd.DataFrame(controles),
            "validacion": {"cocientes_pib_vs_cancilleria.csv": (validacion, {"index": False, "float_format": "%.4f"}),
                           "cocientes_pib_mecon_vs_indec_y_bcra.csv": (verificacion, {"index": False, "float_format": "%.6f"})},
            "registros": registros}
