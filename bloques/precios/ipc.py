"""
Bloque 3, precios: índice de precios al consumidor (IPC) del INDEC, cobertura nacional, nivel general.

Qué hace (Paso 3d para el nivel general nacional; Paso 5 para el resto, decisión 6 del 01/12/2026):
    - Serie mensual desde 12/2016 (base diciembre de 2016 = 100): índice, variación mensual y
      variación interanual, tal como las publica el INDEC.
    - Paso 5: el IPC completo del mismo archivo, por región (Nacional, GBA, Pampeana, Noreste, Noroeste,
      Cuyo y Patagonia): índice del nivel general, de las 12 divisiones COICOP, de las categorías
      (estacional, núcleo y regulados) y de bienes y servicios. Un archivo por región
      (ipc_aperturas_<region>_mensual.csv), solo índices: las variaciones se calculan del índice (el
      control verifica que coincidan con las publicadas).
    - Controles: meses sin faltantes; la variación mensual publicada coincide con la del índice.
    - Validación: el último mes contra el texto de la página del IPC del INDEC ("registró en <mes>
      una variación de X% con relación al mes anterior").

Fuente: INDEC, https://www.indec.gob.ar/ftp/cuadros/economia/serie_ipc_divisiones.csv (página
    https://www.indec.gob.ar/Nivel4/Tema/3/5/31). Licencia CC BY-SA 4.0.
Genera (lo escribe actualizar.py): datos/series/precios/ipc_nacional_mensual.csv y datos/validacion/precios/ipc_*.csv.
"""

from __future__ import annotations

import re

import pandas as pd

from comun.descargas import descargar_condicional, leer_bytes
from lectores import indec, indec_cuentas

PAGINA_IPC = indec.URL_INDEC + "/Nivel4/Tema/3/5/31"
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
_COMUN = {"frecuencia": "mensual", "ajuste_estacional": "original", "uso": "base", "organismo": "INDEC", "rotulo": "oficial",
          "fuente_id": "serie_ipc_divisiones.csv, código 0 (nivel general), región Nacional",
          "fuente_url": "https://www.indec.gob.ar/Nivel4/Tema/3/5/31", "lector": "lectores/indec_cuentas.py",
          "criterio": "§24.2 (insumo del PIB nominal estimado) y §6 (IPC oficial desde 12/2016; el empalme va en el Paso 5)",
          "estimados": "no", "tiene_revisiones": "no", "discontinuada": "no", "con_reservas": "no",
          "informe_validacion": "datos/validacion/precios/ipc_vs_texto_indec.csv"}
SERIES = [
    {"archivo": "ipc_nacional_mensual.csv", "columna": "ipc_indice", "nombre": "IPC nacional, nivel general",
     "unidad": "índice, diciembre de 2016 = 100", "tipo": "índice", "precios": "no aplica", **_COMUN},
    {"archivo": "ipc_nacional_mensual.csv", "columna": "ipc_var_mensual_pct", "nombre": "IPC nacional, nivel general: variación mensual",
     "unidad": "% respecto del mes anterior", "tipo": "variación", "precios": "no aplica", **_COMUN},
    {"archivo": "ipc_nacional_mensual.csv", "columna": "ipc_var_interanual_pct", "nombre": "IPC nacional, nivel general: variación interanual",
     "unidad": "% respecto del mismo mes del año anterior", "tipo": "variación", "precios": "no aplica", **_COMUN},
]
TOLERANCIA_REDONDEO_PP = 0.051  # el INDEC publica las variaciones con 1 decimal
REGIONES = {"Nacional": "nacional", "GBA": "gba", "Pampeana": "pampeana", "Noreste": "noreste", "Noroeste": "noroeste",
            "Cuyo": "cuyo", "Patagonia": "patagonia"}
