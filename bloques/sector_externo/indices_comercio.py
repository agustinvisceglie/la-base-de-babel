"""
Bloque 1, sector externo: índices de precios y cantidades del comercio exterior (INDEC) de las
exportaciones de Combustibles y energía (CyE) y de las importaciones de Combustibles y lubricantes (CyL).

Qué hace (Paso 3d; criterios, sección 2; decisión 1 del 01/12/2026):
    - Serie mensual (base, desde 01/2004): índices de valor, precio y cantidad de CyE y de CyL, base
      2004 = 100. Precios de Paasche; cantidades = valor / precio (Laspeyres). La usa la descomposición
      precio-cantidad (bloques/energia/precio_cantidad.py, método B).
    - Serie trimestral (control, desde 2004): lo mismo, de los cuadros trimestrales (método C).
    - Controles: meses y trimestres sin faltantes ni repetidos; identidad valor = precio x cantidad / 100;
      y las variaciones interanuales del mes que publica el informe más reciente del ICA (cuadro de
      variaciones de precios y cantidades), que tienen que coincidir con las de la serie mensual.
    - Validación (datos/validacion/sector_externo/indices_vs_informes_ica.csv): para cada informe del
      ICA desde febrero de 2025, la variación interanual del mes publicada en el informe (primera
      publicación) contra la calculada hoy con la serie mensual vigente. La diferencia son revisiones.

Fuentes: INDEC, https://www.indec.gob.ar/Nivel4/Tema/3/2/41 (serie_mensual_indices_expo.xls,
    serie_mensual_indices_impo_ue.xls, sh_indicesexpgr_04.xls, sh_indicesimpue_04.xls) y los Excel de
    cuadros de los informes del ICA (listado oficial de informes técnicos). Licencia CC BY-SA 4.0.
Genera (lo escribe actualizar.py): datos/series/sector_externo/indices_comercio_{mensual,trimestral}.csv y
    datos/validacion/sector_externo/indices_*.csv.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from lectores import indec

PRIMER_INFORME_CONTRASTE = pd.Timestamp("2025-02-01")
TOLERANCIA_PP = 0.01  # puntos porcentuales: mismo dato de la misma publicación (solo redondeo)
ETIQUETAS = {"expo_cye": ("expo", "Combustibles y energ"), "impo_cyl": ("impo", "Combustibles y lubricantes")}
VARIABLES = {"valor": "valor", "precio": "precio", "cantidad": "cantidad"}

_COMUN = {"unidad": "índice, base 2004 = 100", "tipo": "índice", "precios": "no aplica", "ajuste_estacional": "original",
          "organismo": "INDEC", "rotulo": "oficial", "lector": "lectores/indec.py",
          "criterio": "§2 Precio contra cantidad: índices del INDEC (precios de Paasche; cantidades de Laspeyres)",
          "estimados": "no", "tiene_revisiones": "sí: datos provisorios desde 01/2024", "discontinuada": "no",
          "con_reservas": "no", "informe_validacion": "datos/validacion/sector_externo/indices_vs_informes_ica.csv"}
_NOMBRES = {"expo_cye": "exportaciones de Combustibles y energía (CyE)", "impo_cyl": "importaciones de Combustibles y lubricantes (CyL)"}
SERIES = []
for _archivo, _frecuencia, _uso, _fuente in (
        ("indices_comercio_mensual.csv", "mensual", "base", "serie_mensual_indices_expo.xls y serie_mensual_indices_impo_ue.xls"),
        ("indices_comercio_trimestral.csv", "trimestral", "control", "sh_indicesexpgr_04.xls y sh_indicesimpue_04.xls")):
    for _flujo, _nombre in _NOMBRES.items():
        for _variable in VARIABLES:
            SERIES.append({"archivo": _archivo, "columna": f"{_flujo}_{_variable}_indice", "frecuencia": _frecuencia, "uso": _uso,
                           "nombre": f"Índice de {_variable} de las {_nombre}", "fuente_id": _fuente,
                           "fuente_url": "https://www.indec.gob.ar/Nivel4/Tema/3/2/41", **_COMUN})
AUXILIARES = {"indices_comercio_mensual.csv": ["provisorio"], "indices_comercio_trimestral.csv": ["provisorio"]}
FORMATO = {"indices_comercio_mensual.csv": "%.10f", "indices_comercio_trimestral.csv": "%.10f"}


def _tabla(lector, urls: dict) -> tuple[pd.DataFrame, list[dict]]:
    columnas, registros, provisorio = {}, [], None
    for flujo, (clave, etiqueta) in ETIQUETAS.items():
        ruta, registro = indec.descargar_archivo(urls[clave])
        registros.append(registro)
        leida = lector(ruta, etiqueta)
        for variable in VARIABLES:
            columnas[f"{flujo}_{variable}_indice"] = leida[variable]
        provisorio = leida["provisorio"] if provisorio is None else (provisorio | leida["provisorio"])
    tabla = pd.DataFrame(columnas)
    tabla["provisorio"] = provisorio
    tabla.index.name = "fecha"
    return tabla, registros


def controles_de_forma(tabla: pd.DataFrame, frecuencia: str, nombre: str) -> list[dict]:
    paso = "MS" if frecuencia == "mensual" else "QS"
    esperado = pd.date_range(tabla.index.min(), tabla.index.max(), freq=paso)
    faltan = esperado.difference(tabla.index)
    filas = [{"control": f"{nombre}: sin períodos faltantes ni repetidos", "estado": "OK" if faltan.empty and not tabla.index.duplicated().any() else "REVISAR",
              "detalle": f"{tabla.index.min():%m/%Y} a {tabla.index.max():%m/%Y}, {len(tabla)} períodos" + (f"; faltan {list(faltan)}" if len(faltan) else "")},
             {"control": f"{nombre}: sin vacíos ni valores no positivos", "estado": "OK" if (tabla.drop(columns="provisorio") > 0).all().all() else "REVISAR",
              "detalle": ""}]
    for flujo in ETIQUETAS:
        # Evidencia, no control bloqueante: en la serie mensual por rubro el INDEC no publica índices que
        # cumplan exactamente valor = precio x cantidad / 100 (273 de 274 meses difieren; ver el informe
        # del Paso 3d-2). La descomposición precio-cantidad usa solo el índice de precios.
        diferencia = tabla[f"{flujo}_precio_indice"] * tabla[f"{flujo}_cantidad_indice"] / 100 / tabla[f"{flujo}_valor_indice"] - 1
        filas.append({"control": f"{nombre}, {flujo}: valor = precio x cantidad / 100 (propiedad de la fuente)", "estado": "EVIDENCIA",
                      "detalle": f"máxima diferencia relativa {diferencia.abs().max():.2e}; períodos con más de 0,1%: "
                                 f"{int((diferencia.abs() > 1e-3).sum())} de {len(diferencia)}"})
    return filas


def contraste_con_informes(mensual: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    """Variación interanual del mes según cada informe del ICA (primera publicación) contra la serie vigente."""
    informes, registros = indec.listar_informes_ica("listado_informes_ica.html")
    filas = []
    for informe in informes[informes["fecha_publicacion"] >= PRIMER_INFORME_CONTRASTE].itertuples():
        ruta, registro = indec.descargar_archivo(informe.url_cuadros)
        registros.append(registro)
        mes = indec.leer_cuadro_rubros_usos(ruta)["mes"]
        publicadas = indec.leer_variaciones_precio_cantidad(ruta)
        for flujo, clave in (("expo_cye", "cye"), ("impo_cyl", "cyl")):
            for variable in ("precio", "cantidad"):
                columna = f"{flujo}_{variable}_indice"
                vigente = (mensual.loc[mes, columna] / mensual.loc[mes - pd.DateOffset(years=1), columna] - 1) * 100
                publicada = publicadas["mes"][clave][f"{variable}_pct"]
                filas.append({"informe": informe.fecha_publicacion, "cuadro": publicadas["hojas"]["mes"], "mes": mes,
                              "serie": f"{flujo}_{variable}", "variacion_publicada_pct": publicada,
                              "variacion_vigente_pct": vigente, "diferencia_pp": vigente - publicada})
    return pd.DataFrame(filas), registros


def armar() -> dict:
    mensual, registros = _tabla(indec.leer_indices_mensuales, indec.INDICES_MENSUALES)
    trimestral, registros_trim = _tabla(indec.leer_indices_trimestrales, indec.INDICES_TRIMESTRALES)
    trimestral = trimestral.loc["2004-01-01":]  # las importaciones vienen desde 1986; las exportaciones, desde 2004
    contraste, registros_informes = contraste_con_informes(mensual)
    controles = controles_de_forma(mensual, "mensual", "Serie mensual") + controles_de_forma(trimestral, "trimestral", "Serie trimestral")
    ultimo = contraste[contraste["informe"] == contraste["informe"].max()]
    maxima = ultimo["diferencia_pp"].abs().max()
    controles.append({
        "control": "Variación interanual del mes: serie mensual = informe del ICA más reciente (misma publicación)",
        "estado": "OK" if maxima <= TOLERANCIA_PP else "REVISAR",
        "detalle": f"informe del {ultimo['informe'].iloc[0]:%d/%m/%Y}, mes {ultimo['mes'].iloc[0]:%m/%Y}: máxima diferencia {maxima:.4f} p.p."})
    revisados = contraste[contraste["informe"] < contraste["informe"].max()]
    controles.append({
        "control": "Variaciones del mes publicadas en informes anteriores contra la serie vigente (revisiones)",
        "estado": "EVIDENCIA",
        "detalle": f"{revisados['informe'].nunique()} informes; máxima diferencia {revisados['diferencia_pp'].abs().max():.2f} p.p. "
                   f"(ver indices_vs_informes_ica.csv)"})
    return {
        "series": {"indices_comercio_mensual.csv": mensual, "indices_comercio_trimestral.csv": trimestral},
        "controles": pd.DataFrame(controles),
        "validacion": {"indices_vs_informes_ica.csv": (contraste, {"index": False, "float_format": "%.6f"})},
        "registros": registros + registros_trim + registros_informes,
    }
