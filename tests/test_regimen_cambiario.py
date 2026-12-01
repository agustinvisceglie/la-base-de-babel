"""
Tests del régimen cambiario (bloques/sector_externo/regimen_cambiario.py; criterios, sección 11).

Qué hace: verifica que
    - las marcas diarias salgan del estado inicial (01/01/2004: libre, no, no) cambiado en cada fecha de
      vigencia, y que antes de 2004 no haya filas;
    - un mes cuente como cepo con 0,5 o más de sus días en cepo, y los meses de transición queden marcados;
    - el control del registro detecte normas de la misma fecha que se contradicen y enlaces no oficiales;
    - el registro real (datos/registros/hitos_cambiarios.csv) dé exactamente los tramos de la sección 11.3.
Fuentes: tablas armadas en el test y el registro de hitos del repositorio.
Genera: nada.

Uso (desde la raíz del repositorio):
    .venv/Scripts/python -m unittest discover -s tests -v
"""

import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

import pandas as pd

from bloques.sector_externo import regimen_cambiario as rc


def hito(fecha, norma, personas="", empresas="", encaje="", enlace="https://www.bcra.gob.ar/archivos/Pdfs/comytexord/A1.pdf",
         verificado="2016-02-29"):
    return {"id": "1", "fecha_vigencia": pd.Timestamp(fecha), "norma": norma, "organismo": "BCRA", "fecha_norma": fecha,
            "publicacion_boletin_oficial": "", "que_hizo": "prueba", "regimen_personas_desde": personas,
            "controles_empresas_desde": empresas, "encaje_ingresos_desde": encaje, "vigencia_en_el_texto": "con vigencia",
            "enlace": enlace, "ficha_infoleg": "", "verificado_el": pd.Timestamp(verificado)}


class TestMarcas(unittest.TestCase):
    def setUp(self):
        # Cepo del 31/10/2011 al 16/12/2015 (fin el 17/12) y encaje del 10/06/2005 al 17/12/2015 (fin el 18/12).
        self.hitos = pd.DataFrame([hito("2005-06-10", "Dec. 616", encaje="sí"), hito("2011-10-31", "A 5239", "cepo", "sí"),
                                   hito("2015-12-17", "A 5850", "libre", "no"), hito("2015-12-18", "Res. 3", encaje="no")])

    def test_diario_y_tramos(self):
        diario = rc.marcas_diarias(self.hitos)
        self.assertEqual(diario.index[0], pd.Timestamp("2004-01-01"))   # antes de 2004 no hay filas
        self.assertEqual(diario.index[-1], pd.Timestamp("2016-02-29"))  # hasta la última verificación
        self.assertEqual(diario.loc["2011-10-30", "regimen_personas"], "libre")
        self.assertEqual(diario.loc["2011-10-31", "regimen_personas"], "cepo")
        self.assertEqual(diario.loc["2015-12-16", "regimen_personas"], "cepo")
        self.assertEqual(diario.loc["2015-12-17", "regimen_personas"], "libre")
        self.assertEqual(rc.tramos(diario, "encaje_ingresos"), [("sí", "2005-06-10", "2015-12-17")])
        self.assertEqual(rc.tramos(diario, "regimen_personas"), [("cepo", "2011-10-31", "2015-12-16")])

    def test_mes_cepo_con_la_mitad_de_los_dias_o_mas(self):
        tabla = rc.mensual(rc.marcas_diarias(self.hitos))
        self.assertAlmostEqual(tabla.loc["2015-12-01", "personas_cepo_prop_dias"], 16 / 31)
        self.assertEqual(tabla.loc["2015-12-01", "mes_cepo"], "sí")       # 16 de 31 días: 0,516
        self.assertAlmostEqual(tabla.loc["2011-10-01", "personas_cepo_prop_dias"], 1 / 31)
        self.assertEqual(tabla.loc["2011-10-01", "mes_cepo"], "no")
        self.assertEqual(tabla.loc["2011-10-01", "mes_de_transicion"], "sí")
        self.assertEqual(tabla.loc["2012-05-01", "mes_de_transicion"], "no")
        self.assertEqual(tabla.index[-1], pd.Timestamp("2016-02-01"))      # febrero de 2016 está completo

    def test_registro_con_problemas(self):
        malo = pd.concat([self.hitos, pd.DataFrame([hito("2011-10-31", "RG 3210", "libre", enlace="https://www.otro-sitio.com/x.pdf")])])
        problemas = rc.problemas_del_registro(malo[rc.COLUMNAS_HITOS])
        self.assertTrue(any("se contradicen en regimen_personas" in p for p in problemas))
        self.assertTrue(any("enlace no oficial" in p for p in problemas))
        sin_ficha = pd.DataFrame([hito("2019-09-01", "DNU 609/2019", enlace="https://servicios.infoleg.gob.ar/infolegInternet/anexos/1/327566/norma.htm")])
        self.assertTrue(any("falta la ficha de InfoLEG" in p for p in rc.problemas_del_registro(sin_ficha[rc.COLUMNAS_HITOS])))
        self.assertEqual(rc.problemas_del_registro(self.hitos[rc.COLUMNAS_HITOS]), [])


class TestRegistroReal(unittest.TestCase):
    def test_hitos_dan_los_tramos_de_la_seccion_11_3(self):
        hitos = rc.leer_hitos()
        self.assertEqual(rc.problemas_del_registro(hitos), [])
        diario = rc.marcas_diarias(hitos)
        for marca in rc.MARCAS:
            self.assertEqual(rc.tramos(diario, marca), rc.TRAMOS_11_3[marca])


if __name__ == "__main__":
    unittest.main()