APERTURAS = {  # código del INDEC: (columna, nombre)
    "0": ("nivel_general", "nivel general"),
    "01": ("d01_alimentos_bebidas_no_alcoholicas", "Alimentos y bebidas no alcohólicas"),
    "02": ("d02_bebidas_alcoholicas_tabaco", "Bebidas alcohólicas y tabaco"),
    "03": ("d03_prendas_vestir_calzado", "Prendas de vestir y calzado"),
    "04": ("d04_vivienda_agua_electricidad_gas", "Vivienda, agua, electricidad, gas y otros combustibles"),
    "05": ("d05_equipamiento_mantenimiento_hogar", "Equipamiento y mantenimiento del hogar"),
    "06": ("d06_salud", "Salud"),
    "07": ("d07_transporte", "Transporte"),
    "08": ("d08_comunicacion", "Comunicación"),
    "09": ("d09_recreacion_cultura", "Recreación y cultura"),
    "10": ("d10_educacion", "Educación"),
    "11": ("d11_restaurantes_hoteles", "Restaurantes y hoteles"),
    "12": ("d12_bienes_servicios_varios", "Bienes y servicios varios"),
    "Estacional": ("cat_estacional", "categoría Estacionales"),
    "Núcleo": ("cat_nucleo", "categoría Núcleo"),
    "Regulados": ("cat_regulados", "categoría Regulados"),
    "B": ("bienes", "Bienes"),
    "S": ("servicios", "Servicios"),
}
for _region, _slug in REGIONES.items():
    for _codigo, (_columna, _nombre) in APERTURAS.items():
        SERIES.append({"archivo": f"ipc_aperturas_{_slug}_mensual.csv", "columna": f"{_columna}_indice",
                       "nombre": f"IPC, región {_region}: {_nombre}", "unidad": "índice, diciembre de 2016 = 100", "tipo": "índice",
                       "precios": "no aplica", **{**_COMUN, "fuente_id": f"serie_ipc_divisiones.csv, código {_codigo}, región {_region}",
                                                   "criterio": "§6 IPC oficial del INDEC desde 12/2016 (Paso 5, decisión 6 del 01/12/2026)",
                                                   "informe_validacion": "datos/validacion/precios/ipc_controles.csv"}})
FORMATO = {"ipc_nacional_mensual.csv": "%.4f", **{f"ipc_aperturas_{s}_mensual.csv": "%.4f" for s in REGIONES.values()}}


def aperturas(largo: pd.DataFrame) -> tuple[dict, list[dict]]:
    """Un archivo por región con el índice de cada apertura; y los controles de completitud y de que la
    variación mensual publicada coincida con la del índice (redondeo a 1 decimal)."""
    archivos, controles = {}, []
    faltan_codigos = sorted(set(APERTURAS) - set(largo["codigo"]))
    sobran_codigos = sorted(set(largo["codigo"]) - set(APERTURAS))
    controles.append({"control": "Aperturas del archivo = las 18 esperadas (nivel general, 12 divisiones, 3 categorías, bienes y servicios)",
                      "estado": "OK" if not faltan_codigos and not sobran_codigos and set(largo["region"]) == set(REGIONES) else "REVISAR",
                      "detalle": f"faltan {faltan_codigos}; sobran {sobran_codigos}; regiones {sorted(set(largo['region']))}"})
    dif_maxima, incompletas, casos = 0.0, [], []
    for region, slug in REGIONES.items():
        de_region = largo[largo["region"] == region]
        indices = de_region.pivot(index="fecha", columns="codigo", values="indice").reindex(columns=list(APERTURAS))
        tabla = indices.rename(columns={c: f"{col}_indice" for c, (col, _) in APERTURAS.items()})
        tabla.index.name = "fecha"
        esperado = pd.date_range(tabla.index.min(), tabla.index.max(), freq="MS")
        if not esperado.equals(tabla.index) or tabla.isna().any().any():
            incompletas.append(region)
        publicada = de_region.pivot(index="fecha", columns="codigo", values="var_mensual_pct").reindex(columns=list(APERTURAS))
        calculada = indices.pct_change(fill_method=None) * 100
        diferencia = (calculada - publicada).abs()
        dif_maxima = max(dif_maxima, float(diferencia.max().max()))
        for (fecha, codigo), valor in diferencia.stack().items():
            if valor > TOLERANCIA_REDONDEO_PP:
                casos.append(f"{fecha:%m/%Y} {region} {codigo}: publicada {publicada.loc[fecha, codigo]}, índice {calculada.loc[fecha, codigo]:.3f}")
        archivos[f"ipc_aperturas_{slug}_mensual.csv"] = tabla
    controles.append({"control": "Aperturas: meses completos y sin vacíos en las 7 regiones", "estado": "OK" if not incompletas else "REVISAR",
                      "detalle": f"regiones con faltantes: {incompletas}" if incompletas else
                                 f"{largo['fecha'].min():%m/%Y} a {largo['fecha'].max():%m/%Y}"})
    # La base guarda el índice, no la variación publicada. Una mala lectura (columnas corridas) daría muchas
    # diferencias o diferencias grandes: eso frena. Las diferencias aisladas son de la fuente y se listan.
    mala_lectura = dif_maxima > 0.5 or len(casos) > 10
    controles.append({"control": "Aperturas: variación mensual publicada contra variación del índice (lectura del archivo)",
                      "estado": "REVISAR" if mala_lectura else "OK",
                      "detalle": f"máxima diferencia {dif_maxima:.3f} p.p.; casos por encima del redondeo: {len(casos)} "
                                 "(frena con alguna diferencia mayor a 0,5 p.p. o más de 10 casos)"})
    controles.append({"control": "Aperturas: meses en que el INDEC publica una variación que no sale de su propio índice",
                      "estado": "EVIDENCIA", "detalle": "; ".join(casos) if casos else "ninguno"})
    return archivos, controles


