"""
Bloque 3, precios: IPC empalmado (serie larga de inflación) y la serie oficial 2007-2015 como control.

Qué hace (Paso 5; criterios, sección 6.1; decisiones del 01/12/2026):
    - IPC empalmado, mensual: encadena las variaciones mensuales de cada tramo (no empalma niveles), con las
      fechas de cambio del BCRA:
        * hasta 12/2006: INDEC, IPC-GBA base 1999 (desde 06/1989, como lo republica el Ministerio);
        * 01/2007 a 07/2012: IPC San Luis (Dirección Provincial de Estadística y Censos), base 2003;
        * 08/2012 a 04/2016: IPCBA (IDECBA), base julio 2011 a junio 2012;
        * 05/2016 a 12/2016: INDEC, IPC-GBA base abril 2016 (verificado en la metodología del INDEC de abril de
          2016: "El período de referencia considerado para la definición del índice es Abril de 2016 = 100"; el
          Ministerio lo republica reexpresado en diciembre 2016 = 100, que no cambia las variaciones);
        * desde 01/2017: INDEC, IPC nacional (la serie de la base, precios.ipc_nacional_mensual).
      Índice: diciembre de 2016 = 100, encadenado hacia atrás y hacia adelante. Columna tramo: de dónde sale
      cada variación.
      Canal (decisión 1, opción C): los tramos se cargan del catálogo SSPM del Ministerio de Economía
      (datos.gob.ar, CC BY 4.0) y se validan contra el publicador original en algunos meses de cada tramo.
    - Serie de control "IPC oficial 2007-2015, no usar para análisis" (decisión 2, opción B): variación mensual
      del IPC-GBA base 1999 (01/2007 a 04/2008), del IPC-GBA base abril 2008 (05/2008 a 12/2013) y del IPC
      Nacional Urbano (01/2014 a 10/2015), con el quiebre marcado. Sin dato de 11/2015 a 04/2016 (el INDEC no
      publicó).
    - Controles (bloqueantes): cada tramo tiene todos sus meses; meses completos y sin repetir en los cambios de
      tramo; la variación del empalme es igual a la de su fuente en cada tramo (diferencia 0); desde 01/2017 el
      índice es igual al IPC nacional del INDEC.
    - Validación (decisión 3):
        * contra el publicador original (INDEC: informes de 2005, 2006 y 2016; IDECBA: su archivo de 2012 a 2022,
          del que en el repositorio va solo la diferencia; San Luis no publica en su sitio la serie 2007-2012);
        * contra la serie 7931 del BCRA ("Inflación mensual", variable 27 de su API, consultada con la regla 8 c):
          según su metodología, hasta 10/2015 es el IPC del INDEC (se compara con la serie de control, y también con
          San Luis y la Ciudad para confirmarlo); de 11/2015
          a 01/2016, el IPC de la Ciudad, y de 02 a 04/2016, el de San Luis (valores del CER); después, el INDEC
          (se compara con el empalme);
        * inflación interanual publicada: INDEC (12/2005 y 12/2006) e IPOM de julio de 2017 (12/2016, y San Luis en
          02 y 03/2011). El DT 75 del BCRA no se pudo consultar (el sitio no respondió).

Fuentes: catálogo SSPM (lectores/ministerio_economia.py), datos/series/precios/ipc_nacional_mensual.csv, IDECBA
    (lectores/idecba.py, solo validación) y API del BCRA (lectores/bcra.py, solo validación).
Genera (lo escribe actualizar.py): datos/series/precios/ipc_empalmado_mensual.csv,
    datos/series/precios/ipc_oficial_2007_2015_control_mensual.csv y datos/validacion/precios/ipc_empalmado_*.csv.
"""

from __future__ import annotations

import pandas as pd

from comun.catalogo import leer_serie
from lectores import bcra, idecba, ministerio_economia

