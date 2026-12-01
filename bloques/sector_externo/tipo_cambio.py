"""
Bloque 1, sector externo: tipo de cambio mayorista de referencia (Com. A 3500), promedio mensual.

Qué hace (Paso 3d, para los cocientes; criterios, secciones 7.2 y 22.2):
    - Serie mensual del tipo de cambio nominal promedio mensual (TCNPM) que publica el BCRA, en pesos
      por dólar, desde 03/2002. Columna auxiliar `metodologia`: desde el 02/01/2026 el A 3500 se calcula
      con operaciones ponderadas por volumen (Com. A 8359) y ya no por encuesta (quiebre documentado,
      sección 7.2; instructivo, Paso 6).
    - Controles: meses sin faltantes.
    - Validación: cada TCNPM publicado contra el promedio de los valores diarios del A 3500 publicados en
      el mismo archivo (tipo_cambio_tcnpm_vs_diarios.csv). La API de estadísticas del BCRA (variable 5)
      no informa el tamaño de la respuesta: por la regla 8 no se baja (Paso 3d-2, sección 5).

Fuentes: BCRA, https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/com3500.xls (reutilización citando al BCRA).
Genera (lo escribe actualizar.py): datos/series/sector_externo/tipo_cambio_a3500_mensual.csv y
    datos/validacion/sector_externo/tipo_cambio_*.csv.
"""

from __future__ import annotations

import pandas as pd

from lectores import bcra

INICIO_COM_A8359 = pd.Timestamp("2026-01-01")  # vigente desde el 02/01/2026
SERIES = [{"archivo": "tipo_cambio_a3500_mensual.csv", "columna": "tcnpm_pesos_por_usd", "frecuencia": "mensual",
           "nombre": "Tipo de cambio mayorista de referencia Com. A 3500, promedio mensual (TCNPM)",
           "unidad": "pesos por dólar", "tipo": "nivel", "precios": "corrientes", "ajuste_estacional": "original", "uso": "base",
           "organismo": "BCRA", "rotulo": "oficial", "fuente_id": "com3500.xls, hoja Serie de TCNPM",
           "fuente_url": "https://www.bcra.gob.ar/tipo-cambio-referencia-comunicacion-a-3500-tcnpm/", "lector": "lectores/bcra.py",
           "criterio": "§7.2 y §22.2: A 3500 promedio mensual para convertir el PIB a dólares; quiebre metodológico del 02/01/2026 (Com. A 8359)",
           "estimados": "no", "tiene_revisiones": "no", "discontinuada": "no", "con_reservas": "no",
           "informe_validacion": "datos/validacion/sector_externo/tipo_cambio_tcnpm_vs_diarios.csv"}]
AUXILIARES = {"tipo_cambio_a3500_mensual.csv": ["metodologia"]}
FORMATO = {"tipo_cambio_a3500_mensual.csv": "%.6f"}


def armar() -> dict:
    ruta, registro = bcra.descargar(bcra.URL_COM3500)
    tcnpm, diario = bcra.leer_tcnpm(ruta), bcra.leer_a3500_diario(ruta)
    tabla = tcnpm.rename("tcnpm_pesos_por_usd").to_frame()
    tabla["metodologia"] = ["operaciones ponderadas por volumen (Com. A 8359)" if f >= INICIO_COM_A8359 else "encuesta"
                            for f in tabla.index]
    promedio = diario.groupby(diario.index.to_period("M")).agg(["mean", "count"])
    promedio.index = promedio.index.to_timestamp()
    validacion = pd.DataFrame({"tcnpm_publicado": tcnpm, "promedio_diarios_publicados": promedio["mean"].reindex(tcnpm.index),
                               "dias": promedio["count"].reindex(tcnpm.index)})
    validacion["diferencia"] = validacion["tcnpm_publicado"] - validacion["promedio_diarios_publicados"]
    dif_promedio = validacion["diferencia"].abs().max()
    ultimo = tcnpm.index.max()
    esperado = pd.date_range(tcnpm.index.min(), tcnpm.index.max(), freq="MS")
    controles = pd.DataFrame([
        {"control": "Meses sin faltantes ni repetidos", "estado": "OK" if esperado.equals(tcnpm.index) else "REVISAR",
         "detalle": f"{tcnpm.index.min():%m/%Y} a {ultimo:%m/%Y}"},
        {"control": "TCNPM publicado = promedio de los valores diarios publicados del A 3500 (todos los meses)",
         "estado": "OK" if dif_promedio < 0.001 else "REVISAR",
         "detalle": f"máxima diferencia {dif_promedio:.6f} pesos (redondeo a 4 decimales); último mes {ultimo:%m/%Y}: {tcnpm.loc[ultimo]:.4f}"},
    ])
    return {"series": {"tipo_cambio_a3500_mensual.csv": tabla}, "controles": controles,
            "validacion": {"tipo_cambio_tcnpm_vs_diarios.csv": (validacion, {"float_format": "%.6f"})},
            "registros": [registro]}
