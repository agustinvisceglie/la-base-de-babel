"""
Bloque 2, energía: descomposición de la variación del saldo energético en efecto precio y efecto cantidad.

Qué hace (Paso 3d; criterios, sección 2: método IARAF/INDEC; decisión 1 del 01/12/2026):
    - Método B (base): cada mes contra el mismo mes del año anterior, con el índice de precios mensual
      del INDEC de cada flujo (exportaciones de CyE e importaciones de CyL):
          p = IP(t) / IP(t-12)                         (índice de Paasche del INDEC)
          F(t) / p = valor de t a precios de t-12
          efecto precio   = F(t) - F(t) / p            (cambio de precios, a cantidades de t)
          efecto cantidad = F(t) / p - F(t-12)         (cambio de cantidades, a precios de t-12)
      Sobre el saldo: efecto precio = precio de CyE - precio de CyL; efecto cantidad = cantidad de CyE -
      cantidad de CyL; la suma es exactamente la variación del saldo (sin residuo). Es la fórmula del
      cuadro 8 del informe de índices de precios y cantidades del INDEC ("a precios de igual período
      del año anterior"), aplicada a CyE y CyL. Años y acumulados = suma de los meses.
    - Método C (control): lo mismo con trimestres (valores trimestrales y el índice trimestral del INDEC).
    - Validación obligatoria (datos/validacion/energia/precio_cantidad_vs_iaraf_2025.csv): 2025 contra el
      IARAF (efecto precio -628 y efecto cantidad +2.713 millones de USD; exportaciones -1.222 y +2.591;
      importaciones, ahorro de 593 por precio y de 123 por cantidad), con cuatro variantes para separar
      método de revisiones: B con los datos vigentes, B con la primera publicación de cada mes (valores
      y variación de precios del informe del ICA de cada mes), el acumulado que publicó el INDEC el
      20/01/2026 (cuadro de variaciones del acumulado, con los valores de ese informe) y C con los datos
      vigentes. Si no cierra, el control queda en DIFERENCIAS y se explica en el informe; no se ajusta nada.

Fuentes: datos/series/sector_externo/ica_mensual.csv (CyE y CyL, ICA del INDEC) e
    indices_comercio_{mensual,trimestral}.csv; para las variantes de primera publicación, los Excel de
    cuadros de los informes del ICA de febrero de 2025 a enero de 2026 (lectores/indec.py).
Genera (lo escribe actualizar.py): datos/series/energia/precio_cantidad_*.csv y
    datos/validacion/energia/precio_cantidad_*.csv.
"""

from __future__ import annotations

import pandas as pd

from comun.catalogo import leer_serie
from lectores import indec

# IARAF (N. Argañaraz), balanza energética 2025, citado por mercado.com.ar
# (https://mercado.com.ar/economia-y-politica/la-balanza-energetica-explica-el-70-del-superavit-comercial-argentino-en-2025).
# El informe original no se encontró en iaraf.org (Paso 3d-1). Efectos sobre el saldo, millones de USD.
IARAF_2025 = {"expo_precio": -1222.0, "expo_cantidad": 2591.0, "impo_precio": 593.0, "impo_cantidad": 123.0,
              "saldo_precio": -628.0, "saldo_cantidad": 2713.0, "var_saldo": 2085.0}
TOLERANCIA_IARAF_MUSD = 5.0  # el IARAF publica millones enteros
INFORMES_2025 = (pd.Timestamp("2025-02-01"), pd.Timestamp("2026-01-31"))  # informes con los datos de 2025
INFORME_ANUAL_2025 = pd.Timestamp("2026-01-20")