# Distribuciones del catálogo SSPM: (distribución, archivo, columna, descripción)
FUENTES = {
    "gba_1999": ("122.2", "indice-precios-consumidor-gba-principales-aperturas-base-1999-trimestral.csv", "nivel_general_indice",
                 "INDEC, IPC-GBA base 1999 = 100"),
    "gba_2008": ("96.5", "indice-precios-al-consumidor-apertura-por-capitulos-base-2008-mensual.csv", "ipc_nivel_general",
                 "INDEC, IPC-GBA base abril 2008 = 100"),
    "ipcnu": ("98.3", "indice-precios-al-consumidor-apertura-por-capitulos-base-2013.csv", "ipc_nu_nivel_general",
              "INDEC, IPC Nacional Urbano base octubre 2013 a septiembre 2014 = 100"),
    "san_luis": ("197.1", "indice-precios-consumidor-san-luis-2003-100.csv", "nivel_general",
                 "Dirección Provincial de Estadística y Censos de San Luis, IPC base 2003 = 100"),
    "caba": ("193.1", "indice-precios-consumidor-caba-jul-2012-100.csv", "nivel_general",
             "IDECBA, IPCBA base julio 2011 a junio 2012 = 100"),
    "gba_2016": ("101.3", "indice-precios-al-consumidor-bienes-servicios-base-diciembre-2016-mensual.csv", "ipc_2016_nivel_general",
                 "INDEC, IPC-GBA base abril 2016 = 100 (republicado en diciembre 2016 = 100)"),
}
# Tramos del empalme (sección 6.1, fechas del BCRA): (primer mes, último mes, fuente). None = desde el inicio o sin fin.
TRAMOS = [(None, "2006-12-01", "gba_1999"), ("2007-01-01", "2012-07-01", "san_luis"), ("2012-08-01", "2016-04-01", "caba"),
          ("2016-05-01", "2016-12-01", "gba_2016"), ("2017-01-01", None, "nacional")]
# Serie de control 2007-2015 (decisión 2, opción B): (primer mes, último mes, fuente, quiebre que empieza ese mes)
TRAMOS_CONTROL = [("2007-01-01", "2008-04-01", "gba_1999", ""),
                  ("2008-05-01", "2013-12-01", "gba_2008", "cambio de base: IPC-GBA base 1999 a base abril 2008 (el INDEC las encadenó)"),
                  ("2014-01-01", "2015-10-01", "ipcnu", "quiebre: de IPC-GBA a IPC Nacional Urbano (otra cobertura y otra canasta)")]
BASE = pd.Timestamp("2016-12-01")

# Cifras publicadas por el publicador original (variación mensual, %): (tramo, mes, valor, fuente)
REFERENCIAS_MENSUALES = [
    ("gba_1999", "2005-12-01", 1.1, "INDEC, IPC-GBA, diciembre de 2005: https://biblioteca.indec.gob.ar/bases/minde/ipc_01_06.pdf"),
    ("gba_1999", "2006-12-01", 1.0, "INDEC, IPC-GBA, diciembre de 2006: https://biblioteca.indec.gob.ar/bases/minde/ipc_01_07.pdf"),
] + [("gba_2016", f"2016-{m:02d}-01", v, f"INDEC, IPC-GBA: https://www.indec.gob.ar/uploads/informesdeprensa/ipc_{i}.pdf")
     for m, v, i in ((5, 4.2, "06_16"), (6, 3.1, "07_16"), (7, 2.0, "08_16"), (8, 0.2, "09_16"), (9, 1.1, "10_16"),
                     (10, 2.4, "11_16"), (11, 1.6, "12_16"), (12, 1.2, "01_17"))]
# Inflación interanual publicada (%): (serie que se compara, mes, valor, fuente)
REFERENCIAS_INTERANUALES = [
    ("empalme", "2005-12-01", 12.3, "INDEC, IPC-GBA, diciembre de 2005 (ipc_01_06.pdf)"),
    ("empalme", "2006-12-01", 9.8, "INDEC, IPC-GBA, diciembre de 2006 (ipc_01_07.pdf)"),
    ("empalme", "2016-12-01", 36.6, "BCRA, IPOM de julio de 2017, p. 9: IPCBA hasta 04/2016 y luego IPC-GBA "
                                    "(https://www.bcra.gob.ar/archivos/Pdfs/PoliticaMonetaria/IPOM_julio_2017.pdf)"),
    ("san_luis", "2011-02-01", 21.7, "BCRA, IPOM de julio de 2017, nota 27: con la serie de San Luis, 21,7% i.a. \"también fue alcanzado "
                                     "en febrero y marzo de 2011\""),
    ("san_luis", "2011-03-01", 21.7, "BCRA, IPOM de julio de 2017, nota 27 (ídem)"),
]
TOLERANCIA_PP = 0.051  # cifras publicadas con 1 decimal
MESES_CABA_A_VALIDAR = ["2012-08-01", "2014-01-01", "2016-04-01"]
API_BCRA = ("monetarias/27?desde=2006-12-01&hasta=2016-12-31&limit=3000", "api_v4_monetarias_27_2006_2016.json")

