"""
Bloque 4, actividad: PIB trimestral (precios corrientes y de 2004) y EMAE del INDEC.

Qué hace (Paso 3d: los insumos de la regla del PIB nominal de la sección 24.2; el resto del bloque va
    en el Paso 8):
    - PIB trimestral desde el primer trimestre de 2004, en millones de pesos, a precios corrientes y a
      precios de 2004 (cuadros 8 y 1 de "Oferta y demanda globales"). Los trimestres vienen anualizados:
      el total del año es el promedio de los cuatro trimestres. Columna `marca`: provisorio o preliminar,
      según la nota del INDEC para cada año.
    - EMAE mensual desde 01/2004 (base 2004 = 100): serie original, desestacionalizada y tendencia-ciclo,
      tal como las publica el INDEC (no se recalcula la desestacionalización; sección 17).
    - Controles: trimestres y meses sin faltantes; el total anual publicado = promedio de los 4 trimestres.
    - Validación: el último trimestre del PIB y el último mes del EMAE contra el texto de sus páginas
      del INDEC (variación interanual).

Fuentes: INDEC, https://www.indec.gob.ar/Nivel4/Tema/3/9/47 (sh_oferta_demanda_MM_AA.xls) y
    https://www.indec.gob.ar/ftp/cuadros/economia/sh_emae_mensual_base2004.xls. Licencia CC BY-SA 4.0.
Genera (lo escribe actualizar.py): datos/series/actividad/{pib_trimestral,emae_mensual}.csv y
    datos/validacion/actividad/pib_*.csv.
"""

from __future__ import annotations

import re

import pandas as pd

from comun.descargas import descargar_condicional, leer_bytes
from lectores import indec, indec_cuentas

PAGINA_EMAE = indec.URL_INDEC + "/Nivel4/Tema/3/9/48"
_COMUN = {"ajuste_estacional": "original", "uso": "base", "organismo": "INDEC", "rotulo": "oficial", "lector": "lectores/indec_cuentas.py",
          "estimados": "no", "discontinuada": "no", "con_reservas": "no", "informe_validacion": "datos/validacion/actividad/pib_vs_texto_indec.csv"}
_PIB = {"archivo": "pib_trimestral.csv", "frecuencia": "trimestral", "tipo": "nivel", "fuente_url": "https://www.indec.gob.ar/Nivel4/Tema/3/9/47",
        "criterio": "§24.2 (PIB nominal para los cocientes) y §10 (base 2004, desde 2004)",
        "tiene_revisiones": "sí: los últimos años son provisorios o preliminares", **_COMUN}
_EMAE = {"archivo": "emae_mensual.csv", "frecuencia": "mensual", "tipo": "índice", "precios": "constantes", "unidad": "índice, base 2004 = 100",
         "fuente_id": "sh_emae_mensual_base2004.xls", "fuente_url": "https://www.indec.gob.ar/Nivel4/Tema/3/9/48",
         "criterio": "§24.2 (trimestres sin dato: variación interanual real del EMAE) y §17 (desestacionalizada del INDEC, sin recalcular)",
         "tiene_revisiones": "sí: estimación preliminar del último mes y revisiones posteriores", **_COMUN}
SERIES = [
    {**_PIB, "columna": "pib_corrientes_mill_pesos", "nombre": "PIB a precios corrientes (trimestral, anualizado)",
     "unidad": "millones de pesos corrientes, anualizado", "precios": "corrientes", "fuente_id": "sh_oferta_demanda_MM_AA.xls, cuadro 8"},
    {**_PIB, "columna": "pib_constantes_mill_pesos_2004", "nombre": "PIB a precios de 2004 (trimestral, anualizado)",
     "unidad": "millones de pesos de 2004, anualizado", "precios": "constantes", "fuente_id": "sh_oferta_demanda_MM_AA.xls, cuadro 1"},
    {**_EMAE, "columna": "emae_original", "nombre": "EMAE, serie original"},
    {**_EMAE, "columna": "emae_desestacionalizado", "nombre": "EMAE, serie desestacionalizada (INDEC)", "ajuste_estacional": "desestacionalizada"},
    {**_EMAE, "columna": "emae_tendencia_ciclo", "nombre": "EMAE, tendencia-ciclo (INDEC)", "ajuste_estacional": "tendencia-ciclo"},
]
AUXILIARES = {"pib_trimestral.csv": ["marca"]}
FORMATO = {"pib_trimestral.csv": "%.6f", "emae_mensual.csv": "%.10f"}


def _texto_pagina(registro: dict) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", leer_bytes(registro["version"]).read().decode("utf-8", errors="replace")))


