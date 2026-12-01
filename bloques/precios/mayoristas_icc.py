"""
Bloque 3, precios: índices de precios mayoristas (SIPM: IPIM, IPIB e IPP) e índice del costo de la construcción (ICC).

Qué hace (Paso 5; criterios, secciones 10.2 y 24.1; decisión 5 del 01/12/2026: "vigentes como principales;
discontinuadas como series aparte, marcadas, sin empalme"):
    - Vigentes (uso base):
        * IPIM, IPIB e IPP, mensual desde 12/2015: nivel general y aperturas principales (productos nacionales,
          primarios, manufacturados y energía eléctrica, los cinco rubros a-e e importados; el IPP no tiene
          importados). Base año 1993, período de referencia diciembre 2015 = 100 (informe técnico del SIPM de
          noviembre de 2026, cuadros 1 a 3). Un archivo por índice.
        * ICC del Gran Buenos Aires: nivel general y capítulos (materiales, mano de obra, gastos generales). Índice
          base 1993, período de referencia enero 2022 = 100 (desde 01/2022, el único tramo en que el INDEC publica el
          nivel) y variación mensual desde 11/2015, como la publica el INDEC. No se reconstruye el nivel 11/2015-12/2021
          encadenando hacia atrás: sería una construcción propia.
    - Discontinuadas (series aparte, discontinuada = sí, sin empalme):
        * SIPM base 1993 = 100, 01/1996 a 10/2015 (sipm-dde1996.xls): nivel general y aperturas principales de los
          tres índices. Con reservas (tramo 2007-2015, no revisado en 2016). El SIPM base 1993 es oficial desde enero
          de 1996: lo de 1993-1995 en esa base es la "serie original", que el INDEC presenta "exclusivamente por su
          interés analítico" (nota de IPIM-dde1993.xls); no se carga.
        * SIPM 1956-1995 (sipm-serie56-95.xls): la serie histórica que el INDEC empalmó con las bases anteriores,
          expresada en base 1993 = 100. El empalme es del INDEC, no nuestro.
        * ICC base 1993 = 100, 01/1995 a 10/2015, del catálogo SSPM del Ministerio de Economía (distribución 109.3,
          CC BY 4.0): las páginas del ICC del INDEC no ofrecen ese tramo. Con reservas.
    - Controles bloqueantes: meses completos y sin repetir; sin vacíos, salvo los de la fuente listados en
      FALTANTES_DE_LA_FUENTE (IPIB importados de 11/2011 en sipm-dde1996.xls), que quedan vacíos; todas las aperturas esperadas; período de referencia
      (diciembre 2015 = 100 en el SIPM, enero 2022 = 100 en el ICC); en el ICC, la variación del índice publicado es
      igual a la variación publicada (desde 02/2022).
    - Validación: cifras publicadas por el INDEC (informes técnicos de octubre de 2026 y "¿Cómo usar un índice de
      precios?", 2022); promedios anuales de la serie 1956-1995 contra los que trae el mismo archivo; IPIM-dde1993.xls
      contra los otros dos archivos históricos (evidencia).

Fuentes: INDEC (lectores/indec_precios_productor.py; páginas https://www.indec.gob.ar/Nivel4/Tema/3/5/32 y
    https://www.indec.gob.ar/Nivel4/Tema/3/5/33; licencia CC BY-SA 4.0) y catálogo SSPM (lectores/ministerio_economia.py).
Genera (lo escribe actualizar.py): datos/series/precios/{ipim,ipib,ipp,icc}_mensual.csv,
    datos/series/precios/{sipm_base1993,sipm_1956_1995,icc_base1993}_mensual.csv y datos/validacion/precios/mayoristas_icc_*.csv.
"""

from __future__ import annotations

import pandas as pd

from lectores import indec_precios_productor as indec_pp
from lectores import ministerio_economia

PAGINA_SIPM = "https://www.indec.gob.ar/Nivel4/Tema/3/5/32"
PAGINA_ICC = "https://www.indec.gob.ar/Nivel4/Tema/3/5/33"
INFORME = "datos/validacion/precios/mayoristas_icc_controles.csv"

