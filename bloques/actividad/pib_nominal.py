"""
Bloque 4, actividad: PIB nominal para los cocientes en % del PIB (regla de la sección 24.2).

Qué hace (Paso 3d; criterios, sección 24.2; decisión 4 del 01/12/2026; función común comun/pib_nominal.py):
    - PIB nominal trimestral (millones de pesos corrientes, anualizado): los trimestres publicados por el
      INDEC y, hasta el cuarto trimestre del año del último IPC, los estimados con la regla (trimestre
      transcurrido: EMAE x IPC; trimestre futuro: REM). Columna `fuente`: "INDEC" o "estimado: ...".
    - PIB nominal anual (promedio de los cuatro trimestres) y de los últimos 12 meses (promedio de los
      últimos cuatro trimestres), con la marca de estimado.
    - Validación (prueba hacia atrás): la regla del trimestre transcurrido aplicada a los últimos cuatro
      trimestres publicados, como si no tuvieran dato, contra lo que después publicó el INDEC.

Fuentes: datos/series/actividad/{pib_trimestral,emae_mensual}.csv, datos/series/precios/ipc_nacional_mensual.csv
    y datos/series/expectativas/rem_{ipc_mensual,pib_anual}.csv (no baja nada).
Genera (lo escribe actualizar.py): datos/series/actividad/pib_nominal_{trimestral,anual,12_meses}.csv y
    datos/validacion/actividad/pib_nominal_*.csv.
"""

from __future__ import annotations

import pandas as pd

from comun import pib_nominal
from comun.catalogo import leer_serie

_COMUN = {"unidad": "millones de pesos corrientes, anualizado", "tipo": "nivel", "precios": "corrientes", "ajuste_estacional": "original",
          "uso": "base", "organismo": "INDEC (estimado propio para los trimestres sin dato)", "rotulo": "oficial",
          "fuente_url": "https://www.indec.gob.ar/Nivel4/Tema/3/9/47", "lector": "lectores/indec_cuentas.py y lectores/bcra.py",
          "criterio": "§24.2 PIB nominal para los cocientes (decisión 4 del 01/12/2026: trimestres anualizados promediados; "
                      "4T despejado del promedio anual del REM; IPC encadenado con las medianas mensuales del REM)",
          "estimados": "sí: los trimestres sin dato del INDEC, marcados en la columna fuente (método propio, §24.2)",
          "tiene_revisiones": "sí: se recalcula cuando el INDEC publica", "discontinuada": "no", "con_reservas": "no",
          "informe_validacion": "datos/validacion/actividad/pib_nominal_prueba_hacia_atras.csv"}
SERIES = [
    {"archivo": "pib_nominal_trimestral.csv", "columna": "pib_nominal_mill_pesos", "frecuencia": "trimestral",
     "nombre": "PIB nominal trimestral (anualizado), publicado o estimado con la regla de la sección 24.2",
     "fuente_id": "pib_trimestral.csv (INDEC) y estimación §24.2", **_COMUN},
    {"archivo": "pib_nominal_anual.csv", "columna": "pib_nominal_mill_pesos", "frecuencia": "anual",
     "nombre": "PIB nominal anual (promedio de los 4 trimestres), publicado o estimado",
     "fuente_id": "pib_nominal_trimestral.csv", **{**_COMUN, "unidad": "millones de pesos corrientes"}},
    {"archivo": "pib_nominal_12_meses.csv", "columna": "pib_nominal_mill_pesos", "frecuencia": "trimestral",
     "nombre": "PIB nominal de los últimos 12 meses (promedio de los últimos 4 trimestres), publicado o estimado",
     "fuente_id": "pib_nominal_trimestral.csv", **{**_COMUN, "unidad": "millones de pesos corrientes"}},
]
AUXILIARES = {"pib_nominal_trimestral.csv": ["pib_real_mill_pesos_2004", "var_real_ia_pct", "var_ipc_ia_pct", "fuente"],
              "pib_nominal_anual.csv": ["fuente"], "pib_nominal_12_meses.csv": ["fuente"]}
DEPENDE_DE = ["actividad.pib_trimestral.pib_corrientes_mill_pesos", "actividad.pib_trimestral.pib_constantes_mill_pesos_2004",
              "actividad.emae_mensual.emae_original", "precios.ipc_nacional_mensual.ipc_indice",
              "expectativas.rem_ipc_mensual.rem_ipc_var_mensual_mediana_pct", "expectativas.rem_pib_anual.rem_pib_var_prom_anual_mediana_pct"]
