"""
Bloque 1, sector externo: cuenta corriente de la balanza de pagos (INDEC, MBP6).

Qué hace (Paso 3d; criterios, sección 22; inicio: primer dato con la metodología vigente, sección 10):
    - Serie trimestral desde el primer trimestre de 2006, en millones de USD corrientes: cuenta
      corriente; bienes; servicios, con viajes aparte (servicios sin viajes = servicios - viajes);
      ingreso primario, abierto en utilidades y dividendos (inversión directa, con las utilidades
      reinvertidas, y de cartera), intereses (inversión directa, cartera, otra inversión y activos de
      reserva) y remuneración de empleados; e ingreso secundario. Es la agrupación del cuadro I.10 del
      informe técnico del INDEC (componentes del ingreso primario).
    - Acumulado de 4 trimestres (suma de los últimos cuatro) y totales anuales publicados por el INDEC.
    - Controles: cuenta corriente = bienes + servicios + ingreso primario + ingreso secundario; ingreso
      primario = utilidades y dividendos + intereses + remuneración de empleados; suma de los 4
      trimestres = total anual publicado; trimestres sin faltantes.
    - Validación: el último trimestre contra el texto del informe que publica el INDEC en su página
      (cuenta corriente y sus cuatro componentes), leído de la versión guardada de la página.
    Sin marca con_reservas (decisión 6 del 01/12/2026). El % del PIB se arma aparte
    (bloques/sector_externo/cocientes_pib.py).

Fuente: INDEC, "Balanza de pagos, posición de inversión internacional y deuda externa",
    https://www.indec.gob.ar/Nivel4/Tema/3/35/45, Excel cin_<trimestre>_<año>.xls, cuadros 1 y 14.
    Licencia CC BY-SA 4.0.
Genera (lo escribe actualizar.py): datos/series/sector_externo/balanza_pagos_{trimestral,4_trimestres,anual}.csv
    y datos/validacion/sector_externo/balanza_pagos_*.csv.
"""

from __future__ import annotations

import re

import pandas as pd

from comun.descargas import leer_bytes
from lectores import indec_cuentas

# Filas del cuadro 1 (por su etiqueta) y del cuadro 14 (por su código SDMX; todas son saldos, ".T.B.").
RESUMEN = {"cuenta_corriente_musd": "1. Cuenta corriente", "bienes_musd": "1.A.a Bienes", "servicios_musd": "1.A.b Servicios",
           "ingreso_primario_musd": "1.B Ingreso primario", "ingreso_secundario_musd": "1.C.  Ingreso secundario",
           "intereses_activos_de_reserva": "1.B.2.4 Activos de reserva"}
SDMX = {
    "viajes": "Q.N.AR.W1.S1.S1.T.B.SD._Z._Z._Z.USD._T._X.N",                         # 1.A.b.4 Viajes
    "utilidades_inversion_directa": "Q.N.AR.W1.S1.S1.T.B.D4S.D.F5._Z.USD._T._X.N",   # 1.B.2.1.1 (dividendos + utilidades reinvertidas)
    "utilidades_cartera": "Q.N.AR.W1.S1.S1.T.B.D4S.P.F5._Z.USD._T._X.N",              # 1.B.2.2.1
    "intereses_inversion_directa": "Q.N.AR.W1.S1.S1.T.B.D4Q.D.FL._Z.USD._T._X.N",    # 1.B.2.1.2
    "intereses_cartera": "Q.N.AR.W1.S1.S1.T.B.D41.P.F3.T.USD._T._X.N",               # 1.B.2.2.2
    "intereses_otra_inversion": "Q.N.AR.W1.S1.S1.T.B.D41.O.FLA.T.USD._T._X.N",        # 1.B.2.3.2
    "remuneracion_empleados": "Q.N.AR.W1.S1.S1.T.B.D1._Z._Z._Z.USD._T._X.N",          # 1.B.1
}
COLUMNAS = {
    "cuenta_corriente_musd": "Cuenta corriente", "bienes_musd": "Bienes", "servicios_musd": "Servicios",
    "viajes_musd": "Servicios: viajes", "servicios_sin_viajes_musd": "Servicios sin viajes",
    "ingreso_primario_musd": "Ingreso primario", "utilidades_dividendos_musd": "Ingreso primario: utilidades y dividendos (incluye utilidades reinvertidas)",
    "intereses_musd": "Ingreso primario: intereses", "remuneracion_empleados_musd": "Ingreso primario: remuneración de empleados",
    "ingreso_secundario_musd": "Ingreso secundario",
}
TOLERANCIA_MUSD = 0.6  # el texto del informe redondea a millones
_COMUN = {"unidad": "millones de USD corrientes (saldo: crédito menos débito)", "tipo": "saldo", "precios": "corrientes",
          "ajuste_estacional": "original", "organismo": "INDEC", "rotulo": "oficial",
          "fuente_url": "https://www.indec.gob.ar/Nivel4/Tema/3/35/45", "lector": "lectores/indec_cuentas.py",
          "criterio": "§22 Balanza de pagos del INDEC (MBP6): cuenta corriente, servicios con viajes aparte, ingreso primario (intereses y utilidades); inicio §10",
          "estimados": "no", "tiene_revisiones": "sí: el INDEC revisa los trimestres recientes en cada publicación (desde 2024, provisorios)",
          "discontinuada": "no", "con_reservas": "no", "informe_validacion": "datos/validacion/sector_externo/balanza_pagos_vs_texto_informe.csv"}