# Aperturas principales del SIPM vigente: código del INDEC -> (columna, nombre)
APERTURAS_SIPM = {
    "ng_nivel_general": ("nivel_general", "nivel general"),
    "n_productos_nacionales": ("nacionales", "productos nacionales"),
    "1_primarios": ("primarios", "productos nacionales primarios"),
    "2_industria_manufacturera_ y_energia_electrica": ("manufacturados_y_energia", "productos manufacturados y energía eléctrica"),
    "a_productos_agropecuarios": ("agropecuarios", "productos agropecuarios"),
    "b_productos_pesqueros": ("pesqueros", "productos pesqueros"),
    "c_productos_minerales": ("minerales", "productos minerales"),
    "d_productos_manufacturados": ("manufacturados", "productos manufacturados"),
    "e_energia_electrica": ("energia_electrica", "energía eléctrica"),
    "i_productos_importados": ("importados", "productos importados"),
}
NOMBRES_APERTURAS = dict(APERTURAS_SIPM.values())
INDICES_SIPM = {"ipim": "IPIM (índice de precios internos al por mayor)", "ipib": "IPIB (índice de precios internos básicos al por mayor)",
                "ipp": "IPP (índice de precios básicos del productor)"}
CAPITULOS_ICC = {"nivel_general": "nivel general", "materiales": "materiales", "mano_de_obra": "mano de obra",
                 "gastos_generales": "gastos generales"}
REFERENCIA_SIPM, REFERENCIA_ICC = pd.Timestamp("2015-12-01"), pd.Timestamp("2022-01-01")
# Celdas vacías en la fuente: quedan vacías (completarlas es un criterio). (archivo, columna, mes)
FALTANTES_DE_LA_FUENTE = {("sipm_base1993_mensual.csv", "ipib_importados_indice", pd.Timestamp("2011-11-01"))}

# Series históricas: {posición de la columna: (columna, texto del encabezado)}
COLUMNAS_1996 = {1: ("ipim_nivel_general_indice", "IPIM) | nivel general"), 2: ("ipim_nacionales_indice", "IPIM) | total"),
                 3: ("ipim_primarios_indice", "IPIM) | productos nacionales primarios"), 4: ("ipim_manufacturados_y_energia_indice", "IPIM) | manufacturados y energia electrica"),
                 5: ("ipim_importados_indice", "IPIM) | productos importados"),
                 6: ("ipib_nivel_general_indice", "IPIB) | nivel general"), 7: ("ipib_nacionales_indice", "IPIB) | total"),
                 8: ("ipib_primarios_indice", "IPIB) | productos nacionales primarios"), 9: ("ipib_manufacturados_y_energia_indice", "IPIB) | manufacturados y energia electrica"),
                 10: ("ipib_importados_indice", "IPIB) | productos importados"),
                 11: ("ipp_nivel_general_indice", "IPP) | nivel general"), 12: ("ipp_primarios_indice", "IPP) | productos nacionales primarios"),
                 13: ("ipp_manufacturados_y_energia_indice", "IPP) | manufacturados y energia electrica")}
COLUMNAS_1956 = {1: ("ipim_nivel_general_indice", "IPIM) | nivel general"), 2: ("ipim_nacionales_indice", "IPIM) | productos nacionales"),
                 3: ("ipim_importados_indice", "IPIM) | productos importados"),
                 4: ("ipib_nivel_general_indice", "IPIB) | nivel general"), 5: ("ipib_nacionales_indice", "IPIB) | productos nacionales"),
                 6: ("ipib_importados_indice", "IPIB) | productos importados"), 7: ("ipp_nivel_general_indice", "IPP) | nivel general")}
ICC_1993 = ("109.3", "indice-costo-construccion-base-1993-mensual.csv",
            {"icc_1993_nivel_general": "nivel_general", "icc_1993_materiales": "materiales", "icc_1993_mano_obra": "mano_de_obra",
             "icc_1993_gastos_generales": "gastos_generales"})