EMPALME, CONTROL = "ipc_empalmado_mensual.csv", "ipc_oficial_2007_2015_control_mensual.csv"
_COMUN = {"frecuencia": "mensual", "ajuste_estacional": "original", "precios": "no aplica", "estimados": "no",
          "lector": "lectores/ministerio_economia.py (catálogo SSPM)", "discontinuada": "no",
          "fuente_url": "https://datos.gob.ar/dataset?organization=sspm", "informe_validacion": "datos/validacion/precios/ipc_empalmado_controles.csv"}
_EMPALME = {**_COMUN, "uso": "base", "rotulo": "estimación propia", "con_reservas": "no", "tiene_revisiones": "sí: las de sus fuentes",
            "organismo": "INDEC, DPEyC de San Luis e IDECBA (vía el catálogo SSPM del Ministerio de Economía)",
            "fuente_id": "SSPM 122.2, 197.1, 193.1 y 101.3; desde 2017, ipc_nacional_mensual.csv",
            "criterio": "§6.1 Empalme del IPC: encadena las variaciones mensuales (GBA 1999, San Luis, IPCBA, GBA abril 2016, nacional), "
                        "fechas del BCRA. San Luis es una provincia chica y el IPCBA pondera más los servicios: es la mejor aproximación "
                        "disponible, no un IPC nacional"}
SERIES = [
    {"archivo": EMPALME, "columna": "ipc_empalmado_indice", "nombre": "IPC empalmado (serie larga de inflación)",
     "unidad": "índice, diciembre de 2016 = 100", "tipo": "índice", **_EMPALME},
    {"archivo": EMPALME, "columna": "ipc_empalmado_var_mensual_pct", "nombre": "IPC empalmado: variación mensual",
     "unidad": "% respecto del mes anterior", "tipo": "variación", **_EMPALME},
    {"archivo": CONTROL, "columna": "ipc_oficial_var_mensual_pct",
     "nombre": "IPC oficial del INDEC 2007-2015 (GBA y Nacional Urbano): variación mensual. NO USAR PARA ANÁLISIS",
     "unidad": "% respecto del mes anterior", "tipo": "variación", **_COMUN, "uso": "control", "rotulo": "oficial", "con_reservas": "sí",
     "discontinuada": "sí", "tiene_revisiones": "no", "organismo": "INDEC (vía el catálogo SSPM del Ministerio de Economía)",
     "fuente_id": "SSPM 122.2 (01/2007-04/2008), 96.5 (05/2008-12/2013) y 98.3 (01/2014-10/2015)",
     "criterio": "§6.1 y §10.3: IPC oficial 2007-2015 como serie de control, marcada no usar para análisis (decisión 2 del 01/12/2026). "
                 "Quiebre en 01/2014: de GBA a Nacional Urbano"},
]
AUXILIARES = {EMPALME: ["tramo"], CONTROL: ["tramo", "quiebre"]}
DEPENDE_DE = ["precios.ipc_nacional_mensual.ipc_indice"]
FORMATO = {EMPALME: "%.6f", CONTROL: "%.6f"}


def variacion(indice: pd.Series) -> pd.Series:
    return (indice / indice.shift(1) - 1) * 100


def meses(desde, hasta, todos: pd.DatetimeIndex) -> pd.DatetimeIndex:
    return todos[(todos >= (pd.Timestamp(desde) if desde else todos.min())) & (todos <= (pd.Timestamp(hasta) if hasta else todos.max()))]


