"""
Bloque 1, sector externo: cocientes en % del PIB, versión de control con el tipo de cambio A 3500.

Qué hace (Paso 3d; criterios, sección 22.2; decisión 3 del 01/12/2026):
    - La fuente principal del PIB en dólares es la del Ministerio de Economía (base de "Información
      Económica", al tipo de cambio mayorista del BCRA): se relevó en el Paso 3d-2 y se carga con el ok
      de Agustín. Este armador es el CONTROL (uso = control): nuestra conversión trimestre por trimestre.
    - PIB en dólares del trimestre = (PIB nominal anualizado / 4) / TCNPM promedio de los tres meses del
      trimestre. Solo trimestres con los tres meses de tipo de cambio (no se proyecta el tipo de cambio).
    - Cuenta corriente en % del PIB: del trimestre, de los últimos 4 trimestres y anual (suma de la cuenta
      corriente / suma del PIB en dólares del mismo período).
    - Saldo energético (CyE - CyL) en % del PIB, años completos desde 2004.
    - Advertencia (sección 22.2): en los períodos de cepo (sección 11) el PIB en dólares al tipo de cambio
      oficial queda sobrevaluado y el cociente, subestimado.
    - Validación: contra los cocientes de la cuenta corriente que publica Cancillería (2T 2026: 1,1%;
      1T 2026: -1,0%; 2025: -1,1%; valores informados por Agustín el 01/12/2026), con la cuenta corriente
      vigente y con la de la publicación del INDEC en la que salió cada período (cin_IV_2025.xls,
      cin_I_2026.xls y cin_II_2026.xls), para separar las revisiones del INDEC del método.

Fuentes: datos/series/actividad/pib_nominal_trimestral.csv, datos/series/sector_externo/tipo_cambio_a3500_mensual.csv,
    balanza_pagos_trimestral.csv y datos/series/energia/balanza_energetica_anual.csv (no baja nada).
Genera (lo escribe actualizar.py): datos/series/sector_externo/cocientes_pib_{trimestral,anual}.csv y
    datos/validacion/sector_externo/cocientes_pib_vs_cancilleria.csv.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from comun.catalogo import leer_serie
from lectores import indec, indec_cuentas

CANCILLERIA = [("2026T2", "trimestre", 1.1), ("2026T1", "trimestre", -1.0), ("2025", "año", -1.1)]
# Excel de cuentas internacionales del INDEC en el que salió cada período por primera vez (siguen en el sitio).
PRIMERA_PUBLICACION = {"2026T2": indec.URL_CUADROS + "cin_II_2026.xls", "2026T1": indec.URL_CUADROS + "cin_I_2026.xls",
                       "2025": indec.URL_CUADROS + "cin_IV_2025.xls"}
TOLERANCIA_PP = 0.05  # Cancillería publica un decimal
_COMUN = {"ajuste_estacional": "original", "uso": "control", "organismo": "INDEC y BCRA (cálculo propio)", "rotulo": "estimación propia",
          "fuente_url": "https://www.indec.gob.ar/Nivel4/Tema/3/35/45", "lector": "lectores/indec_cuentas.py y lectores/bcra.py",
          "criterio": "§22.2: % del PIB con el PIB nominal en dólares al A 3500, trimestre por trimestre (control; la fuente principal es la del "
                      "Ministerio de Economía, decisión 3 del 01/12/2026). Con cepo, el cociente queda subestimado",
          "estimados": "sí, si el PIB del trimestre es estimado (§24.2; ver la columna fuente del PIB)", "tiene_revisiones": "sí: las de sus insumos",
          "discontinuada": "no", "con_reservas": "no", "informe_validacion": "datos/validacion/sector_externo/cocientes_pib_vs_cancilleria.csv"}
SERIES = [
    {"archivo": "cocientes_pib_trimestral.csv", "columna": "pib_usd_trimestre_control_musd", "frecuencia": "trimestral", "tipo": "nivel", "precios": "corrientes",
     "nombre": "PIB del trimestre en dólares al A 3500 (control)", "unidad": "millones de USD corrientes (PIB del trimestre, sin anualizar)",
     "fuente_id": "pib_nominal_trimestral.csv / 4 / promedio trimestral de tipo_cambio_a3500_mensual.csv", **_COMUN},
    {"archivo": "cocientes_pib_trimestral.csv", "columna": "cuenta_corriente_pct_pib_trimestre_control", "frecuencia": "trimestral", "tipo": "tasa",
     "precios": "no aplica", "nombre": "Cuenta corriente en % del PIB, trimestre (control A 3500)", "unidad": "% del PIB del trimestre",
     "fuente_id": "balanza_pagos_trimestral.csv y pib_usd_trimestre_control_musd", **_COMUN},
    {"archivo": "cocientes_pib_trimestral.csv", "columna": "cuenta_corriente_pct_pib_4_trimestres_control", "frecuencia": "trimestral", "tipo": "tasa",
     "precios": "no aplica", "nombre": "Cuenta corriente en % del PIB, últimos 4 trimestres (control A 3500)", "unidad": "% del PIB de los últimos 4 trimestres",
     "fuente_id": "balanza_pagos_trimestral.csv y pib_usd_trimestre_control_musd", **_COMUN},
    {"archivo": "cocientes_pib_anual.csv", "columna": "pib_usd_anual_control_musd", "frecuencia": "anual", "tipo": "nivel", "precios": "corrientes",
     "nombre": "PIB anual en dólares al A 3500, suma de los 4 trimestres (control)", "unidad": "millones de USD corrientes",
     "fuente_id": "suma de pib_usd_trimestre_control_musd", **_COMUN},
    {"archivo": "cocientes_pib_anual.csv", "columna": "cuenta_corriente_pct_pib_control", "frecuencia": "anual", "tipo": "tasa", "precios": "no aplica",
     "nombre": "Cuenta corriente en % del PIB, anual (control A 3500)", "unidad": "% del PIB", "fuente_id": "balanza_pagos_anual.csv y pib_usd_anual_control_musd", **_COMUN},
    {"archivo": "cocientes_pib_anual.csv", "columna": "saldo_energetico_pct_pib_control", "frecuencia": "anual", "tipo": "tasa", "precios": "no aplica",
     "nombre": "Saldo energético (CyE - CyL) en % del PIB, anual (control A 3500)", "unidad": "% del PIB",
     "fuente_id": "balanza_energetica_anual.csv y pib_usd_anual_control_musd", **_COMUN},
]
AUXILIARES = {"cocientes_pib_trimestral.csv": ["fuente_pib"], "cocientes_pib_anual.csv": ["fuente_pib"]}
DEPENDE_DE = ["actividad.pib_nominal_trimestral.pib_nominal_mill_pesos", "sector_externo.tipo_cambio_a3500_mensual.tcnpm_pesos_por_usd",
              "sector_externo.balanza_pagos_trimestral.cuenta_corriente_musd", "sector_externo.balanza_pagos_anual.cuenta_corriente_musd",
              "energia.balanza_energetica_anual.saldo_cye_cyl_musd"]
FORMATO = {"cocientes_pib_trimestral.csv": "%.6f", "cocientes_pib_anual.csv": "%.6f"}


def armar() -> dict:
    pib = leer_serie("actividad", "pib_nominal_trimestral.csv")
    tc = leer_serie("sector_externo", "tipo_cambio_a3500_mensual.csv")["tcnpm_pesos_por_usd"]
    bp = leer_serie("sector_externo", "balanza_pagos_trimestral.csv")
    energia = leer_serie("energia", "balanza_energetica_anual.csv", indice_fecha=False)

    meses = tc.resample("QS").agg(["mean", "count"])
    tc_trimestral = meses.loc[meses["count"] == 3, "mean"]
    tabla = pd.DataFrame({"pib_usd_trimestre_control_musd": pib["pib_nominal_mill_pesos"] / 4 / tc_trimestral}).dropna()
    tabla["fuente_pib"] = pib["fuente"].reindex(tabla.index)
    cc = bp["cuenta_corriente_musd"].reindex(tabla.index)
    tabla["cuenta_corriente_pct_pib_trimestre_control"] = cc / tabla["pib_usd_trimestre_control_musd"] * 100
    tabla["cuenta_corriente_pct_pib_4_trimestres_control"] = (cc.rolling(4).sum() / tabla["pib_usd_trimestre_control_musd"].rolling(4).sum() * 100)
    tabla.index.name = "fecha"

    completos = tabla.groupby(tabla.index.year).filter(lambda g: len(g) == 4)
    anual = completos.groupby(completos.index.year).agg(pib_usd_anual_control_musd=("pib_usd_trimestre_control_musd", "sum"),
                                                       fuente_pib=("fuente_pib", lambda s: "INDEC" if (s == "INDEC").all() else "estimado"))
    cc_anual = bp["cuenta_corriente_musd"].groupby(bp.index.year).agg(["sum", "count"])
    anual["cuenta_corriente_pct_pib_control"] = (cc_anual.loc[cc_anual["count"] == 4, "sum"].reindex(anual.index) / anual["pib_usd_anual_control_musd"] * 100)
    anual["saldo_energetico_pct_pib_control"] = energia["saldo_cye_cyl_musd"].reindex(anual.index) / anual["pib_usd_anual_control_musd"] * 100
    anual.index.name = "anio"
    anual = anual[["pib_usd_anual_control_musd", "cuenta_corriente_pct_pib_control", "saldo_energetico_pct_pib_control", "fuente_pib"]]

    filas, registros = [], []
    for periodo, tipo, valor in CANCILLERIA:
        # La cuenta corriente de la publicación del INDEC en la que salió ese período por primera vez
        # (separa la revisión del INDEC del método).
        ruta, registro = indec.descargar_archivo(PRIMERA_PUBLICACION[periodo])
        registros.append(registro)
        primera = indec_cuentas.leer_balanza_pagos(ruta)
        if tipo == "trimestre":
            fecha = pd.Timestamp(int(periodo[:4]), 3 * int(periodo[-1]) - 2, 1)
            base = tabla["cuenta_corriente_pct_pib_trimestre_control"].get(fecha)
            cc_vigente, cc_primera = bp.loc[fecha, "cuenta_corriente_musd"], primera["resumen"].loc[fecha, "1. Cuenta corriente"]
            pib_usd = tabla.loc[fecha, "pib_usd_trimestre_control_musd"]
        else:
            base = anual["cuenta_corriente_pct_pib_control"].get(int(periodo))
            cc_vigente = cc_anual.loc[int(periodo), "sum"]
            cc_primera = primera["resumen_anual"].loc[int(periodo), "1. Cuenta corriente"]
            pib_usd = anual.loc[int(periodo), "pib_usd_anual_control_musd"]
        filas.append({"periodo": periodo, "cancilleria_pct": valor, "control_a3500_pct": base,
                      "diferencia_pp": None if base is None else base - valor,
                      "cc_vigente_musd": cc_vigente, "primera_publicacion": Path(PRIMERA_PUBLICACION[periodo]).name,
                      "cc_primera_publicacion_musd": cc_primera, "control_con_cc_primera_publicacion_pct": cc_primera / pib_usd * 100,
                      "diferencia_con_cc_primera_publicacion_pp": cc_primera / pib_usd * 100 - valor})
    validacion = pd.DataFrame(filas)
    bien = validacion["diferencia_pp"].notna().all() and (validacion["diferencia_pp"].abs() <= TOLERANCIA_PP).all()
    controles = pd.DataFrame([
        {"control": "Cuenta corriente en % del PIB (control A 3500) contra Cancillería (2T 2026, 1T 2026 y 2025; un decimal)",
         "estado": "OK" if bien else "DIFERENCIAS",
         "detalle": "; ".join(f"{f.periodo}: {f.control_a3500_pct:.2f} contra {f.cancilleria_pct} (con la cuenta corriente de la primera "
                              f"publicación, {f.cc_primera_publicacion_musd:.0f}: {f.control_con_cc_primera_publicacion_pct:.2f})"
                              for f in validacion.itertuples() if f.control_a3500_pct is not None)},
        {"control": "Trimestres con PIB en dólares (tres meses de tipo de cambio)", "estado": "EVIDENCIA",
         "detalle": f"{tabla.index.min():%Y}T1 a {tabla.index.max().year}T{(tabla.index.max().month + 2) // 3}; no se proyecta el tipo de cambio"},
    ])
    return {"series": {"cocientes_pib_trimestral.csv": tabla, "cocientes_pib_anual.csv": anual}, "controles": controles,
            "validacion": {"cocientes_pib_vs_cancilleria.csv": (validacion, {"index": False, "float_format": "%.4f"})}, "registros": registros}
