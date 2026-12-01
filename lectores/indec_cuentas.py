"""
INDEC: cuentas internacionales, cuentas nacionales, actividad y precios (Paso 3d).

Qué hace:
    - buscar_archivo_patron(): lee una página temática del INDEC y encuentra el único enlace que
      cumple una expresión regular (los nombres de estos archivos cambian con cada publicación:
      cin_II_2026.xls, sh_oferta_demanda_09_26.xls).
    - leer_balanza_pagos(): del Excel de cuentas internacionales (cin_<trimestre>_<año>.xls), el
      cuadro 1 (resumen por componentes) y el cuadro 14 (componentes normalizados, con códigos
      SDMX), por trimestre, en millones de USD, tal como vienen.
    - leer_pib_corrientes(): del Excel de oferta y demanda globales (sh_oferta_demanda_MM_AA.xls),
      el cuadro 8 (valores trimestrales a precios corrientes, en millones de pesos), fila del PIB.
      Los trimestres vienen anualizados: el total del año es el promedio de los cuatro.
    - leer_emae(): el EMAE mensual (base 2004 = 100): serie original, desestacionalizada y tendencia-ciclo.
    - leer_ipc_nacional(): el IPC de cobertura nacional (base diciembre de 2016 = 100), nivel general,
      del CSV de divisiones.
    Lector (sin criterios económicos): baja con descarga condicional (comun/descargas.py) y lee la
    versión guardada (.gz).

Fuentes (todas del INDEC, licencia CC BY-SA 4.0):
    - Balanza de pagos: https://www.indec.gob.ar/Nivel4/Tema/3/35/45 (MBP6, desde el primer trimestre de 2006).
    - PIB trimestral: https://www.indec.gob.ar/Nivel4/Tema/3/9/47 (base 2004, desde 2004).
    - EMAE: https://www.indec.gob.ar/ftp/cuadros/economia/sh_emae_mensual_base2004.xls (desde 01/2004).
    - IPC: https://www.indec.gob.ar/ftp/cuadros/economia/serie_ipc_divisiones.csv (desde 12/2016).
Genera: las versiones en datos/crudos/indec/versiones/ (con su registro en datos/registros/versiones_crudos.csv).
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
import xlrd

from comun.descargas import RAIZ, descargar_condicional, leer_bytes
from lectores.indec import URL_CUADROS, URL_INDEC, _html, _libro, _texto, descargar_archivo

PAGINA_BALANZA_PAGOS = URL_INDEC + "/Nivel4/Tema/3/35/45"
PATRON_BALANZA_PAGOS = r"/ftp/cuadros/economia/cin_[IV]+_\d{4}\.xls"
PAGINA_PIB = URL_INDEC + "/Nivel4/Tema/3/9/47"
PATRON_PIB = r"/ftp/cuadros/economia/sh_oferta_demanda_\d{2}_\d{2}\.xls"
URL_EMAE = URL_CUADROS + "sh_emae_mensual_base2004.xls"
URL_IPC = URL_CUADROS + "serie_ipc_divisiones.csv"


def buscar_archivo_patron(pagina: str, patron: str, nombre_html: str) -> tuple[str, list[dict]]:
    """Devuelve (URL completa del único enlace de `pagina` que cumple `patron`, [registro de la página]).
    Si hay cero o más de uno, falla: preferimos que lo revise una persona."""
    registro = descargar_condicional(pagina, "indec", nombre_html)
    enlaces = sorted({e.replace("../../", "/") for e in re.findall(r'href="([^"]+)"', _html(registro))
                      if re.search(patron, e.replace("../../", "/"))})
    if len(enlaces) != 1:
        raise ValueError(f"En {pagina} se esperaba 1 enlace con '{patron}' y hay {len(enlaces)}: {enlaces}")
    enlace = enlaces[0]
    return (URL_INDEC + enlace if enlace.startswith("/") else enlace), [registro]


# --------------------------------------------------------------------------------------------
# Balanza de pagos
# --------------------------------------------------------------------------------------------
def _columnas_trimestrales(hoja: xlrd.sheet.Sheet) -> tuple[int, dict[int, pd.Timestamp], dict[int, int]]:
    """Fila de encabezados y columnas de cada trimestre ("2006T1", "2025T4*") y de cada total anual
    ("TOTAL", que sigue al cuarto trimestre de su año)."""
    fila = next(r for r in range(12) if any(re.fullmatch(r"\d{4}T[1-4]\*?", _texto(hoja.cell_value(r, c)))
                                            for c in range(hoja.ncols)))
    trimestres, totales, ultimo_anio = {}, {}, None
    for c in range(hoja.ncols):
        texto = _texto(hoja.cell_value(fila, c))
        encontrado = re.fullmatch(r"(\d{4})T([1-4])\*?", texto)
        if encontrado:
            ultimo_anio = int(encontrado.group(1))
            trimestres[c] = pd.Timestamp(ultimo_anio, 3 * int(encontrado.group(2)) - 2, 1)
        elif texto.upper() == "TOTAL" and ultimo_anio is not None:
            totales[c] = ultimo_anio
    return fila, trimestres, totales


def leer_balanza_pagos(ruta: Path) -> dict:
    """Lee el cuadro 1 y el cuadro 14 del Excel de cuentas internacionales.

    Devuelve:
        "resumen": tabla trimestral (índice `fecha`, primer día del trimestre) con una columna por fila
            del cuadro 1, nombrada con su etiqueta tal como viene (por ejemplo "1. Cuenta corriente",
            "1.A.a Bienes", "1.A.b Servicios", "1.B Ingreso primario"), en millones de USD;
        "resumen_anual": lo mismo con los totales anuales que publica el cuadro (columnas "TOTAL");
        "normalizados": tabla trimestral del cuadro 14, una columna por código SDMX (columna 0 del cuadro);
        "etiquetas_normalizados": {código SDMX: (código MBP6, etiqueta)};
        "provisorios": trimestres marcados con * en la fuente."""
    libro = _libro(ruta)
    resultado = {}
    for clave, nombre_hoja in (("resumen", "Cuadro 1"), ("normalizados", "Cuadro 14")):
        hoja = libro.sheet_by_name(nombre_hoja)
        fila_enc, trimestres, totales = _columnas_trimestrales(hoja)
        columnas, columnas_anuales, etiquetas = {}, {}, {}
        for r in range(fila_enc + 1, hoja.nrows):
            if clave == "resumen":
                etiqueta = _texto(hoja.cell_value(r, 0))
                if not etiqueta or etiqueta.startswith("Fuente"):
                    continue
                nombre = etiqueta
            else:
                codigo = _texto(hoja.cell_value(r, 0))
                if not re.match(r"^Q\.N\.AR\.", codigo):
                    continue
                nombre = codigo
                etiquetas[codigo] = (_texto(hoja.cell_value(r, 1)), _texto(hoja.cell_value(r, 2)))
            valores = {fecha: hoja.cell_value(r, c) for c, fecha in trimestres.items()}
            if not any(isinstance(v, float) for v in valores.values()):
                continue
            if nombre in columnas:  # etiquetas repetidas (por ejemplo "Crédito"): se les agrega el número de fila
                nombre = f"{nombre} (fila {r + 1})"
            columnas[nombre] = {f: (v if isinstance(v, float) else None) for f, v in valores.items()}
            columnas_anuales[nombre] = {anio: (hoja.cell_value(r, c) if isinstance(hoja.cell_value(r, c), float) else None)
                                        for c, anio in totales.items()}
        tabla = pd.DataFrame(columnas)
        tabla.index.name = "fecha"
        resultado[clave] = tabla.sort_index()
        if clave == "resumen":
            anual = pd.DataFrame(columnas_anuales)
            anual.index.name = "anio"
            resultado["resumen_anual"] = anual.sort_index()
            resultado["provisorios"] = sorted(f for c, f in trimestres.items() if _texto(hoja.cell_value(fila_enc, c)).endswith("*"))
        else:
            resultado["etiquetas_normalizados"] = etiquetas
    return resultado


def descargar_balanza_pagos() -> tuple[Path, list[dict], str]:
    """Busca en la página de balanza de pagos el Excel vigente (cin_<trim>_<año>.xls) y lo baja si cambió.
    Devuelve (ruta de la versión, registros de la página y del archivo, URL)."""
    url, registros = buscar_archivo_patron(PAGINA_BALANZA_PAGOS, PATRON_BALANZA_PAGOS, "pagina_balanza_pagos.html")
    ruta, registro = descargar_archivo(url)
    return ruta, registros + [registro], url


# --------------------------------------------------------------------------------------------
# PIB a precios corrientes
# --------------------------------------------------------------------------------------------
def leer_pib_corrientes(ruta: Path, cuadro: str = "cuadro 8") -> dict:
    """Lee un cuadro de oferta y demanda globales de sh_oferta_demanda_MM_AA.xls: por defecto el 8
    (valores trimestrales en millones de pesos a precios corrientes); con cuadro="cuadro 1", el de
    millones de pesos a precios de 2004. Devuelve:
        "trimestral": tabla con índice `fecha` (primer día del trimestre) y columnas pib (millones de
            pesos, anualizado, como viene) y marca ("" , "provisorio" o "preliminar", según la nota del año);
        "anual": el total de cada año que publica el cuadro (columna "Total")."""
    hoja = _libro(ruta).sheet_by_name(cuadro)
    fila_anios = next(r for r in range(8) if any(re.fullmatch(r"2004(\.0)?", _texto(hoja.cell_value(r, c)))
                                                 for c in range(min(hoja.ncols, 6))))
    fila_trim = fila_anios + 1
    fila_pib = next(r for r in range(hoja.nrows) if _texto(hoja.cell_value(r, 1)).startswith("Producto Interno Bruto"))
    filas, anuales, anio, marca = [], {}, None, ""
    for c in range(hoja.ncols):
        texto_anio = _texto(hoja.cell_value(fila_anios, c))
        encontrado = re.match(r"^(\d{4})(?:\.0)?\s*(\((\d)\))?", texto_anio)
        if encontrado:
            anio = int(encontrado.group(1))
            marca = {"1": "provisorio", "2": "preliminar"}.get(encontrado.group(3) or "", "")
        texto_trim = _texto(hoja.cell_value(fila_trim, c))
        valor = hoja.cell_value(fila_pib, c)
        if anio is None or not isinstance(valor, float):
            continue
        trimestre = re.match(r"^([1-4])", texto_trim)
        if trimestre:
            filas.append({"fecha": pd.Timestamp(anio, 3 * int(trimestre.group(1)) - 2, 1), "pib": valor, "marca": marca})
        elif texto_trim.lower().startswith("total"):
            anuales[anio] = valor
    trimestral = pd.DataFrame(filas).set_index("fecha").sort_index()
    if trimestral.index.duplicated().any():
        raise ValueError(f"{ruta.name}: trimestres repetidos")
    anual = pd.Series(anuales, name="pib_total_publicado")
    anual.index.name = "anio"
    return {"trimestral": trimestral, "anual": anual}


def descargar_pib() -> tuple[Path, list[dict], str]:
    url, registros = buscar_archivo_patron(PAGINA_PIB, PATRON_PIB, "pagina_pib_trimestral.html")
    ruta, registro = descargar_archivo(url)
    return ruta, registros + [registro], url


# --------------------------------------------------------------------------------------------
# EMAE e IPC
# --------------------------------------------------------------------------------------------
MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre",
         "Noviembre", "Diciembre"]


def leer_emae(ruta: Path) -> pd.DataFrame:
    """Lee sh_emae_mensual_base2004.xls: índice `fecha` y columnas original, desestacionalizada y
    tendencia_ciclo (base 2004 = 100), tal como vienen. El año aparece solo en enero."""
    hoja = _libro(ruta).sheet_by_index(0)
    filas, anio = [], None
    for r in range(hoja.nrows):
        celda_anio, mes = _texto(hoja.cell_value(r, 0)), _texto(hoja.cell_value(r, 1))
        if re.fullmatch(r"\d{4}(\.0)?", celda_anio):
            anio = int(float(celda_anio))
        if mes not in MESES or anio is None:
            continue
        original, desest, tendencia = hoja.cell_value(r, 2), hoja.cell_value(r, 4), hoja.cell_value(r, 6)
        if not isinstance(original, float):
            continue
        filas.append({"fecha": pd.Timestamp(anio, MESES.index(mes) + 1, 1), "original": original,
                      "desestacionalizada": desest if isinstance(desest, float) else None,
                      "tendencia_ciclo": tendencia if isinstance(tendencia, float) else None})
    tabla = pd.DataFrame(filas).set_index("fecha")
    if tabla.index.duplicated().any():
        raise ValueError(f"{ruta.name}: meses repetidos")
    return tabla


def leer_ipc_aperturas(ruta: Path) -> pd.DataFrame:
    """Lee serie_ipc_divisiones.csv completo (Paso 5): todas las regiones (Nacional, GBA, Pampeana,
    Noreste, Noroeste, Cuyo y Patagonia) y todas las aperturas (nivel general y divisiones COICOP,
    categorías Estacional, Núcleo y Regulados, y bienes y servicios B y S). Devuelve una tabla larga
    con fecha, region, clasificador, codigo, indice, var_mensual_pct y var_interanual_pct, como vienen.
    Frena si hay filas repetidas (misma fecha, región y código)."""
    tabla = pd.read_csv(leer_bytes(ruta), sep=";", decimal=",", dtype={"Codigo": str, "Periodo": str},
                        encoding="latin-1", na_values=["NA"])
    tabla["fecha"] = pd.to_datetime(tabla["Periodo"], format="%Y%m")
    tabla = tabla.rename(columns={"Region": "region", "Clasificador": "clasificador", "Codigo": "codigo",
                                  "Indice_IPC": "indice", "v_m_IPC": "var_mensual_pct", "v_i_a_IPC": "var_interanual_pct"})
    tabla = tabla[["fecha", "region", "clasificador", "codigo", "indice", "var_mensual_pct", "var_interanual_pct"]]
    if tabla.duplicated(["fecha", "region", "codigo"]).any():
        raise ValueError(f"{Path(ruta).name}: filas repetidas (fecha, región y código)")
    return tabla.sort_values(["region", "codigo", "fecha"]).reset_index(drop=True)


def leer_ipc_nacional(ruta: Path) -> pd.DataFrame:
    """Lee serie_ipc_divisiones.csv (separador ";", coma decimal) y devuelve el nivel general de la
    región "Nacional": índice `fecha` y columnas indice (diciembre de 2016 = 100), var_mensual_pct y
    var_interanual_pct, como vienen."""
    tabla = pd.read_csv(leer_bytes(ruta), sep=";", decimal=",", dtype={"Codigo": str, "Periodo": str},
                        encoding="latin-1", na_values=["NA"])
    nacional = tabla[(tabla["Codigo"] == "0") & (tabla["Region"] == "Nacional")].copy()
    nacional["fecha"] = pd.to_datetime(nacional["Periodo"], format="%Y%m")
    nacional = nacional.set_index("fecha").sort_index()
    if nacional.index.duplicated().any():
        raise ValueError(f"{ruta.name}: meses repetidos en el nivel general nacional")
    return nacional.rename(columns={"Indice_IPC": "indice", "v_m_IPC": "var_mensual_pct",
                                    "v_i_a_IPC": "var_interanual_pct"})[["indice", "var_mensual_pct", "var_interanual_pct"]]