def armar() -> dict:
    ruta, registro = indec.descargar_archivo(indec_cuentas.URL_IPC)
    leido = indec_cuentas.leer_ipc_nacional(ruta)
    archivos_aperturas, controles_aperturas = aperturas(indec_cuentas.leer_ipc_aperturas(ruta))
    dif_nacional = (archivos_aperturas["ipc_aperturas_nacional_mensual.csv"]["nivel_general_indice"] - leido["indice"]).abs().max()
    controles_aperturas.append({"control": "Nivel general nacional de las aperturas = ipc_nacional_mensual.csv",
                                "estado": "OK" if dif_nacional < 1e-9 else "REVISAR", "detalle": f"máxima diferencia {dif_nacional:.2e}"})
    tabla = leido.rename(columns={"indice": "ipc_indice", "var_mensual_pct": "ipc_var_mensual_pct",
                                  "var_interanual_pct": "ipc_var_interanual_pct"})
    calculada = (tabla["ipc_indice"] / tabla["ipc_indice"].shift(1) - 1) * 100
    dif = (calculada - tabla["ipc_var_mensual_pct"]).abs().max()

    pagina = descargar_condicional(PAGINA_IPC, "indec", "pagina_ipc.html")
    texto = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", leer_bytes(pagina["version"]).read().decode("utf-8", errors="replace")))
    encontrado = re.search(r"registró en (\w+) una variación de (-?[\d,]+)% con relación al mes anterior", texto)
    ultimo = tabla.index.max()
    filas = []
    if encontrado:
        filas.append({"mes_del_texto": encontrado.group(1), "variacion_texto_pct": float(encontrado.group(2).replace(",", ".")),
                      "mes_base": f"{ultimo:%m/%Y}", "variacion_base_pct": tabla.loc[ultimo, "ipc_var_mensual_pct"]})
    validacion = pd.DataFrame(filas)
    coincide = bool(len(validacion)) and validacion["mes_del_texto"].iloc[0].lower() == MESES[ultimo.month - 1] \
        and abs(validacion["variacion_texto_pct"].iloc[0] - validacion["variacion_base_pct"].iloc[0]) < 0.05
    esperado = pd.date_range(tabla.index.min(), ultimo, freq="MS")
    controles = pd.DataFrame([
        {"control": "Meses sin faltantes ni repetidos desde 12/2016", "estado": "OK" if esperado.equals(tabla.index) else "REVISAR",
         "detalle": f"{tabla.index.min():%m/%Y} a {ultimo:%m/%Y}"},
        {"control": "Variación mensual publicada = variación del índice (redondeo a 1 decimal)", "estado": "OK" if dif < 0.051 else "REVISAR",
         "detalle": f"máxima diferencia {dif:.3f} p.p."},
        {"control": "Último mes contra el texto de la página del IPC del INDEC", "estado": "OK" if coincide else "REVISAR",
         "detalle": validacion.to_dict("records")[0] if len(validacion) else "no se pudo leer el texto"},
    ])
    controles = pd.concat([controles, pd.DataFrame(controles_aperturas)], ignore_index=True)
    return {"series": {"ipc_nacional_mensual.csv": tabla, **archivos_aperturas}, "controles": controles,
            "validacion": {"ipc_vs_texto_indec.csv": (validacion, {"index": False})}, "registros": [registro, pagina]}