# Cifras publicadas (variación %): (serie, mes, medida, valor, fuente)
_IPM = "INDEC, informe técnico del SIPM de octubre de 2026, cuadro 1 (https://www.indec.gob.ar/uploads/informesdeprensa/ipm_11_26113053ADA3.pdf)"
_ICC = "INDEC, informe técnico del ICC de octubre de 2026, cuadro 1 (https://www.indec.gob.ar/uploads/informesdeprensa/icc_11_266E108A19A1.pdf)"
_GUIA = "INDEC, ¿Cómo usar un índice de precios? (2022), ejemplo 2 (https://www.indec.gob.ar/ftp/cuadros/economia/como_usar_indice_precios_2022.pdf)"
REFERENCIAS = [
    ("ipim nivel_general", "2026-10-01", "mensual", 1.6, _IPM), ("ipim nivel_general", "2026-10-01", "interanual", 29.8, _IPM),
    ("ipim nivel_general", "2026-10-01", "acumulada", 24.8, _IPM),
    ("ipib nivel_general", "2026-10-01", "mensual", 1.5, _IPM), ("ipib nivel_general", "2026-10-01", "interanual", 28.3, _IPM),
    ("ipib nivel_general", "2026-10-01", "acumulada", 24.0, _IPM),
    ("ipp nivel_general", "2026-10-01", "mensual", 1.5, _IPM), ("ipp nivel_general", "2026-10-01", "interanual", 29.2, _IPM),
    ("ipp nivel_general", "2026-10-01", "acumulada", 24.5, _IPM),
    ("ipim nacionales", "2017-12-01", "índice", 160.7, _GUIA), ("ipim nacionales", "2018-12-01", "índice", 275.2, _GUIA),
] + [(f"icc {c}", "2026-10-01", m, v, _ICC) for c, valores in
     {"nivel_general": (1.7, 31.9, 26.5), "materiales": (1.5, 22.2, 18.5), "mano_de_obra": (1.8, 40.6, 33.1),
      "gastos_generales": (1.8, 33.6, 29.5)}.items() for m, v in zip(("mensual", "interanual", "acumulada"), valores)]
TOLERANCIA_PP = 0.051  # cifras publicadas con 1 decimal

_COMUN = {"frecuencia": "mensual", "ajuste_estacional": "original", "precios": "no aplica", "uso": "base", "rotulo": "oficial",
          "estimados": "no", "informe_validacion": INFORME}
_VIGENTE = {**_COMUN, "organismo": "INDEC", "lector": "lectores/indec_precios_productor.py", "discontinuada": "no", "con_reservas": "no",
            "tiene_revisiones": "sí: el INDEC publica el último mes como provisorio"}
_DISCONTINUADA = {**_COMUN, "discontinuada": "sí", "tiene_revisiones": "no"}


def _series_sipm() -> list[dict]:
    series = []
    for indice, nombre_indice in INDICES_SIPM.items():
        for codigo, (columna, nombre) in APERTURAS_SIPM.items():
            if indice == "ipp" and codigo == "i_productos_importados":
                continue
            series.append({"archivo": f"{indice}_mensual.csv", "columna": f"{columna}_indice", "nombre": f"{nombre_indice}: {nombre}",
                           "unidad": "índice, diciembre de 2015 = 100 (base 1993)", "tipo": "índice", **_VIGENTE,
                           "fuente_id": f"indice_{indice}.csv, apertura {codigo}", "fuente_url": PAGINA_SIPM,
                           "criterio": "§10.2 (serie vigente, desde su primer dato) y §24.1 (valores de productor: IPIM con impuestos e "
                                       "importados; IPP, producción local sin impuestos); decisión 5 del 01/12/2026"})
    return series


