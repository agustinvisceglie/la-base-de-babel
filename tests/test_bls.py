"""
Tests del lector del BLS (lectores/bls.py) después de la revisión de fuentes del 01/12/2026.

Qué hace: verifica que
    - sin clave de la API v2, el CPI-U salga de las versiones guardadas y no se consulte el BLS;
    - la clave se lea de la variable de entorno BLS_API_KEY o del archivo .env de la raíz (la variable manda);
    - con clave, la descarga frene hasta que el uso con clave esté habilitado.
Fuentes: ninguna (todo simulado). Genera: nada.

Uso (desde la raíz del repositorio):
    .venv/Scripts/python -m unittest discover -s tests -v
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from comun.descargas import DescargaFrenada
from lectores import bls


class TestBls(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        self.raiz = Path(self.carpeta.name)
        entorno = {k: v for k, v in os.environ.items() if k != bls.VARIABLE_CLAVE}
        self.parches = [mock.patch.dict(os.environ, entorno, clear=True), mock.patch.object(bls, "RAIZ", self.raiz)]
        for parche in self.parches:
            parche.start()

    def tearDown(self):
        for parche in reversed(self.parches):
            parche.stop()
        self.carpeta.cleanup()

    def test_sin_clave_usa_las_versiones_guardadas(self):
        with mock.patch.object(bls, "version_registrada", side_effect=lambda ruta: {"version": Path(ruta).name}) as guardada, \
                mock.patch.object(bls, "descargar_condicional") as descarga:
            registros = bls.descargar_cpi()
        descarga.assert_not_called()
        self.assertEqual([r["version"] for r in registros],
                         ["CUUR0000SA0_2004_2013.json", "CUUR0000SA0_2014_2023.json", "CUUR0000SA0_2024_2033.json"])
        self.assertEqual(guardada.call_count, 3)

    def test_clave_del_entorno_o_del_archivo_env(self):
        self.assertIsNone(bls.clave_api())
        (self.raiz / ".env").write_text("OTRA=1\nBLS_API_KEY = \"desde-archivo\"\n", encoding="utf-8")
        self.assertEqual(bls.clave_api(), "desde-archivo")
        with mock.patch.dict(os.environ, {bls.VARIABLE_CLAVE: "desde-entorno"}):
            self.assertEqual(bls.clave_api(), "desde-entorno")

    def test_con_clave_frena_hasta_habilitarla(self):
        with mock.patch.dict(os.environ, {bls.VARIABLE_CLAVE: "una-clave"}), \
                mock.patch.object(bls, "descargar_condicional") as descarga:
            with self.assertRaises(DescargaFrenada):
                bls.descargar_cpi()
        descarga.assert_not_called()


if __name__ == "__main__":
    unittest.main()
