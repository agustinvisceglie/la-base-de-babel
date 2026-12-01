"""
Tests de las piezas del Paso 3d (datos de la nota 1).

Qué hace: verifica que
    - la regla del PIB nominal de la sección 24.2 (comun/pib_nominal.py) aplique la fórmula del trimestre
      transcurrido (EMAE x IPC) y despeje el trimestre futuro para que el promedio anual dé el del REM;
    - la descomposición precio-cantidad (método B) no deje residuo y valúe cada efecto como dice la fórmula;
    - el CPI-U complete un mes sin dato con la media geométrica de sus vecinos;
    - se lea el texto del informe de balanza de pagos de la página del INDEC;
    - con versiones reales (si están en esta PC): el cuadro de variaciones de precios y cantidades del
      ICA en sus tres formatos, y el TCNPM del BCRA con meses escritos como texto.
Fuentes: tablas armadas en el test y, si están, versiones guardadas en datos/crudos/.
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

from bloques.energia.precio_cantidad import descomponer
from bloques.precios.cpi_eeuu import completar
from bloques.sector_externo.balanza_pagos import texto_del_informe
from comun import pib_nominal

VERSIONES_INDEC = RAIZ / "datos" / "crudos" / "indec" / "versiones"


class TestPibNominal(unittest.TestCase):
    def setUp(self):
        trimestres = pd.date_range("2025-01-01", "2026-04-01", freq="QS")  # 2025 completo y 2026T1-T2 publicados
        self.pib = pd.DataFrame({"pib_corrientes": [400.0, 440.0, 420.0, 460.0, 500.0, 560.0],
                                 "pib_constantes": [100.0, 110.0, 105.0, 115.0, 102.0, 112.0]}, index=trimestres)
        meses = pd.date_range("2025-01-01", "2026-09-01", freq="MS")
        self.emae = pd.Series(100.0, index=meses)
        self.emae.loc["2026-07-01":"2026-09-01"] = 103.0           # el 3T 2026 crece 3% interanual
        self.ipc = pd.Series([100.0 * 1.02 ** i for i in range(len(meses))], index=meses)  # 2% mensual
        self.rem_ipc = pd.Series(2.0, index=pd.date_range("2026-10-01", "2026-12-01", freq="MS"))
        self.rem_pib = pd.Series({2026: 1.0})

    def test_transcurrido_y_futuro(self):
        tabla = pib_nominal.estimar(self.pib, self.emae, self.ipc, self.rem_pib, self.rem_ipc, pd.Timestamp("2026-10-01"))
        t3 = tabla.loc["2026-07-01"]
        inflacion = 1.02 ** 12 - 1  # IPC al 2% mensual: la variación interanual del promedio trimestral es 1,02^12 - 1
        self.assertAlmostEqual(t3["pib_corrientes"], 420.0 * 1.03 * (1 + inflacion), places=6)
        self.assertTrue(t3["fuente"].startswith("estimado: trimestre transcurrido"))
        # El 4T se despeja para que el promedio anual real de 2026 sea 1% más alto que el de 2025.
        anual_2026 = tabla.loc["2026", "pib_constantes"].sum()
        self.assertAlmostEqual(anual_2026 / self.pib.loc["2025", "pib_constantes"].sum(), 1.01, places=9)
        self.assertTrue(tabla.loc["2026-10-01", "fuente"].startswith("estimado: trimestre futuro"))
        anual, doce = pib_nominal.anual_y_doce_meses(tabla)
        self.assertAlmostEqual(anual.loc[2025, "pib_corrientes"], 430.0)  # promedio de los trimestres anualizados
        self.assertEqual(anual.loc[2025, "fuente"], "INDEC")
        self.assertTrue(anual.loc[2026, "fuente"].startswith("estimado"))

    def test_sin_mediana_del_rem_frena(self):
        with self.assertRaises(ValueError):
            pib_nominal.estimar(self.pib, self.emae, self.ipc, pd.Series(dtype=float), self.rem_ipc, pd.Timestamp("2026-10-01"))


class TestPrecioCantidad(unittest.TestCase):
    def test_sin_residuo_y_formula(self):
        fechas = pd.date_range("2024-01-01", periods=13, freq="MS")
        expo = pd.Series([100.0] * 12 + [150.0], index=fechas)
        impo = pd.Series([40.0] * 12 + [30.0], index=fechas)
        precio_expo = pd.Series([100.0] * 12 + [120.0], index=fechas)   # precios +20%
        precio_impo = pd.Series([100.0] * 12 + [75.0], index=fechas)    # precios -25%
        tabla = descomponer(expo, impo, precio_expo, precio_impo, 12).loc["2025-01-01"]
        self.assertAlmostEqual(tabla["efecto_precio_expo_cye_musd"], 150 - 150 / 1.2)
        self.assertAlmostEqual(tabla["efecto_cantidad_expo_cye_musd"], 150 / 1.2 - 100)
        self.assertAlmostEqual(tabla["efecto_precio_impo_cyl_musd"], 30 - 30 / 0.75)
        self.assertAlmostEqual(tabla["efecto_precio_saldo_musd"] + tabla["efecto_cantidad_saldo_musd"], tabla["variacion_saldo_musd"])
        self.assertAlmostEqual(tabla["variacion_saldo_musd"], (150 - 30) - (100 - 40))


class TestCpiCompletado(unittest.TestCase):
    def test_media_geometrica(self):
        serie = pd.Series([324.8, None, 324.122], index=pd.date_range("2025-09-01", periods=3, freq="MS"))
        completa, fuente, detalle = completar(serie)
        self.assertAlmostEqual(completa["2025-10-01"], math.sqrt(324.8 * 324.122))
        self.assertTrue(fuente["2025-10-01"].startswith("estimado: media geométrica"))
        self.assertEqual(fuente["2025-09-01"], "BLS")
        self.assertEqual(len(detalle), 1)


class TestTextoBalanzaDePagos(unittest.TestCase):
    def test_lee_el_resumen(self):
        html = ("<p>Balanza de pagos: durante el segundo trimestre de 2026, la cuenta corriente de la balanza de pagos tuvo "
                "un superávit de USD 2.214 millones. Este resultado se explicó por los saldos positivos obtenidos en el balance "
                "comercial de bienes de USD 9.293 millones y en el ingreso secundario de USD 1.055 millones, que fueron "
                "parcialmente compensados por los saldos negativos registrados en el ingreso primario de USD 6.032 millones y "
                "en la balanza de servicios de USD 2.102 millones. Ver la versión en inglés</p>")
        carpeta = Path(__file__).resolve().parent
        ruta = carpeta / "_pagina_prueba.html"
        ruta.write_text(html, encoding="utf-8")
        try:
            leido = texto_del_informe({"version": str(ruta)})
        finally:
            ruta.unlink()
        self.assertEqual(leido["cuenta_corriente_musd"], 2214)
        self.assertEqual(leido["bienes_musd"], 9293)
        self.assertEqual(leido["ingreso_primario_musd"], -6032)
        self.assertEqual(leido["servicios_musd"], -2102)
        self.assertEqual(leido["ingreso_secundario_musd"], 1055)


class TestLectoresConVersionesReales(unittest.TestCase):
    """Se saltean si las versiones no están en esta PC (los crudos no van a Git)."""

    def version(self, patron: str) -> Path:
        encontradas = sorted(VERSIONES_INDEC.glob(patron))
        if not encontradas:
            self.skipTest(f"falta la versión {patron}")
        return encontradas[-1]

    def test_variaciones_de_precios_y_cantidades_en_tres_formatos(self):
        from lectores.indec import leer_variaciones_precio_cantidad
        viejo = leer_variaciones_precio_cantidad(self.version("ica_cuadros_20_01_26__*.xls.gz"))
        self.assertAlmostEqual(viejo["acumulado"]["cye"]["precio_pct"], -11.21535364)
        self.assertAlmostEqual(viejo["acumulado"]["cyl"]["precio_pct"], -15.73963586)
        nuevo = leer_variaciones_precio_cantidad(self.version("ica_cuadros_19_11_26__*.xls.gz"))
        self.assertAlmostEqual(nuevo["acumulado"]["cye"]["precio_pct"], 22.37856937772, places=6)
        febrero = leer_variaciones_precio_cantidad(self.version("ica_cuadros_19_03_25__*.xls.gz"))
        self.assertEqual(febrero["hojas"], {"mes": "c3", "acumulado": "c4"})  # el título del acumulado dice "Febrero"

    def test_tcnpm_con_meses_escritos_como_texto(self):
        from lectores.bcra import leer_tcnpm
        versiones = sorted((RAIZ / "datos" / "crudos" / "bcra" / "versiones").glob("com3500__*.xls.gz"))
        if not versiones:
            self.skipTest("falta la versión de com3500.xls")
        serie = leer_tcnpm(versiones[-1])
        esperado = pd.date_range(serie.index.min(), serie.index.max(), freq="MS")
        self.assertTrue(esperado.equals(serie.index))
        self.assertAlmostEqual(serie.loc["2009-01-01"], 3.464)  # en la hoja dice "Enero-09"


if __name__ == "__main__":
    unittest.main()