def _series_icc() -> list[dict]:
    series = []
    criterio = "§10.2 y §24.1 punto 3: indicador de costos de obra; no se usa como deflactor ni para precios de inmuebles"
    for capitulo, nombre in CAPITULOS_ICC.items():
        series.append({"archivo": "icc_mensual.csv", "columna": f"{capitulo}_indice", "nombre": f"ICC del Gran Buenos Aires: {nombre}",
                       "unidad": "índice, enero de 2022 = 100 (base 1993)", "tipo": "índice", **_VIGENTE,
                       "fuente_id": f"indice_icc_general_capitulos.csv, apertura {capitulo}", "fuente_url": PAGINA_ICC, "criterio": criterio})
        series.append({"archivo": "icc_mensual.csv", "columna": f"{capitulo}_var_mensual_pct",
                       "nombre": f"ICC del Gran Buenos Aires: {nombre}, variación mensual", "unidad": "% respecto del mes anterior",
                       "tipo": "variación", **_VIGENTE, "fuente_id": f"indice_icc_variacion_general_capitulos.csv, apertura {capitulo}",
                       "fuente_url": PAGINA_ICC, "criterio": criterio})
    return series


def _series_discontinuadas() -> list[dict]:
    series = []
    criterio = "§10.2 punto 2: serie oficial discontinuada, aparte y sin empalme (decisión 5 del 01/12/2026)"
    for posicion, (columna, _texto) in COLUMNAS_1996.items():
        indice, apertura = columna.split("_", 1)
        series.append({"archivo": "sipm_base1993_mensual.csv", "columna": columna,
                       "nombre": f"{INDICES_SIPM[indice]}, base 1993 (discontinuada): {NOMBRES_APERTURAS[apertura.removesuffix('_indice')]}",
                       "unidad": "índice, 1993 = 100", "tipo": "índice", **_DISCONTINUADA, "organismo": "INDEC", "con_reservas": "sí",
                       "lector": "lectores/indec_precios_productor.py", "fuente_id": f"sipm-dde1996.xls, columna {posicion + 1} de la hoja",
                       "fuente_url": PAGINA_SIPM, "criterio": criterio + ". Oficial desde 01/1996; termina en 10/2015"})
    for posicion, (columna, _texto) in COLUMNAS_1956.items():
        indice, apertura = columna.split("_", 1)
        series.append({"archivo": "sipm_1956_1995_mensual.csv", "columna": columna,
                       "nombre": f"{INDICES_SIPM[indice]}, serie histórica 1956-1995 empalmada por el INDEC: "
                                 f"{NOMBRES_APERTURAS[apertura.removesuffix('_indice')]}",
                       "unidad": "índice, 1993 = 100", "tipo": "índice", **_DISCONTINUADA, "organismo": "INDEC", "con_reservas": "no",
                       "lector": "lectores/indec_precios_productor.py", "fuente_id": f"sipm-serie56-95.xls, columna {posicion + 1} de la hoja",
                       "fuente_url": PAGINA_SIPM, "criterio": criterio + ". El empalme con las bases anteriores es del INDEC"})
    for columna_sspm, capitulo in ICC_1993[2].items():
        series.append({"archivo": "icc_base1993_mensual.csv", "columna": f"{capitulo}_indice",
                       "nombre": f"ICC del Gran Buenos Aires, base 1993 (discontinuada): {CAPITULOS_ICC[capitulo]}",
                       "unidad": "índice, 1993 = 100", "tipo": "índice", **_DISCONTINUADA, "con_reservas": "sí",
                       "organismo": "INDEC (vía el catálogo SSPM del Ministerio de Economía)", "lector": "lectores/ministerio_economia.py (catálogo SSPM)",
                       "fuente_id": f"SSPM {ICC_1993[0]}, columna {columna_sspm}", "fuente_url": "https://datos.gob.ar/dataset?organization=sspm",
                       "criterio": criterio + ". §24.1 punto 3: solo indicador de costos de obra"})
    return series


SERIES = _series_sipm() + _series_icc() + _series_discontinuadas()
FORMATO = {"ipim_mensual.csv": "%.6f", "ipib_mensual.csv": "%.6f", "ipp_mensual.csv": "%.6f", "icc_mensual.csv": "%.6f",
           "sipm_base1993_mensual.csv": "%.10g", "sipm_1956_1995_mensual.csv": "%.12g", "icc_base1993_mensual.csv": "%.10g"}


def _meses_completos(tabla: pd.DataFrame) -> bool:
    return tabla.index.is_unique and pd.date_range(tabla.index.min(), tabla.index.max(), freq="MS").equals(tabla.index)