SERIES = []
for _archivo, _frecuencia, _que in (("balanza_pagos_trimestral.csv", "trimestral", "trimestral"),
                                    ("balanza_pagos_4_trimestres.csv", "trimestral", "acumulado de los últimos 4 trimestres"),
                                    ("balanza_pagos_anual.csv", "anual", "total anual publicado")):
    for _columna, _nombre in COLUMNAS.items():
        SERIES.append({"archivo": _archivo, "columna": _columna, "frecuencia": _frecuencia, "uso": "base",
                       "nombre": f"{_nombre} ({_que})", "fuente_id": "cin_<trimestre>_<año>.xls, cuadros 1 y 14", **_COMUN})
AUXILIARES = {"balanza_pagos_trimestral.csv": ["provisorio"]}
FORMATO = {a: "%.6f" for a in ("balanza_pagos_trimestral.csv", "balanza_pagos_4_trimestres.csv", "balanza_pagos_anual.csv")}


def componentes(resumen: pd.DataFrame, normalizados: pd.DataFrame) -> pd.DataFrame:
    tabla = pd.DataFrame({col: resumen[etiqueta] for col, etiqueta in RESUMEN.items() if col.endswith("_musd")})
    tabla["viajes_musd"] = normalizados[SDMX["viajes"]]
    tabla["servicios_sin_viajes_musd"] = tabla["servicios_musd"] - tabla["viajes_musd"]
    tabla["utilidades_dividendos_musd"] = normalizados[SDMX["utilidades_inversion_directa"]] + normalizados[SDMX["utilidades_cartera"]]
    tabla["intereses_musd"] = (normalizados[SDMX["intereses_inversion_directa"]] + normalizados[SDMX["intereses_cartera"]]
                               + normalizados[SDMX["intereses_otra_inversion"]] + resumen[RESUMEN["intereses_activos_de_reserva"]])
    tabla["remuneracion_empleados_musd"] = normalizados[SDMX["remuneracion_empleados"]]
    return tabla[list(COLUMNAS)]


def anuales(resumen_anual: pd.DataFrame, trimestral: pd.DataFrame) -> pd.DataFrame:
    """Totales anuales: los del cuadro 1 cuando existen; para las aperturas del cuadro 14 (que no trae
    totales), la suma de los cuatro trimestres del año."""
    completos = trimestral.groupby(trimestral.index.year).filter(lambda g: len(g) == 4)
    suma = completos.groupby(completos.index.year).sum()
    tabla = suma.copy()
    for col, etiqueta in RESUMEN.items():
        if col.endswith("_musd"):
            tabla[col] = resumen_anual.loc[tabla.index, etiqueta]
    tabla.index.name = "anio"
    return tabla[list(COLUMNAS)]


def texto_del_informe(registro_pagina: dict) -> dict:
    """Lee de la página del INDEC el resumen del último informe: "durante el <n> trimestre de AAAA, la
    cuenta corriente ... tuvo un superávit/déficit de USD X millones" y los saldos de sus componentes."""
    html = leer_bytes(registro_pagina["version"]).read().decode("utf-8", errors="replace")
    texto = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
    resumen = re.search(r"Balanza de pagos: durante el (\w+) trimestre de (\d{4}), la cuenta corriente[^.]*?"
                        r"(superávit|déficit) de USD ([\d.]+) millones\.(.*?)(?:Ver la versión|$)", texto)
    if not resumen:
        return {}
    numero = lambda s: float(s.replace(".", ""))
    leido = {"periodo": f"{resumen.group(1)} trimestre de {resumen.group(2)}",
             "cuenta_corriente_musd": numero(resumen.group(4)) * (1 if resumen.group(3) == "superávit" else -1)}
    resto = resumen.group(5)
    positivos = re.search(r"saldos positivos (.*?) que fueron", resto)
    negativos = re.search(r"saldos negativos (.*)$", resto)
    for bloque, signo in ((positivos, 1), (negativos, -1)):
        if not bloque:
            continue
        for nombre, columna in (("bienes", "bienes_musd"), ("servicios", "servicios_musd"),
                                ("ingreso primario", "ingreso_primario_musd"), ("ingreso secundario", "ingreso_secundario_musd")):
            valor = re.search(nombre + r" de USD ([\d.]+) millones", bloque.group(1))
            if valor:
                leido[columna] = signo * numero(valor.group(1))
    return leido