COLUMNAS = {
    "efecto_precio_expo_cye_musd": "Efecto precio sobre las exportaciones de CyE",
    "efecto_cantidad_expo_cye_musd": "Efecto cantidad sobre las exportaciones de CyE",
    "efecto_precio_impo_cyl_musd": "Efecto precio sobre las importaciones de CyL",
    "efecto_cantidad_impo_cyl_musd": "Efecto cantidad sobre las importaciones de CyL",
    "efecto_precio_saldo_musd": "Efecto precio sobre el saldo energético (CyE - CyL)",
    "efecto_cantidad_saldo_musd": "Efecto cantidad sobre el saldo energético (CyE - CyL)",
    "variacion_saldo_musd": "Variación interanual del saldo energético (CyE - CyL)",
}
_COMUN = {"unidad": "millones de USD corrientes (variación contra el mismo período del año anterior)", "tipo": "variación",
          "precios": "corrientes", "ajuste_estacional": "original", "organismo": "INDEC", "rotulo": "estimación propia",
          "fuente_url": "https://www.indec.gob.ar/Nivel4/Tema/3/2/41", "lector": "lectores/indec.py",
          "criterio": "§2 Precio contra cantidad, método IARAF/INDEC (cuadro 8 del informe de índices), método B mensual (decisión del 01/12/2026)",
          "estimados": "cálculo propio con índices oficiales del INDEC (no es un dato publicado por rubro)",
          "tiene_revisiones": "sí: el ICA y los índices se revisan", "discontinuada": "no", "con_reservas": "no",
          "informe_validacion": "datos/validacion/energia/precio_cantidad_vs_iaraf_2025.csv"}
SERIES = []
for _archivo, _frecuencia, _uso, _que in (("precio_cantidad_mensual.csv", "mensual", "base", "cada mes contra el mismo mes del año anterior"),
                                          ("precio_cantidad_anual.csv", "anual", "base", "suma de los 12 meses (años completos)"),
                                          ("precio_cantidad_acumulado.csv", "anual", "base", "suma de enero al último mes con dato del año en curso, para cada año"),
                                          ("precio_cantidad_trimestral.csv", "trimestral", "control", "método C: cada trimestre contra el mismo del año anterior")):
    for _columna, _nombre in COLUMNAS.items():
        SERIES.append({"archivo": _archivo, "columna": _columna, "frecuencia": _frecuencia, "uso": _uso,
                       "nombre": f"{_nombre} ({_que})",
                       "fuente_id": "datos/series/sector_externo/ica_mensual.csv e indices_comercio_mensual.csv" if _uso == "base"
                       else "datos/series/sector_externo/ica_mensual.csv e indices_comercio_trimestral.csv", **_COMUN})
AUXILIARES = {"precio_cantidad_acumulado.csv": ["hasta_mes"]}
DEPENDE_DE = ["sector_externo.ica_mensual.expo_cye_musd", "sector_externo.ica_mensual.impo_cyl_musd",
              "sector_externo.indices_comercio_mensual.expo_cye_precio_indice",
              "sector_externo.indices_comercio_mensual.impo_cyl_precio_indice",
              "sector_externo.indices_comercio_trimestral.expo_cye_precio_indice",
              "sector_externo.indices_comercio_trimestral.impo_cyl_precio_indice"]
FORMATO = {archivo: "%.6f" for archivo in ("precio_cantidad_mensual.csv", "precio_cantidad_anual.csv",
                                           "precio_cantidad_acumulado.csv", "precio_cantidad_trimestral.csv")}


def efectos(valor: pd.Series, precio: pd.Series, rezago: int) -> pd.DataFrame:
    """Efecto precio y efecto cantidad de un flujo: cada período contra el de `rezago` períodos antes."""
    relativo = precio / precio.shift(rezago)
    a_precios_anteriores = valor / relativo
    return pd.DataFrame({"precio": valor - a_precios_anteriores, "cantidad": a_precios_anteriores - valor.shift(rezago)})


