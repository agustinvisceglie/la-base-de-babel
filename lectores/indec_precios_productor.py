"""
INDEC: sistema de índices de precios mayoristas (SIPM: IPIM, IPIB e IPP) e índice del costo de la construcción (ICC).

Qué hace (Paso 5):
    - descargar(nombre): baja (si cambió) un cuadro de https://www.indec.gob.ar/ftp/cuadros/economia/.
    - leer_sipm_vigente(ruta, indice): de indice_ipim.csv, indice_ipib.csv o indice_ipp.csv (separador ";", coma
      decimal, una fila por mes y apertura), la tabla ancha: índice `fecha` y una columna por código de apertura,
      como viene (por ejemplo "ng_nivel_general"). Base año 1993, período de referencia diciembre 2015 = 100
      (informe técnico del SIPM, cuadros 1 a 3).
    - leer_icc_csv(ruta): de indice_icc_general_capitulos.csv (índice, período de referencia enero 2022 = 100) o
      de indice_icc_variacion_general_capitulos.csv (variación % respecto del mes anterior, desde 11/2015), la tabla
      ancha con una columna por apertura (nivel_general, materiales, mano_de_obra, gastos_generales). La fecha viene
      como día/mes/año ("1/11/2015").
    - leer_sipm_historica(ruta, columnas): de sipm-serie56-95.xls (1956-1995, "serie empalmada con los índices de
      precios mayoristas de bases anteriores") o de sipm-dde1996.xls (desde 1996), base 1993 = 100. Hoja única con
      una fila por año y debajo una fila por mes; las columnas se eligen por posición y se verifica su encabezado.
      Devuelve {"mensual": tabla, "anual": tabla con los valores de la fila del año, si los trae}.
    - leer_ipim_dde1993_nivel_general(ruta): de IPIM-dde1993.xls (una hoja por año, 1993-2015, hasta cuatro
      dígitos), la fila "NIVEL GENERAL" de cada hoja. Los valores vienen como texto con formato argentino
      ("1.060,53"). Se usa como control de los otros dos archivos.
    Lector (sin criterios económicos): descarga condicional (los archivos del INDEC informan Last-Modified y ETag)
    y lectura de la versión guardada (.gz).

Fuente: INDEC, páginas del SIPM (https://www.indec.gob.ar/Nivel4/Tema/3/5/32) y del ICC
    (https://www.indec.gob.ar/Nivel4/Tema/3/5/33). Licencia CC BY-SA 4.0.
Genera: las versiones en datos/crudos/indec/versiones/ (registro en datos/registros/versiones_crudos.csv).
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import pandas as pd
import xlrd

from comun.descargas import leer_bytes
from lectores import indec

URL_CUADROS = indec.URL_INDEC + "/ftp/cuadros/economia/"
MESES = {"ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6, "jul": 7, "ago": 8, "set": 9, "sep": 9, "oct": 10,
         "nov": 11, "dic": 12}


def descargar(nombre: str) -> tuple[Path, dict]:
    """Baja (si cambió) un cuadro del INDEC por su nombre (por ejemplo "indice_ipim.csv")."""
    return indec.descargar_archivo(URL_CUADROS + nombre)


def _plano(texto) -> str:
    """Minúsculas, sin tildes y con espacios simples, para comparar encabezados."""
    texto = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", texto).strip().lower()


def _tabla_ancha(largo: pd.DataFrame, columna_valor: str, nombre: str) -> pd.DataFrame:
    if largo.duplicated(["fecha", "nivel_general_aperturas"]).any():
        raise ValueError(f"{nombre}: filas repetidas (mes y apertura)")
    ancha = largo.pivot(index="fecha", columns="nivel_general_aperturas", values=columna_valor).sort_index()
    ancha.columns.name = None
    return ancha


def leer_sipm_vigente(ruta: Path, indice: str) -> pd.DataFrame:
    """indice: "ipim", "ipib" o "ipp". Columnas: los códigos de apertura del archivo, como vienen."""
    largo = pd.read_csv(leer_bytes(ruta), sep=";", decimal=",", encoding="latin-1")
    columna = f"indice_{indice}"
    if list(largo.columns) != ["periodo", "nivel_general_aperturas", columna]:
        raise ValueError(f"{Path(ruta).name}: columnas inesperadas {list(largo.columns)}")
    largo["fecha"] = pd.to_datetime(largo["periodo"], format="%Y-%m-%d")
    return _tabla_ancha(largo, columna, Path(ruta).name)


def leer_icc_csv(ruta: Path) -> pd.DataFrame:
    """Índice o variación mensual del ICC por apertura (las dos tablas tienen la misma forma)."""
    largo = pd.read_csv(leer_bytes(ruta), sep=";", decimal=",", encoding="latin-1")
    if list(largo.columns) != ["periodo", "nivel_general_aperturas", "indice_icc"]:
        raise ValueError(f"{Path(ruta).name}: columnas inesperadas {list(largo.columns)}")
    largo["fecha"] = pd.to_datetime(largo["periodo"], format="%d/%m/%Y")
    if (largo["fecha"].dt.day != 1).any():
        raise ValueError(f"{Path(ruta).name}: hay fechas que no caen el día 1 (¿cambió el formato día/mes/año?)")
    return _tabla_ancha(largo, "indice_icc", Path(ruta).name)


def _etiqueta(valor) -> str:
    """Año o mes de la primera columna, como texto ("1970" aunque la celda traiga el número 1970.0), sin el "*"
    de dato provisorio."""
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor).strip().rstrip("*").strip()


def leer_sipm_historica(ruta: Path, columnas: dict[int, tuple[str, str]]) -> dict[str, pd.DataFrame]:
    """columnas: {posición: (nombre, texto que debe estar en el encabezado de esa columna)}. El encabezado de cada
    columna es la unión de las filas de encabezado (hasta la primera fila con un año) de esa columna y de la columna
    del grupo (IPIM, IPIB o IPP) que le corresponde. Frena si un encabezado no coincide o si hay meses repetidos."""
    hoja = xlrd.open_workbook(file_contents=leer_bytes(ruta).read()).sheet_by_index(0)
    primera = next(r for r in range(hoja.nrows) if re.fullmatch(r"\d{4}", _etiqueta(hoja.cell_value(r, 0))))
    grupo, encabezados = "", {}
    for c in range(1, hoja.ncols):
        arriba = [_plano(hoja.cell_value(r, c)) for r in range(primera)]
        grupo = next((t for t in arriba if "indice de precios" in t), grupo)
        encabezados[c] = grupo + " | " + " ".join(t for t in arriba if t and "indice de precios" not in t)
    for c, (nombre, esperado) in columnas.items():
        if _plano(esperado) not in encabezados.get(c, ""):
            raise ValueError(f"{Path(ruta).name}: la columna {c} ({nombre}) dice '{encabezados.get(c)}', se esperaba '{esperado}'")
    mensual, anual, anio = {}, {}, None
    for r in range(primera, hoja.nrows):
        etiqueta = _etiqueta(hoja.cell_value(r, 0))
        valores = {nombre: hoja.cell_value(r, c) for c, (nombre, _) in columnas.items()}
        numeros = {k: n for k, v in valores.items() if (n := _numero_argentino(v)) is not None}  # algunas celdas, texto "100,22"
        if re.fullmatch(r"\d{4}", etiqueta):
            anio = int(etiqueta)
            if numeros:
                anual[anio] = numeros
        elif etiqueta[:3].lower() in MESES and anio is not None and numeros:
            fecha = pd.Timestamp(anio, MESES[etiqueta[:3].lower()], 1)
            if fecha in mensual:
                raise ValueError(f"{Path(ruta).name}: dos filas para {fecha:%m/%Y}")
            mensual[fecha] = numeros
    tabla_mensual = pd.DataFrame.from_dict(mensual, orient="index").sort_index()
    tabla_mensual.index.name = "fecha"
    tabla_anual = pd.DataFrame.from_dict(anual, orient="index").sort_index()
    tabla_anual.index.name = "anio"
    return {"mensual": tabla_mensual, "anual": tabla_anual}


def _numero_argentino(valor) -> float | None:
    """Número de una celda. Algunas celdas traen texto en lugar de número, en dos formatos: con coma decimal y punto
    de miles ("1.060,53") o con punto decimal ("209.09", sipm-dde1996.xls, 04/2002). Con coma, la coma es el decimal;
    sin coma, el punto. Frena si el texto es ambiguo (un punto seguido de exactamente tres dígitos y sin coma)."""
    if isinstance(valor, float):
        return valor
    texto = str(valor).strip()
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"-?\d{1,3}\.\d{3}", texto):
        raise ValueError(f"Número ambiguo en el cuadro del INDEC: '{texto}' (¿miles o decimales?)")
    return float(texto) if re.fullmatch(r"-?\d+(\.\d+)?", texto) else None


def leer_ipim_dde1993_nivel_general(ruta: Path) -> pd.Series:
    """IPIM, nivel general, base 1993 = 100, de cada hoja anual de IPIM-dde1993.xls. Las hojas no tienen todas la
    misma forma: algunas traen antes de los meses del año el promedio y el diciembre del año anterior. El año de
    cada columna es el primer año que aparece arriba de la fila de los meses, en esa columna, y se arrastra hacia
    la derecha; las columnas de promedio se saltean. Un mes que aparece en dos hojas se toma de la hoja de su año."""
    libro = xlrd.open_workbook(file_contents=leer_bytes(ruta).read())
    valores = {}
    for hoja in libro.sheets():
        if not re.fullmatch(r"\d{4}", hoja.name.strip()):
            continue
        anio_hoja = int(hoja.name.strip())
        fila_meses = next(r for r in range(hoja.nrows)
                          if any(_plano(hoja.cell_value(r, c)).rstrip("*").strip() == "ene" for c in range(1, hoja.ncols)))
        fila_ng = next(r for r in range(hoja.nrows) if _plano(hoja.cell_value(r, 0)) == "nivel general")
        anio = None
        for c in range(1, hoja.ncols):
            for r in range(fila_meses - 1, -1, -1):  # el año puede estar varias filas más arriba (hojas 1995 y 2010)
                arriba = hoja.cell_value(r, c)
                if isinstance(arriba, float) and arriba.is_integer() and 1900 <= arriba <= 2100:
                    anio = int(arriba)
                    break
            mes = _plano(hoja.cell_value(fila_meses, c)).rstrip("*").strip()[:3]
            numero = _numero_argentino(hoja.cell_value(fila_ng, c))
            if mes in MESES and numero is not None and anio is not None:
                fecha = pd.Timestamp(anio, MESES[mes], 1)
                if fecha not in valores or anio == anio_hoja:
                    valores[fecha] = numero
    serie = pd.Series(valores).sort_index()
    serie.index.name = "fecha"
    return serie