def armar() -> dict:
    ruta, registros, url = indec_cuentas.descargar_pib()
    corrientes = indec_cuentas.leer_pib_corrientes(ruta, "cuadro 8")
    constantes = indec_cuentas.leer_pib_corrientes(ruta, "cuadro 1")
    pib = pd.DataFrame({"pib_corrientes_mill_pesos": corrientes["trimestral"]["pib"],
                        "pib_constantes_mill_pesos_2004": constantes["trimestral"]["pib"],
                        "marca": corrientes["trimestral"]["marca"]})
    pib.index.name = "fecha"
    ruta_emae, registro_emae = indec.descargar_archivo(indec_cuentas.URL_EMAE)
    emae = indec_cuentas.leer_emae(ruta_emae).rename(columns={"original": "emae_original", "desestacionalizada": "emae_desestacionalizado",
                                                             "tendencia_ciclo": "emae_tendencia_ciclo"})

    controles, validacion = [], []
    for nombre, tabla, paso in (("PIB trimestral", pib, "QS"), ("EMAE mensual", emae, "MS")):
        esperado = pd.date_range(tabla.index.min(), tabla.index.max(), freq=paso)
        controles.append({"control": f"{nombre}: períodos sin faltantes ni repetidos desde 2004", "estado": "OK" if esperado.equals(tabla.index) else "REVISAR",
                          "detalle": f"{tabla.index.min():%m/%Y} a {tabla.index.max():%m/%Y}, {len(tabla)} períodos"})
    for nombre, leido, columna in (("corrientes", corrientes, "pib_corrientes_mill_pesos"), ("de 2004", constantes, "pib_constantes_mill_pesos_2004")):
        completos = pib.groupby(pib.index.year).filter(lambda g: len(g) == 4)
        promedio = completos.groupby(completos.index.year)[columna].mean()
        dif = (promedio - leido["anual"].reindex(promedio.index)).abs().max()
        controles.append({"control": f"PIB a precios {nombre}: total anual publicado = promedio de los 4 trimestres (trimestres anualizados)",
                          "estado": "OK" if dif < 0.01 else "REVISAR", "detalle": f"máxima diferencia {dif:.6f} millones de pesos"})

    ultimo = pib.index.max()
    real_ia = (pib.loc[ultimo, "pib_constantes_mill_pesos_2004"] / pib.loc[ultimo - pd.DateOffset(years=1), "pib_constantes_mill_pesos_2004"] - 1) * 100
    texto_pib = _texto_pagina(registros[0])
    encontrado = re.search(r"muestra un (aumento|descenso|caída) de ([\d,]+)% con relación al mismo período del año anterior", texto_pib)
    if encontrado:
        publicado = float(encontrado.group(2).replace(",", ".")) * (1 if encontrado.group(1) == "aumento" else -1)
        validacion.append({"serie": "PIB a precios de 2004, variación interanual", "periodo": f"{ultimo:%Y}T{(ultimo.month + 2) // 3}",
                           "publicado_pct": publicado, "base_pct": real_ia, "diferencia_pp": real_ia - publicado})
    pagina_emae = descargar_condicional(PAGINA_EMAE, "indec", "pagina_emae.html")
    texto_emae = _texto_pagina(pagina_emae)
    ultimo_emae = emae.index.max()
    emae_ia = (emae.loc[ultimo_emae, "emae_original"] / emae.loc[ultimo_emae - pd.DateOffset(years=1), "emae_original"] - 1) * 100
    encontrado = re.search(r"registró una (caída|suba|aumento|variación) interanual de (-?[\d,]+)%", texto_emae)
    if encontrado:
        publicado = float(encontrado.group(2).replace(",", ".")) * (-1 if encontrado.group(1) == "caída" else 1)
        validacion.append({"serie": "EMAE original, variación interanual", "periodo": f"{ultimo_emae:%m/%Y}",
                           "publicado_pct": publicado, "base_pct": emae_ia, "diferencia_pp": emae_ia - publicado})
    tabla_validacion = pd.DataFrame(validacion)
    bien = len(tabla_validacion) == 2 and (tabla_validacion["diferencia_pp"].abs() <= 0.05).all()
    controles.append({"control": "Último trimestre del PIB y último mes del EMAE contra el texto de sus páginas del INDEC (redondeo a 1 decimal)",
                      "estado": "OK" if bien else "REVISAR",
                      "detalle": "; ".join(f"{f['serie']} {f['periodo']}: {f['base_pct']:.2f} contra {f['publicado_pct']}" for f in validacion) or "no se pudo leer el texto"})
    return {"series": {"pib_trimestral.csv": pib, "emae_mensual.csv": emae}, "controles": pd.DataFrame(controles),
            "validacion": {"pib_vs_texto_indec.csv": (tabla_validacion, {"index": False, "float_format": "%.4f"})},
            "registros": registros + [registro_emae, pagina_emae]}