def descomponer(expo: pd.Series, impo: pd.Series, precio_expo: pd.Series, precio_impo: pd.Series, rezago: int) -> pd.DataFrame:
    e, m = efectos(expo, precio_expo, rezago), efectos(impo, precio_impo, rezago)
    tabla = pd.DataFrame({
        "efecto_precio_expo_cye_musd": e["precio"], "efecto_cantidad_expo_cye_musd": e["cantidad"],
        "efecto_precio_impo_cyl_musd": m["precio"], "efecto_cantidad_impo_cyl_musd": m["cantidad"],
    })
    tabla["efecto_precio_saldo_musd"] = tabla["efecto_precio_expo_cye_musd"] - tabla["efecto_precio_impo_cyl_musd"]
    tabla["efecto_cantidad_saldo_musd"] = tabla["efecto_cantidad_expo_cye_musd"] - tabla["efecto_cantidad_impo_cyl_musd"]
    saldo = expo - impo
    tabla["variacion_saldo_musd"] = saldo - saldo.shift(rezago)
    return tabla.dropna(how="all")


def resumen(nombre: str, expo_precio, expo_cantidad, impo_precio, impo_cantidad) -> dict:
    """Fila de la tabla de validación, con los efectos de las importaciones sobre el saldo (signo IARAF)."""
    return {"variante": nombre, "expo_precio": expo_precio, "expo_cantidad": expo_cantidad,
            "impo_precio": -impo_precio, "impo_cantidad": -impo_cantidad,
            "saldo_precio": expo_precio - impo_precio, "saldo_cantidad": expo_cantidad - impo_cantidad,
            "var_saldo": expo_precio + expo_cantidad - impo_precio - impo_cantidad}


def primera_publicacion_2025() -> tuple[pd.DataFrame, dict, list[dict]]:
    """Con los informes del ICA de febrero de 2025 a enero de 2026: para cada mes de 2025, los valores de
    CyE y CyL del mes y del mismo mes de 2024 y la variación de precios publicada (primera publicación);
    y el acumulado anual del informe del 20/01/2026 (valores y variación de precios del acumulado)."""
    informes, registros = indec.listar_informes_ica("listado_informes_ica.html")
    elegidos = informes[(informes["fecha_publicacion"] >= INFORMES_2025[0]) & (informes["fecha_publicacion"] <= INFORMES_2025[1])]
    filas, anual = [], None
    for informe in elegidos.itertuples():
        ruta, registro = indec.descargar_archivo(informe.url_cuadros)
        registros.append(registro)
        cuadro = indec.leer_cuadro_rubros_usos(ruta)
        variaciones = indec.leer_variaciones_precio_cantidad(ruta)
        filas.append({"informe": informe.fecha_publicacion, "mes": cuadro["mes"], "hojas_valores": f"{cuadro['hojas']['expo']} y {cuadro['hojas']['impo']}",
                      "hoja_variaciones": variaciones["hojas"]["mes"],
                      "expo_cye": cuadro["mes_actual"]["expo_cye"], "expo_cye_anio_anterior": cuadro["mes_anterior"]["expo_cye"],
                      "impo_cyl": cuadro["mes_actual"]["impo_cyl"], "impo_cyl_anio_anterior": cuadro["mes_anterior"]["impo_cyl"],
                      "precio_cye_pct": variaciones["mes"]["cye"]["precio_pct"], "precio_cyl_pct": variaciones["mes"]["cyl"]["precio_pct"]})
        if informe.fecha_publicacion == INFORME_ANUAL_2025:
            anual = {"informe": informe.fecha_publicacion, "hoja_variaciones": variaciones["hojas"]["acumulado"],
                     "periodo": variaciones["acumulado"]["periodo"],
                     "expo_cye": cuadro["acumulado"]["actual"]["expo_cye"], "expo_cye_anio_anterior": cuadro["acumulado"]["anterior"]["expo_cye"],
                     "impo_cyl": cuadro["acumulado"]["actual"]["impo_cyl"], "impo_cyl_anio_anterior": cuadro["acumulado"]["anterior"]["impo_cyl"],
                     "precio_cye_pct": variaciones["acumulado"]["cye"]["precio_pct"], "precio_cyl_pct": variaciones["acumulado"]["cyl"]["precio_pct"]}
    tabla = pd.DataFrame(filas)
    for flujo, precio in (("expo_cye", "precio_cye_pct"), ("impo_cyl", "precio_cyl_pct")):
        a_precios_anteriores = tabla[flujo] / (1 + tabla[precio] / 100)
        tabla[f"efecto_precio_{flujo}"] = tabla[flujo] - a_precios_anteriores
        tabla[f"efecto_cantidad_{flujo}"] = a_precios_anteriores - tabla[f"{flujo}_anio_anterior"]
    return tabla, anual, registros


