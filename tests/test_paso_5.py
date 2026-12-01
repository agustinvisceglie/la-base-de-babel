"""
Tests de las piezas del Paso 5 (IPC empalmado, mayoristas e ICC).

Qué hace: verifica que
    - los números que el INDEC escribe como texto en sus cuadros se lean bien en los dos formatos que aparecen
      ("1.060,53" y "209.09") y que un texto ambiguo frene;
    - el año de la primera columna se lea aunque la celda traiga un número (1970.0) o el "*" de provisorio;
    - las piezas del empalme del IPC (variación mensual y elección de meses de un tramo) hagan lo que dicen;
    - con versiones reales (si están en esta PC): los archivos históricos del SIPM con sus formatos raros (hojas de
      distinta forma, celdas con texto, una celda vacía en la fuente) y el CSV del ICC con fechas día/mes/año.
Fuentes: valores armados en el test y, si están, versiones guardadas en datos/crudos/.
Genera: nada.

Uso (desde la raíz del repositorio):
    .venv/Scripts/python -m unittest discover -s tests -v
"""

import math
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

import pandas as pd

from bloques.precios.ipc_empalmado import meses, variacion
from lectores.indec_precios_productor import _etiqueta, _numero_argentino

VERSIONES_INDEC = RAIZ / "datos" / "crudos" / "indec" / "versiones"


class TestNumerosComoTexto(unittest.TestCase):
    def test_formatos(self):
        self.assertAlmostEqual(_numero_argentino("1.060,53"), 1060.53)
        self.assertAlmostEqual(_numero_argentino(" 411,48  "), 411.48)
        self.assertAlmostEqual(_numero_argentino("209.09"), 209.09)
        self.assertEqual(_numero_argentino(107.5), 107.5)
        self.assertIsNone(_numero_argentino("    "))
        self.assertIsNone(_numero_argentino(""))

    def test_ambiguo_frena(self):
        with self.assertRaises(ValueError):
            _numero_argentino("1.060")

    def test_etiqueta(self):
        self.assertEqual(_etiqueta(1970.0), "1970")
        self.assertEqual(_etiqueta("Oct*"), "Oct")
        self.assertEqual(_etiqueta(" 1956 "), "1956")


class TestPiezasDelEmpalme(unittest.TestCase):
    def test_variacion(self):
        serie = pd.Series([100.0, 110.0, 99.0], index=pd.date_range("2020-01-01", periods=3, freq="MS"))
        resultado = variacion(serie)
        self.assertTrue(math.isnan(resultado.iloc[0]))
        self.assertAlmostEqual(resultado.iloc[1], 10.0)
        self.assertAlmostEqual(resultado.iloc[2], -10.0)

    def test_meses_de_un_tramo(self):
        todos = pd.date_range("2006-11-01", "2007-03-01", freq="MS")
        self.assertEqual(list(meses(None, "2006-12-01", todos).strftime("%Y-%m")), ["2006-11", "2006-12"])
        self.assertEqual(list(meses("2007-01-01", None, todos).strftime("%Y-%m")), ["2007-01", "2007-02", "2007-03"])


class TestLectoresConVersionesReales(unittest.TestCase):
    """Se saltean si las versiones no están en esta PC (los crudos no van a Git)."""

    def version(self, patron: str) -> Path:
        encontradas = sorted(VERSIONES_INDEC.glob(patron))
        if not encontradas:
            self.skipTest(f"falta la versión {patron}")
        return encontradas[-1]

    def test_sipm_desde_1996(self):
        from bloques.precios.mayoristas_icc import COLUMNAS_1996
        from lectores.indec_precios_productor import leer_sipm_historica
        tabla = leer_sipm_historica(self.version("sipm-dde1996__*.xls.gz"), COLUMNAS_1996)["mensual"]
        self.assertEqual(len(tabla), 238)  # 01/1996 a 10/2015
        self.assertAlmostEqual(tabla.loc["2001-12-01", "ipim_nivel_general_indice"], 100.22)  # celda con texto "100,22"
        self.assertAlmostEqual(tabla.loc["2003-04-01", "ipib_nacionales_indice"], 209.09)  # celda con texto "209.09"
        self.assertTrue(math.isnan(tabla.loc["2011-11-01", "ipib_importados_indice"]))  # vacía en la fuente
        self.assertEqual(int(tabla.isna().sum().sum()), 1)

    def test_sipm_1956_1995_con_un_anio_numerico(self):
        from bloques.precios.mayoristas_icc import COLUMNAS_1956
        from lectores.indec_precios_productor import leer_sipm_historica
        leido = leer_sipm_historica(self.version("sipm-serie56-95__*.xls.gz"), COLUMNAS_1956)
        self.assertEqual(len(leido["mensual"]), 480)
        self.assertIn(1970, leido["anual"].index)  # la celda del año 1970 es el número 1970.0

    def test_ipim_desde_1993_con_hojas_de_distinta_forma(self):
        from lectores.indec_precios_productor import leer_ipim_dde1993_nivel_general
        serie = leer_ipim_dde1993_nivel_general(self.version("IPIM-dde1993__*.xls.gz"))
        self.assertTrue(pd.date_range("1993-01-01", "2015-10-01", freq="MS").equals(serie.index))
        self.assertAlmostEqual(serie.loc["1995-12-01"], 107.73)  # hoja 1995: los meses están en la fila 20
        self.assertAlmostEqual(serie.loc["2010-01-01"], 396.84)  # hoja 2010: el año está dos filas arriba
        self.assertAlmostEqual(serie.loc["1993"].mean(), 100.0, places=6)

    def test_icc_fechas_dia_mes_anio(self):
        from lectores.indec_precios_productor import leer_icc_csv
        tabla = leer_icc_csv(self.version("indice_icc_variacion_general_capitulos__*.csv.gz"))
        self.assertEqual(tabla.index.min(), pd.Timestamp("2015-11-01"))
        self.assertAlmostEqual(tabla.loc["2015-11-01", "nivel_general"], 0.852011053116386, places=9)


if __name__ == "__main__":
    unittest.main()