def armar() -> dict:
    ruta, registros, url = indec_cuentas.descargar_balanza_pagos()
    leido = indec_cuentas.leer_balanza_pagos(ruta)
    trimestral = componentes(leido["resumen"], leido["normalizados"])
    trimestral["provisorio"] = trimestral.index.isin(leido["provisorios"])
    cuatro = trimestral[list(COLUMNAS)].rolling(4).sum().dropna()
    anual = anuales(leido["resumen_anual"], trimestral[list(COLUMNAS)])

    controles = []
    esperado = pd.date_range(trimestral.index.min(), trimestral.index.max(), freq="QS")
    controles.append({"control": "Trimestres sin faltantes ni repetidos desde el primer trimestre de 2006",
                      "estado": "OK" if esperado.equals(trimestral.index) and trimestral.index.min() == pd.Timestamp("2006-01-01") else "REVISAR",
                      "detalle": f"{trimestral.index.min():%Y}T1 a {trimestral.index.max():%Y}T{(trimestral.index.max().month + 2) // 3}, {len(trimestral)} trimestres"})
    suma_cc = (trimestral["bienes_musd"] + trimestral["servicios_musd"] + trimestral["ingreso_primario_musd"]
               + trimestral["ingreso_secundario_musd"] - trimestral["cuenta_corriente_musd"]).abs().max()
    controles.append({"control": "Cuenta corriente = bienes + servicios + ingreso primario + ingreso secundario",
                      "estado": "OK" if suma_cc < 0.01 else "REVISAR", "detalle": f"máxima diferencia {suma_cc:.6f} millones de USD"})
    suma_ip = (trimestral["utilidades_dividendos_musd"] + trimestral["intereses_musd"] + trimestral["remuneracion_empleados_musd"]
               - trimestral["ingreso_primario_musd"]).abs().max()
    controles.append({"control": "Ingreso primario = utilidades y dividendos + intereses + remuneración de empleados (cuadro 14 contra cuadro 1)",
                      "estado": "OK" if suma_ip < 0.01 else "REVISAR", "detalle": f"máxima diferencia {suma_ip:.6f} millones de USD"})
    completos = trimestral.groupby(trimestral.index.year).filter(lambda g: len(g) == 4)
    suma_anual = completos.groupby(completos.index.year)["cuenta_corriente_musd"].sum()
    dif_anual = (suma_anual - leido["resumen_anual"].loc[suma_anual.index, RESUMEN["cuenta_corriente_musd"]]).abs().max()
    controles.append({"control": "Suma de los 4 trimestres = total anual publicado (cuenta corriente)",
                      "estado": "OK" if dif_anual < 0.01 else "REVISAR", "detalle": f"máxima diferencia {dif_anual:.6f}"})

    texto = texto_del_informe(registros[0])
    filas_texto = []
    if texto:
        ultimo = trimestral.index.max()
        for columna in ("cuenta_corriente_musd", "bienes_musd", "servicios_musd", "ingreso_primario_musd", "ingreso_secundario_musd"):
            if columna in texto:
                filas_texto.append({"periodo": texto["periodo"], "serie": columna, "publicado_en_el_texto": texto[columna],
                                    "base": trimestral.loc[ultimo, columna], "diferencia": trimestral.loc[ultimo, columna] - texto[columna]})
    tabla_texto = pd.DataFrame(filas_texto)
    if len(tabla_texto) == 5:
        maxima = tabla_texto["diferencia"].abs().max()
        controles.append({"control": "Último trimestre contra el texto del informe del INDEC (cuenta corriente y sus 4 componentes)",
                          "estado": "OK" if maxima <= TOLERANCIA_MUSD else "REVISAR",
                          "detalle": f"{texto['periodo']}: máxima diferencia {maxima:.2f} millones de USD (el texto redondea)"})
    else:
        controles.append({"control": "Último trimestre contra el texto del informe del INDEC", "estado": "REVISAR",
                          "detalle": f"no se pudieron leer los 5 valores del texto de la página (leídos: {list(texto)})"})
    return {
        "series": {"balanza_pagos_trimestral.csv": trimestral, "balanza_pagos_4_trimestres.csv": cuatro,
                   "balanza_pagos_anual.csv": anual},
        "controles": pd.DataFrame(controles),
        "validacion": {"balanza_pagos_vs_texto_informe.csv": (tabla_texto, {"index": False, "float_format": "%.3f"})},
        "registros": registros,
    }