def validacion_iaraf(mensual: pd.DataFrame, trimestral: pd.DataFrame, primera: pd.DataFrame, anual: dict) -> pd.DataFrame:
    def de_tabla(nombre, tabla):
        t = tabla.loc["2025"].sum()
        return resumen(nombre, t["efecto_precio_expo_cye_musd"], t["efecto_cantidad_expo_cye_musd"],
                       t["efecto_precio_impo_cyl_musd"], t["efecto_cantidad_impo_cyl_musd"])
    filas = [de_tabla("B: mensual, datos vigentes (la base)", mensual),
             resumen(f"B: mensual, primera publicación de cada mes ({len(primera)} informes del ICA)",
                     primera["efecto_precio_expo_cye"].sum(), primera["efecto_cantidad_expo_cye"].sum(),
                     primera["efecto_precio_impo_cyl"].sum(), primera["efecto_cantidad_impo_cyl"].sum())]
    if anual is not None:
        x_prev = anual["expo_cye"] / (1 + anual["precio_cye_pct"] / 100)
        m_prev = anual["impo_cyl"] / (1 + anual["precio_cyl_pct"] / 100)
        filas.append(resumen(f"INDEC: acumulado 2025 publicado el {anual['informe']:%d/%m/%Y} (cuadro {anual['hoja_variaciones']}), valores de ese informe",
                             anual["expo_cye"] - x_prev, x_prev - anual["expo_cye_anio_anterior"],
                             anual["impo_cyl"] - m_prev, m_prev - anual["impo_cyl_anio_anterior"]))
    filas.append(de_tabla("C: trimestral, datos vigentes (control)", trimestral))
    tabla = pd.DataFrame(filas)
    iaraf = {"variante": "IARAF (referencia)", **IARAF_2025}
    tabla = pd.concat([tabla, pd.DataFrame([iaraf])], ignore_index=True)
    for clave in ("saldo_precio", "saldo_cantidad", "expo_precio", "expo_cantidad", "impo_precio", "impo_cantidad"):
        tabla[f"dif_{clave}_vs_iaraf"] = tabla[clave] - IARAF_2025[clave]
    return tabla


