"""
Bloque 2, energía: serie "mixta" de producción de gas de la SE (control).

Qué hace (Paso 3d; decisión 8 del 01/12/2026: control, no reemplaza la serie de la base):
    - La SE publica, además de la serie oficial agregada del Capítulo IV (la de la base, sección 3), una
      serie "Producción gas sesco + Tight y Shale capítulo IV": el gas convencional de SESCO más el shale
      y el tight del Capítulo IV, por yacimiento. Este armador la suma por mes y la pasa a millones de m3
      por día (miles de m3 del mes / días / 1.000), total y por concepto.
    - Las cifras de gas de los comunicados de julio y septiembre de 2026 coinciden con esta serie y no
      con la del Capítulo IV (Paso 3d-1). La validación lo documenta mes por mes.
    - Controles: meses sin faltantes; diferencia del total contra la serie oficial del Capítulo IV de la
      base (evidencia, no se ajusta nada).

Fuente: SE, dataset 590d1284-fd6d-4686-afd8-b3da5d90a6e9, recurso 931cfb07-37b7-414a-ae8b-528dff6f9f14
    (portal datos.energia.gob.ar, licencia CC-BY-4.0 según el portal).
Genera (lo escribe actualizar.py): datos/series/energia/produccion_gas_mixta_mensual.csv y
    datos/validacion/energia/produccion_gas_mixta_vs_difundido.csv.
"""

from __future__ import annotations

import pandas as pd

from comun.catalogo import leer_serie
from lectores import secretaria_energia as se

CONCEPTOS = {"Producción convencional": "gas_mixta_convencional_sesco_mm3_d", "Shale gas": "gas_mixta_shale_mm3_d",
             "Tight gas": "gas_mixta_tight_mm3_d"}
# Cifras de gas difundidas (MMm3/d), con su fuente (las mismas de produccion_vs_primera_difusion.csv).
DIFUNDIDO = [
    ("2026-05-01", 156.6, "Conferencia de prensa del vocero presidencial, 30/06/2026 (transcripción oficial): "
                          "https://www.casarosada.gob.ar/informacion/conferencias/51305-conferencia-de-prensa-del-vocero-presidencial-adrian-ravier-desde-casa-rosada-30-06-2026"),
    ("2026-07-01", 158.8, "Comunicado oficial, Ministerio de Economía - Energía, 24/08/2026: "
                          "https://www.argentina.gob.ar/noticias/la-produccion-de-petroleo-registro-otro-mes-de-crecimiento-en-julio"),
    ("2026-09-01", 143.1, "Sin comunicado oficial encontrado; prensa del 21/10/2026 que lo atribuye al Gobierno (Infobae): "
                          "https://www.infobae.com/economia/2026/10/21/la-argentina-logro-otro-record-historico-de-produccion-de-petroleo-y-se-acerca-al-millon-de-barriles-diarios/"),
]
_COMUN = {"archivo": "produccion_gas_mixta_mensual.csv", "frecuencia": "mensual", "unidad": "millones de m3 por día (promedio del mes)",
          "tipo": "nivel", "precios": "no aplica", "ajuste_estacional": "original", "uso": "control", "organismo": "Secretaría de Energía",
          "rotulo": "oficial", "fuente_id": "dataset 590d1284-fd6d-4686-afd8-b3da5d90a6e9, recurso 931cfb07-37b7-414a-ae8b-528dff6f9f14",
          "fuente_url": "http://datos.energia.gob.ar/dataset/590d1284-fd6d-4686-afd8-b3da5d90a6e9", "lector": "lectores/secretaria_energia.py",
          "criterio": "§3: la base usa la serie agregada del Capítulo IV; esta serie mixta (SESCO + Capítulo IV) es solo control (decisión 8 del 01/12/2026)",
          "estimados": "no", "tiene_revisiones": "sí: la SE revisa los meses recientes", "discontinuada": "no", "con_reservas": "no",
          "informe_validacion": "datos/validacion/energia/produccion_gas_mixta_vs_difundido.csv"}