def armar() -> dict:
    registros, indices = [], {}
    for clave, (distribucion, archivo, columna, _) in FUENTES.items():
        registro = ministerio_economia.descargar_distribucion(distribucion, archivo)
        registros.append(registro)
        indices[clave] = ministerio_economia.leer_columna(registro["version"], columna)
    indices["nacional"] = leer_serie("precios", "ipc_nacional_mensual.csv")["ipc_indice"]
    variaciones = {clave: variacion(serie) for clave, serie in indices.items()}

    # --- Empalme ---------------------------------------------------------------------------------------
    todos = pd.date_range(indices["gba_1999"].index.min(), indices["nacional"].index.max(), freq="MS")
    var_empalme, tramo, faltan, dif_tramos = pd.Series(index=todos, dtype=float), pd.Series(index=todos, dtype=object), [], []
    for desde, hasta, fuente in TRAMOS:
        rango = meses(desde, hasta, todos)
        if desde is None:
            rango = rango[1:]  # el primer mes no tiene variación
        valores = variaciones[fuente].reindex(rango)
        if valores.isna().any():
            faltan.append(f"{fuente}: {list(valores[valores.isna()].index.strftime('%m/%Y'))}")
        var_empalme.loc[rango] = valores
        tramo.loc[rango] = FUENTES[fuente][3] if fuente in FUENTES else "INDEC, IPC nacional base diciembre 2016 = 100"
        dif_tramos.append({"tramo": fuente, "desde": f"{rango.min():%m/%Y}", "hasta": f"{rango.max():%m/%Y}", "meses": len(rango),
                           "max_dif_empalme_vs_fuente_pp": float((var_empalme.loc[rango] - valores).abs().max())})
    tramo.iloc[0] = FUENTES["gba_1999"][3] + " (primer mes: solo el nivel)"
    factor = (1 + var_empalme.fillna(0) / 100).cumprod()
    indice = factor / factor.loc[BASE] * 100
    empalme = pd.DataFrame({"ipc_empalmado_indice": indice, "ipc_empalmado_var_mensual_pct": var_empalme, "tramo": tramo})
    empalme.index.name = "fecha"
    dif_nacional = (empalme.loc["2017":, "ipc_empalmado_indice"] - indices["nacional"].loc["2017":]).abs().max()

    # --- Control 2007-2015 --------------------------------------------------------------------------------
    filas = []
    for desde, hasta, fuente, quiebre in TRAMOS_CONTROL:
        for mes in pd.date_range(desde, hasta, freq="MS"):
            filas.append({"fecha": mes, "ipc_oficial_var_mensual_pct": variaciones[fuente].get(mes), "tramo": FUENTES[fuente][3],
                          "quiebre": quiebre if mes == pd.Timestamp(desde) else ""})
    control = pd.DataFrame(filas).set_index("fecha")
    faltan_control = control["ipc_oficial_var_mensual_pct"].isna().sum()
    solape = (variaciones["gba_1999"] - variaciones["gba_2008"]).dropna()

    # --- Validación contra el publicador original ---------------------------------------------------------------
    validacion_original = [{"tramo": t, "mes": m[:7], "medida": "variación mensual (%)", "empalme_o_fuente": round(variaciones[t].get(pd.Timestamp(m)), 4),
                            "publicado": v, "diferencia": round(variaciones[t].get(pd.Timestamp(m)) - v, 4), "fuente": f}
                           for t, m, v, f in REFERENCIAS_MENSUALES]
    registro_caba = idecba.descargar_evolucion()
    registros.append(registro_caba)
    caba_original = variacion(idecba.leer_nivel_general(registro_caba["version"]))
    for m in MESES_CABA_A_VALIDAR:
        nuestro = variaciones["caba"].get(pd.Timestamp(m))
        validacion_original.append({"tramo": "caba", "mes": m[:7], "medida": "variación mensual (%)", "empalme_o_fuente": round(nuestro, 4),
                                    "publicado": None, "diferencia": round(nuestro - caba_original.get(pd.Timestamp(m)), 4),
                                    "fuente": "IDECBA, banco de datos (Evol_gral_estac_reg_resto.xlsx). Va solo la diferencia: Ley 6724"})
    validacion_original = pd.DataFrame(validacion_original)
    tramo_caba = meses("2012-08-01", "2016-04-01", todos)
    dif_caba = (variaciones["caba"].reindex(tramo_caba) - caba_original.reindex(tramo_caba)).abs().max()
    interanual = {"empalme": empalme["ipc_empalmado_indice"].pct_change(12) * 100, "san_luis": indices["san_luis"].pct_change(12) * 100}
    validacion_interanual = pd.DataFrame([{"serie": s, "mes": m[:7], "calculado": round(interanual[s].get(pd.Timestamp(m)), 3), "publicado": v,
                                           "diferencia": round(interanual[s].get(pd.Timestamp(m)) - v, 3), "fuente": f}
                                          for s, m, v, f in REFERENCIAS_INTERANUALES])

    # --- Serie 7931 del BCRA (variable 27) ----------------------------------------------------------------------
    registro_bcra = bcra.descargar_api(*API_BCRA)
    registros.append(registro_bcra)
    detalle = bcra.leer_api(registro_bcra)["results"][0]["detalle"]
    serie_bcra = pd.Series({pd.Timestamp(d["fecha"]).replace(day=1): float(d["valor"]) for d in detalle}).sort_index()
    comparacion_bcra = []
    for mes, valor in serie_bcra.loc["2007-01-01":"2016-12-01"].items():
        if mes <= pd.Timestamp("2015-10-01"):
            contra, que = control["ipc_oficial_var_mensual_pct"].get(mes), "serie de control (el BCRA usa el IPC del INDEC)"
        elif mes <= pd.Timestamp("2016-01-01"):
            contra, que = empalme.loc[mes, "ipc_empalmado_var_mensual_pct"], "empalme (el BCRA y el empalme usan el IPC de la Ciudad)"
        elif mes <= pd.Timestamp("2016-04-01"):
            contra, que = empalme.loc[mes, "ipc_empalmado_var_mensual_pct"], "empalme: fuente distinta (el BCRA usa San Luis, el empalme la Ciudad)"
        else:
            contra, que = empalme.loc[mes, "ipc_empalmado_var_mensual_pct"], "empalme (el BCRA y el empalme usan el IPC-GBA del INDEC)"
        comparacion_bcra.append({"mes": f"{mes:%Y-%m}", "bcra_27": valor, "comparado": round(contra, 4), "diferencia": round(valor - contra, 4),
                                 "comparado_con": que,
                                 "san_luis": round(variaciones["san_luis"].get(mes), 4) if pd.Timestamp("2016-02-01") <= mes <= pd.Timestamp("2016-04-01") else None})
    comparacion_bcra = pd.DataFrame(comparacion_bcra)
    misma_fuente = comparacion_bcra[~comparacion_bcra["comparado_con"].str.contains("fuente distinta")]
    distinta = comparacion_bcra[comparacion_bcra["comparado_con"].str.contains("fuente distinta")]
    fuera = misma_fuente[misma_fuente["diferencia"].abs() > TOLERANCIA_PP]
    san_luis_bcra = (distinta["bcra_27"] - distinta["san_luis"]).abs().max()
    # Qué usa el BCRA en 2007-10/2015 (decisión 3): se compara con las tres candidatas
    candidatas = []
    for nombre, serie, desde in (("IPC oficial del INDEC (serie de control)", control["ipc_oficial_var_mensual_pct"], "2007-01-01"),
                                 ("San Luis", variaciones["san_luis"], "2007-01-01"), ("IPCBA", variaciones["caba"], "2012-08-01")):
        dif = (serie_bcra.loc[desde:"2015-10-01"] - serie.loc[desde:"2015-10-01"]).dropna()
        candidatas.append(f"{nombre} ({pd.Timestamp(desde):%m/%Y}-10/2015, {len(dif)} meses): diferencia media {dif.abs().mean():.3f} p.p., "
                          f"máxima {dif.abs().max():.3f}, fuera de 0,05: {int((dif.abs() > TOLERANCIA_PP).sum())}")

    esperado = pd.date_range(todos.min(), todos.max(), freq="MS")
    controles = pd.DataFrame([
        {"control": "Cada tramo tiene todos sus meses en su fuente", "estado": "OK" if not faltan else "REVISAR",
         "detalle": "; ".join(faltan) if faltan else "; ".join(f"{d['tramo']}: {d['desde']} a {d['hasta']} ({d['meses']} meses)" for d in dif_tramos)},
        {"control": "Empalme: meses completos y sin repetir, también en los cambios de tramo", "estado": "OK" if esperado.equals(empalme.index)
         and empalme["ipc_empalmado_var_mensual_pct"].iloc[1:].notna().all() else "REVISAR", "detalle": f"{todos.min():%m/%Y} a {todos.max():%m/%Y}"},
        {"control": "Empalme: la variación mensual de cada tramo es igual a la de su fuente", "estado": "OK" if max(d["max_dif_empalme_vs_fuente_pp"] for d in dif_tramos) == 0 else "REVISAR",
         "detalle": f"máxima diferencia {max(d['max_dif_empalme_vs_fuente_pp'] for d in dif_tramos)} p.p."},
        {"control": "Empalme: desde 01/2017, índice = IPC nacional del INDEC (diciembre 2016 = 100)", "estado": "OK" if dif_nacional < 1e-6 else "REVISAR",
         "detalle": f"máxima diferencia {dif_nacional:.2e}"},
        {"control": "Serie de control 2007-2015: todos los meses", "estado": "OK" if faltan_control == 0 else "REVISAR",
         "detalle": f"01/2007 a 10/2015; faltan {faltan_control}"},
        {"control": "IPC-GBA base 1999 contra base abril 2008 en los meses comunes (el INDEC las encadenó)", "estado": "EVIDENCIA",
         "detalle": f"{len(solape)} meses; máxima diferencia de la variación {solape.abs().max():.4f} p.p."},
        {"control": "Publicador original: INDEC (12/2005, 12/2006 y 05 a 12/2016) e IDECBA (3 meses; todo el tramo 08/2012-04/2016)",
         "estado": "OK" if validacion_original["diferencia"].abs().max() <= TOLERANCIA_PP and dif_caba < 1e-6 else "DIFERENCIAS",
         "detalle": f"máxima diferencia {validacion_original['diferencia'].abs().max():.4f} p.p.; IDECBA contra el catálogo SSPM en todo el tramo: {dif_caba:.2e}. "
                    "San Luis: su sitio publica informes desde 2016, sin la serie 2007-2012"},
        {"control": "Inflación interanual publicada (INDEC 2005 y 2006; IPOM de julio de 2017: 12/2016 y San Luis 02-03/2011)",
         "estado": "OK" if validacion_interanual["diferencia"].abs().max() <= TOLERANCIA_PP else "DIFERENCIAS",
         "detalle": "; ".join(f"{f.serie} {f.mes}: {f.calculado} contra {f.publicado}" for f in validacion_interanual.itertuples())},
        {"control": "Serie 7931 del BCRA (variable 27), meses en que usa la misma fuente (01/2007-01/2016 y 05-12/2016)",
         "estado": "OK" if fuera.empty else "DIFERENCIAS",
         "detalle": f"{len(misma_fuente)} meses; fuera de 0,05 p.p.: {len(fuera)}" + (f" ({list(fuera['mes'])})" if len(fuera) else "")},
        {"control": "Serie 7931 del BCRA, 2007-10/2015: qué serie usa (contra el IPC oficial, San Luis y la Ciudad)", "estado": "EVIDENCIA",
         "detalle": "; ".join(candidatas)},
        {"control": "Serie 7931 del BCRA, 02-04/2016 (el BCRA usa San Luis; el empalme, la Ciudad)", "estado": "EVIDENCIA",
         "detalle": "; ".join(f"{f.mes}: BCRA {f.bcra_27}, empalme {f.comparado}, San Luis {f.san_luis}" for f in distinta.itertuples())
                    + f". BCRA contra San Luis del catálogo: máxima diferencia {san_luis_bcra:.3f} p.p."},
    ])
    return {"series": {EMPALME: empalme, CONTROL: control}, "controles": controles,
            "validacion": {"ipc_empalmado_tramos.csv": (pd.DataFrame(dif_tramos), {"index": False}),
                           "ipc_empalmado_vs_original.csv": (validacion_original, {"index": False}),
                           "ipc_empalmado_interanual_vs_publicado.csv": (validacion_interanual, {"index": False}),
                           "ipc_empalmado_vs_bcra_7931.csv": (comparacion_bcra, {"index": False})},
            "registros": registros}