def _variaciones(serie: pd.Series, mes: pd.Timestamp) -> dict:
    return {"mensual": (serie[mes] / serie[mes - pd.DateOffset(months=1)] - 1) * 100,
            "interanual": (serie[mes] / serie[mes - pd.DateOffset(months=12)] - 1) * 100,
            "acumulada": (serie[mes] / serie[pd.Timestamp(mes.year - 1, 12, 1)] - 1) * 100, "índice": serie[mes]}


def armar() -> dict:
    registros, archivos, controles = [], {}, []

    # --- SIPM vigente ---------------------------------------------------------------------------------------
    faltan_aperturas, referencia_mal, meses_mal = [], [], []
    for indice in INDICES_SIPM:
        ruta, registro = indec_pp.descargar(f"indice_{indice}.csv")
        registros.append(registro)
        leido = indec_pp.leer_sipm_vigente(ruta, indice)
        codigos = [c for c in APERTURAS_SIPM if not (indice == "ipp" and c == "i_productos_importados")]
        faltan_aperturas += [f"{indice}: {c}" for c in codigos if c not in leido.columns]
        tabla = leido.reindex(columns=codigos).rename(columns={c: f"{APERTURAS_SIPM[c][0]}_indice" for c in codigos})
        tabla.index.name = "fecha"
        if tabla.index.min() != REFERENCIA_SIPM or (tabla.loc[REFERENCIA_SIPM] - 100).abs().max() > 1e-9:
            referencia_mal.append(indice)
        if not _meses_completos(tabla) or tabla.isna().any().any():
            meses_mal.append(indice)
        archivos[f"{indice}_mensual.csv"] = tabla
    controles += [
        {"control": "SIPM vigente: están todas las aperturas esperadas", "estado": "OK" if not faltan_aperturas else "REVISAR",
         "detalle": "; ".join(faltan_aperturas) or "IPIM e IPIB: 10 aperturas; IPP: 9 (no tiene importados)"},
        {"control": "SIPM vigente: meses completos, sin repetir y sin vacíos", "estado": "OK" if not meses_mal else "REVISAR",
         "detalle": f"con problemas: {meses_mal}" if meses_mal else
         f"{archivos['ipim_mensual.csv'].index.min():%m/%Y} a {archivos['ipim_mensual.csv'].index.max():%m/%Y}"},
        {"control": "SIPM vigente: diciembre 2015 = 100 en todas las aperturas (período de referencia del informe técnico)",
         "estado": "OK" if not referencia_mal else "REVISAR", "detalle": f"con problemas: {referencia_mal}" if referencia_mal else "IPIM, IPIB e IPP"},
    ]

    # --- ICC vigente ----------------------------------------------------------------------------------------
    ruta_i, registro_i = indec_pp.descargar("indice_icc_general_capitulos.csv")
    ruta_v, registro_v = indec_pp.descargar("indice_icc_variacion_general_capitulos.csv")
    registros += [registro_i, registro_v]
    indice_icc, var_icc = indec_pp.leer_icc_csv(ruta_i), indec_pp.leer_icc_csv(ruta_v)
    faltan_icc = [f"{n}: {c}" for n, t in (("índice", indice_icc), ("variación", var_icc)) for c in CAPITULOS_ICC if c not in t.columns]
    icc = pd.concat([indice_icc.reindex(columns=list(CAPITULOS_ICC)).add_suffix("_indice"),
                     var_icc.reindex(columns=list(CAPITULOS_ICC)).add_suffix("_var_mensual_pct")], axis=1).sort_index()
    icc = icc[[f"{c}_{s}" for c in CAPITULOS_ICC for s in ("indice", "var_mensual_pct")]]
    icc.index.name = "fecha"
    archivos["icc_mensual.csv"] = icc
    calculada = (indice_icc / indice_icc.shift(1) - 1) * 100
    dif_icc = (calculada - var_icc.reindex(indice_icc.index)).iloc[1:].abs().max().max()
    referencia_icc = indice_icc.index.min() == REFERENCIA_ICC and (indice_icc.loc[REFERENCIA_ICC] - 100).abs().max() < 1e-9
    controles += [
        {"control": "ICC vigente: están los cuatro capítulos en el índice y en la variación", "estado": "OK" if not faltan_icc else "REVISAR",
         "detalle": "; ".join(faltan_icc) or "nivel general, materiales, mano de obra y gastos generales"},
        {"control": "ICC vigente: meses completos y sin repetir (índice desde 01/2022; variación desde 11/2015)",
         "estado": "OK" if _meses_completos(indice_icc) and _meses_completos(var_icc) and not indice_icc.isna().any().any()
         and not var_icc.isna().any().any() else "REVISAR",
         "detalle": f"índice {indice_icc.index.min():%m/%Y} a {indice_icc.index.max():%m/%Y}; variación {var_icc.index.min():%m/%Y} a {var_icc.index.max():%m/%Y}"},
        {"control": "ICC vigente: enero 2022 = 100 en los cuatro capítulos", "estado": "OK" if referencia_icc else "REVISAR", "detalle": ""},
        {"control": "ICC vigente: variación del índice publicado = variación publicada (desde 02/2022)",
         "estado": "OK" if dif_icc < 1e-6 else "REVISAR", "detalle": f"máxima diferencia {dif_icc:.2e} p.p."},
    ]

    # --- Discontinuadas -------------------------------------------------------------------------------------
    ruta_96, registro_96 = indec_pp.descargar("sipm-dde1996.xls")
    ruta_56, registro_56 = indec_pp.descargar("sipm-serie56-95.xls")
    ruta_93, registro_93 = indec_pp.descargar("IPIM-dde1993.xls")
    registros += [registro_96, registro_56, registro_93]
    sipm_1996 = indec_pp.leer_sipm_historica(ruta_96, COLUMNAS_1996)["mensual"]
    historica_1956 = indec_pp.leer_sipm_historica(ruta_56, COLUMNAS_1956)
    sipm_1956 = historica_1956["mensual"]
    ipim_1993 = indec_pp.leer_ipim_dde1993_nivel_general(ruta_93)
    registro_sspm = ministerio_economia.descargar_distribucion(ICC_1993[0], ICC_1993[1])
    registros.append(registro_sspm)
    icc_1993 = pd.DataFrame({f"{capitulo}_indice": ministerio_economia.leer_columna(registro_sspm["version"], columna)
                             for columna, capitulo in ICC_1993[2].items()})
    icc_1993.index.name = "fecha"
    var_sspm = ministerio_economia.leer_columna(registro_sspm["version"], "icc_1993_nivel_general_variacion_mensual") * 100
    dif_var_sspm = ((icc_1993["nivel_general_indice"] / icc_1993["nivel_general_indice"].shift(1) - 1) * 100 - var_sspm).abs().max()
    archivos.update({"sipm_base1993_mensual.csv": sipm_1996[[c for c, _ in COLUMNAS_1996.values()]],
                     "sipm_1956_1995_mensual.csv": sipm_1956[[c for c, _ in COLUMNAS_1956.values()]],
                     "icc_base1993_mensual.csv": icc_1993})
    rangos = {"sipm_base1993_mensual.csv": ("1996-01-01", "2015-10-01"), "sipm_1956_1995_mensual.csv": ("1956-01-01", "1995-12-01"),
              "icc_base1993_mensual.csv": ("1995-01-01", "2015-10-01")}
    vacios = {(a, c, m) for a in rangos for c in archivos[a].columns for m in archivos[a].index[archivos[a][c].isna()]}
    mal_rango = [f"{a}: {t.index.min():%m/%Y} a {t.index.max():%m/%Y}" for a, t in archivos.items() if a in rangos
                 and (not _meses_completos(t) or (t.index.min(), t.index.max()) != tuple(map(pd.Timestamp, rangos[a])))]
    mal_rango += [f"{a}, {c}: vacío en {m:%m/%Y} sin documentar" for a, c, m in sorted(vacios - FALTANTES_DE_LA_FUENTE)]
    promedio = sipm_1956.groupby(sipm_1956.index.year).mean()
    anual = historica_1956["anual"].reindex(columns=promedio.columns)
    dif_anual = ((promedio - anual) / anual).abs().max().max() * 100
    comun_96 = (ipim_1993 - sipm_1996["ipim_nivel_general_indice"]).dropna()
    distintos_96 = comun_96[comun_96.abs() > 0.005]
    comun_56 = (ipim_1993 / sipm_1956["ipim_nivel_general_indice"] - 1).dropna() * 100
    controles += [
        {"control": "Discontinuadas: meses completos, sin repetir ni vacíos, en el rango esperado",
         "estado": "OK" if not mal_rango else "REVISAR",
         "detalle": "; ".join(mal_rango) or "SIPM base 1993: 01/1996 a 10/2015; SIPM 1956-1995: 01/1956 a 12/1995; ICC base 1993 (SSPM): 01/1995 a 10/2015. "
                    "Vacíos de la fuente, que quedan vacíos: " + "; ".join(f"{a}, {c}, {m:%m/%Y}" for a, c, m in sorted(vacios & FALTANTES_DE_LA_FUENTE))},
        {"control": "ICC base 1993 (SSPM 109.3): variación mensual del catálogo = la del índice", "estado": "OK" if dif_var_sspm < 1e-6 else "REVISAR",
         "detalle": f"máxima diferencia {dif_var_sspm:.2e} p.p."},
        {"control": "SIPM 1956-1995: promedio de los meses = valor anual que trae el mismo archivo", "estado": "OK" if dif_anual < 0.01 else "DIFERENCIAS",
         "detalle": f"máxima diferencia {dif_anual:.4f}% ({len(anual)} años, 7 columnas)"},
        {"control": "IPIM nivel general: IPIM-dde1993.xls contra sipm-dde1996.xls (1996-2015)", "estado": "EVIDENCIA",
         "detalle": f"{len(comun_96)} meses; difieren en más de 0,005 puntos {len(distintos_96)}: "
                    + "; ".join(f"{m:%m/%Y} {v:+.2f}" for m, v in distintos_96.items())},
        {"control": "IPIM nivel general: IPIM-dde1993.xls (1993-1995, 'serie original', solo interés analítico) contra la serie 1956-1995 empalmada",
         "estado": "EVIDENCIA", "detalle": f"{len(comun_56)} meses; diferencia de {comun_56.min():.2f}% a {comun_56.max():.2f}%; "
                                           f"12/1995: {comun_56.iloc[-1]:.2f}%. Son dos series distintas: se carga solo la empalmada"},
    ]

    # --- Cifras publicadas ----------------------------------------------------------------------------------
    niveles = {**{f"{i} {APERTURAS_SIPM[c][0]}": archivos[f"{i}_mensual.csv"][f"{APERTURAS_SIPM[c][0]}_indice"]
                  for i in INDICES_SIPM for c in ("ng_nivel_general", "n_productos_nacionales")},
               **{f"icc {c}": indice_icc[c] for c in CAPITULOS_ICC}}
    filas = []
    for serie, mes, medida, publicado, fuente in REFERENCIAS:
        calculado = _variaciones(niveles[serie], pd.Timestamp(mes))[medida]
        filas.append({"serie": serie, "mes": mes[:7], "medida": medida, "calculado": round(calculado, 3), "publicado": publicado,
                      "diferencia": round(calculado - publicado, 3), "fuente": fuente})
    validacion = pd.DataFrame(filas)
    fuera = validacion[validacion["diferencia"].abs() > TOLERANCIA_PP]
    controles.append({"control": "Cifras publicadas por el INDEC (informes técnicos de 10/2026 del SIPM y del ICC; guía de 2022)",
                      "estado": "OK" if fuera.empty else "DIFERENCIAS",
                      "detalle": f"{len(validacion)} cifras; fuera de 0,05: {len(fuera)}"
                                 + (" (" + "; ".join(f"{f.serie} {f.mes} {f.medida}: {f.calculado} contra {f.publicado}" for f in fuera.itertuples()) + ")" if len(fuera) else "")})

    return {"series": archivos, "controles": pd.DataFrame(controles),
            "validacion": {"mayoristas_icc_vs_publicado.csv": (validacion, {"index": False})}, "registros": registros}