FORMATO = {a: "%.6f" for a in ("pib_nominal_trimestral.csv", "pib_nominal_anual.csv", "pib_nominal_12_meses.csv")}


def armar() -> dict:
    pib = leer_serie("actividad", "pib_trimestral.csv").rename(columns={"pib_corrientes_mill_pesos": "pib_corrientes",
                                                                       "pib_constantes_mill_pesos_2004": "pib_constantes"})
    emae = leer_serie("actividad", "emae_mensual.csv")["emae_original"]
    ipc = leer_serie("precios", "ipc_nacional_mensual.csv")["ipc_indice"]
    rem_ipc = leer_serie("expectativas", "rem_ipc_mensual.csv")["rem_ipc_var_mensual_mediana_pct"]
    rem_pib = leer_serie("expectativas", "rem_pib_anual.csv", indice_fecha=False)["rem_pib_var_prom_anual_mediana_pct"]
    hasta = pd.Timestamp(ipc.index.max().year, 10, 1)  # hasta el cuarto trimestre del año del último IPC

    estimado = pib_nominal.estimar(pib, emae, ipc, rem_pib, rem_ipc, hasta)
    anual, doce = pib_nominal.anual_y_doce_meses(estimado)
    trimestral = estimado.rename(columns={"pib_corrientes": "pib_nominal_mill_pesos", "pib_constantes": "pib_real_mill_pesos_2004"})
    trimestral = trimestral[["pib_nominal_mill_pesos", "pib_real_mill_pesos_2004", "var_real_ia_pct", "var_ipc_ia_pct", "fuente"]]
    anual = anual.rename(columns={"pib_corrientes": "pib_nominal_mill_pesos"})
    doce = doce.rename(columns={"pib_corrientes": "pib_nominal_mill_pesos"})
    doce.index.name = "fecha"

    # Prueba hacia atrás: los últimos 4 trimestres publicados, estimados como "transcurridos" con lo que se sabía.
    filas = []
    for trimestre in pib.index[-4:]:
        recortado = pib.loc[:trimestre - pd.DateOffset(months=3)]
        prueba = pib_nominal.estimar(recortado, emae, ipc.loc[:trimestre + pd.DateOffset(months=2)], rem_pib, rem_ipc, trimestre)
        filas.append({"trimestre": f"{trimestre.year}T{(trimestre.month + 2) // 3}", "metodo": prueba.loc[trimestre, "fuente"],
                      "estimado": prueba.loc[trimestre, "pib_corrientes"], "publicado_indec": pib.loc[trimestre, "pib_corrientes"]})
    prueba = pd.DataFrame(filas)
    prueba["diferencia_pct"] = (prueba["estimado"] / prueba["publicado_indec"] - 1) * 100

    estimados = trimestral[trimestral["fuente"] != "INDEC"]
    controles = pd.DataFrame([
        {"control": "Trimestres estimados con la regla de la sección 24.2 (marcados en la columna fuente)", "estado": "EVIDENCIA",
         "detalle": "; ".join(f"{t.year}T{(t.month + 2) // 3}: real {f.var_real_ia_pct:+.2f}% e IPC {f.var_ipc_ia_pct:+.2f}% interanual ({f.fuente.split(' (')[0]})"
                              for t, f in estimados.iterrows()) or "ninguno"},
        {"control": "Prueba hacia atrás de la regla del trimestre transcurrido (últimos 4 trimestres publicados)", "estado": "EVIDENCIA",
         "detalle": "; ".join(f"{f.trimestre}: {f.diferencia_pct:+.2f}%" for f in prueba.itertuples())},
        {"control": "El año del último IPC tiene sus 4 trimestres (publicados o estimados)",
         "estado": "OK" if hasta in trimestral.index else "REVISAR", "detalle": f"hasta {hasta.year}T4"},
    ])
    return {"series": {"pib_nominal_trimestral.csv": trimestral, "pib_nominal_anual.csv": anual, "pib_nominal_12_meses.csv": doce},
            "controles": controles,
            "validacion": {"pib_nominal_prueba_hacia_atras.csv": (prueba, {"index": False, "float_format": "%.4f"})},
            "registros": []}