SERIES = [{**_COMUN, "columna": "gas_mixta_total_mm3_d", "nombre": "Gas natural, serie mixta de la SE (SESCO convencional + Capítulo IV shale y tight), total"}] + [
    {**_COMUN, "columna": col, "nombre": f"Gas natural, serie mixta de la SE: {concepto.lower()}"} for concepto, col in CONCEPTOS.items()]
AUXILIARES = {"produccion_gas_mixta_mensual.csv": ["dias_del_mes"]}
DEPENDE_DE = ["energia.produccion_petroleo_gas_mensual.gas_total_mm3_d"]
FORMATO = {"produccion_gas_mixta_mensual.csv": "%.6f"}


def armar() -> dict:
    mensual, registro = se.descargar_gas_mixta()
    faltan = [c for c in CONCEPTOS if c not in mensual.columns]
    if faltan:
        raise ValueError(f"La serie mixta de gas no trae los conceptos {faltan}")
    dias = pd.Series(mensual.index.days_in_month, index=mensual.index)
    tabla = pd.DataFrame({col: mensual[concepto] / dias / 1000 for concepto, col in CONCEPTOS.items()})
    tabla.insert(0, "gas_mixta_total_mm3_d", tabla.sum(axis=1))
    tabla.insert(0, "dias_del_mes", dias)
    tabla.index.name = "fecha"

    capitulo_iv = leer_serie("energia", "produccion_petroleo_gas_mensual.csv")["gas_total_mm3_d"]
    filas = []
    for mes, valor, fuente in DIFUNDIDO:
        fecha = pd.Timestamp(mes)
        filas.append({"mes": mes[:7], "difundido_mm3_d": valor, "fuente_difundido": fuente,
                      "serie_mixta_mm3_d": tabla["gas_mixta_total_mm3_d"].get(fecha), "capitulo_iv_base_mm3_d": capitulo_iv.get(fecha)})
    validacion = pd.DataFrame(filas)
    validacion["coincide_mixta_al_decimal"] = (validacion["serie_mixta_mm3_d"].round(1) == validacion["difundido_mm3_d"])
    validacion["coincide_capitulo_iv_al_decimal"] = (validacion["capitulo_iv_base_mm3_d"].round(1) == validacion["difundido_mm3_d"])

    comparacion = (tabla["gas_mixta_total_mm3_d"] / capitulo_iv.reindex(tabla.index) - 1) * 100
    esperado = pd.date_range(tabla.index.min(), tabla.index.max(), freq="MS")
    controles = pd.DataFrame([
        {"control": "Meses sin faltantes ni repetidos", "estado": "OK" if esperado.equals(tabla.index) else "REVISAR",
         "detalle": f"{tabla.index.min():%m/%Y} a {tabla.index.max():%m/%Y}"},
        {"control": "Serie mixta contra la serie oficial del Capítulo IV de la base (gas total)", "estado": "EVIDENCIA",
         "detalle": f"2026: de {comparacion.loc['2026'].min():+.2f}% a {comparacion.loc['2026'].max():+.2f}%; "
                    f"máxima diferencia desde 2009: {comparacion.loc['2009':].abs().max():.2f}%"},
        {"control": "Cifras difundidas que coinciden al decimal con la serie mixta (y con el Capítulo IV)", "estado": "EVIDENCIA",
         "detalle": "; ".join(f"{f.mes}: mixta {f.serie_mixta_mm3_d:.3f}, Cap. IV {f.capitulo_iv_base_mm3_d:.3f}, difundido {f.difundido_mm3_d}"
                              for f in validacion.itertuples())},
    ])
    return {"series": {"produccion_gas_mixta_mensual.csv": tabla}, "controles": controles,
            "validacion": {"produccion_gas_mixta_vs_difundido.csv": (validacion, {"index": False, "float_format": "%.4f"})},
            "registros": [registro]}