def armar() -> dict:
    ica = leer_serie("sector_externo", "ica_mensual.csv")
    indices = leer_serie("sector_externo", "indices_comercio_mensual.csv")
    indices_trim = leer_serie("sector_externo", "indices_comercio_trimestral.csv")
    expo, impo = ica["expo_cye_musd"], ica["impo_cyl_musd"]

    mensual = descomponer(expo, impo, indices["expo_cye_precio_indice"], indices["impo_cyl_precio_indice"], 12)
    ultimo_mes = mensual.index.max()
    completos = mensual.groupby(mensual.index.year).filter(lambda g: len(g) == 12)
    anual = completos.groupby(completos.index.year).sum()
    anual.index.name = "anio"
    acumulado = mensual[mensual.index.month <= ultimo_mes.month]
    acumulado = acumulado.groupby(acumulado.index.year).sum()
    acumulado.index.name = "anio"
    acumulado.insert(0, "hasta_mes", ultimo_mes.month)

    trimestres = ica[["expo_cye_musd", "impo_cyl_musd"]].resample("QS").agg(["sum", "count"])
    completos_trim = trimestres[(trimestres[("expo_cye_musd", "count")] == 3)]
    trimestral = descomponer(completos_trim[("expo_cye_musd", "sum")], completos_trim[("impo_cyl_musd", "sum")],
                             indices_trim["expo_cye_precio_indice"], indices_trim["impo_cyl_precio_indice"], 4)
    trimestral = trimestral.loc[trimestral.index.isin(indices_trim.index)].dropna()

    primera, anual_2025, registros = primera_publicacion_2025()
    iaraf = validacion_iaraf(mensual, trimestral, primera, anual_2025)
    base = iaraf.iloc[0]
    dif = max(abs(base["dif_saldo_precio_vs_iaraf"]), abs(base["dif_saldo_cantidad_vs_iaraf"]))

    identidad = (mensual["efecto_precio_saldo_musd"] + mensual["efecto_cantidad_saldo_musd"] - mensual["variacion_saldo_musd"]).abs().max()
    consistencia = (expo / expo.shift(12) / (indices["expo_cye_valor_indice"] / indices["expo_cye_valor_indice"].shift(12)) - 1).abs()
    anuales_c = trimestral.groupby(trimestral.index.year).filter(lambda g: len(g) == 4)
    anuales_c = anuales_c.groupby(anuales_c.index.year).sum()
    comparacion_b_c = anual[["efecto_precio_saldo_musd", "efecto_cantidad_saldo_musd"]].join(
        anuales_c[["efecto_precio_saldo_musd", "efecto_cantidad_saldo_musd"]], rsuffix="_metodo_c", how="inner")
    comparacion_b_c["dif_precio_b_menos_c"] = comparacion_b_c["efecto_precio_saldo_musd"] - comparacion_b_c["efecto_precio_saldo_musd_metodo_c"]
    controles = pd.DataFrame([
        {"control": "Efecto precio + efecto cantidad = variación del saldo (cada mes)", "estado": "OK" if identidad < 1e-6 else "REVISAR",
         "detalle": f"máxima diferencia {identidad:.2e} millones de USD"},
        {"control": "Serie mensual completa (sin meses faltantes desde 01/2005)",
         "estado": "OK" if mensual.loc["2005":].isna().sum().sum() == 0 else "REVISAR",
         "detalle": f"01/2005 a {ultimo_mes:%m/%Y}; acumulado del año en curso: enero a {ultimo_mes:%m/%Y}"},
        {"control": "Variación interanual del valor: ICA (CyE) contra índice de valor del INDEC",
         "estado": "EVIDENCIA", "detalle": f"máxima diferencia relativa {consistencia.max():.2e} (la serie de valor del índice y el ICA no son idénticos)"},
        {"control": "Validación 2025 contra el IARAF (efecto precio -628 y cantidad +2.713)",
         "estado": "OK" if dif <= TOLERANCIA_IARAF_MUSD else "DIFERENCIAS",
         "detalle": f"método B vigente: precio {base['saldo_precio']:.1f} y cantidad {base['saldo_cantidad']:.1f} "
                    f"(diferencias {base['dif_saldo_precio_vs_iaraf']:+.1f} y {base['dif_saldo_cantidad_vs_iaraf']:+.1f}); "
                    "ver precio_cantidad_vs_iaraf_2025.csv (cuatro variantes)"},
        {"control": "Método B (mensual) contra método C (trimestral), años completos",
         "estado": "EVIDENCIA", "detalle": f"máxima diferencia del efecto precio {comparacion_b_c['dif_precio_b_menos_c'].abs().max():.1f} millones de USD"},
    ])
    return {
        "series": {"precio_cantidad_mensual.csv": mensual.loc["2005":], "precio_cantidad_anual.csv": anual,
                   "precio_cantidad_acumulado.csv": acumulado, "precio_cantidad_trimestral.csv": trimestral},
        "controles": controles,
        "validacion": {"precio_cantidad_vs_iaraf_2025.csv": (iaraf, {"index": False, "float_format": "%.3f"}),
                       "precio_cantidad_primera_publicacion_2025.csv": (primera, {"index": False, "float_format": "%.6f"}),
                       "precio_cantidad_metodo_b_vs_c.csv": (comparacion_b_c, {"float_format": "%.3f"})},
        "registros": registros,
    }
