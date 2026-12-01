"""
Tests de comun/descargas.py (versiones comprimidas y descarga condicional por Last-Modified o ETag).

Qué hace: verifica que
    - cada versión se guarde comprimida (.gz), con el hash del original, sin duplicar una versión
      vieja sin comprimir del mismo contenido, y que una republicación solo anote la fecha;
    - la descarga condicional baje solo si cambió el Last-Modified (o el ETag), no deje copia
      "vigente", y frene sin bajar si la fuente no responde;
    - una fuente sin Last-Modified ni ETag (regla 8): si es chica (menos de 50 MB) se baje, se compare
      el hash y, si no cambió, solo se anote en el registro de la corrida (no en versiones_crudos.csv);
      si es grande o no se sabe cuánto pesa, frene sin bajar;
    - los modos sin descargar y crudos al AAAA-MM-DD no usen internet y elijan la versión correcta
      (crudos al = la última versión BAJADA hasta esa fecha, según la fecha de descarga);
    - las versiones viejas sin comprimir se compriman verificando el hash antes de borrar el original;
    - el límite de 1 GB frene sin ok y deje pasar con el ok de la corrida.
Fuentes: ninguna (la fuente HTTP se simula; todo pasa en una carpeta temporal).
Genera: nada.

Uso (desde la raíz del repositorio):
    .venv/Scripts/python -m unittest discover -s tests -v
"""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

import pandas as pd

from comun import descargas as d

URL = "https://www.indec.gob.ar/ftp/cuadros/economia/prueba.xls"


class BaseTemporal(unittest.TestCase):
    """Cada test corre con la raíz, los crudos y el registro en una carpeta temporal."""

    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        self.raiz = Path(self.carpeta.name)
        self.parches = [mock.patch.object(d, "RAIZ", self.raiz),
                        mock.patch.object(d, "CRUDOS", self.raiz / "datos" / "crudos"),
                        mock.patch.object(d, "REGISTRO_VERSIONES", self.raiz / "datos" / "registros" / "versiones_crudos.csv")]
        for parche in self.parches:
            parche.start()
        d.configurar()
        self.contenido = {"actual": b"anio,valor\n2026,1\n"}
        self.ahora = pd.Timestamp("2026-11-25 10:00")  # fecha de descarga simulada

    def tearDown(self):
        d.configurar()
        for parche in self.parches:
            parche.stop()
        self.carpeta.cleanup()

    def bajar_simulado(self, url, destino, **_):
        destino = Path(destino)
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(self.contenido["actual"])
        return d._registro(url, destino, self.ahora, reusado=False)

    def registro(self):
        return pd.read_csv(d.REGISTRO_VERSIONES, dtype=str)


class TestVersionesComprimidas(BaseTemporal):

    def test_version_gz_con_hash_del_original(self):
        archivo = self.raiz / "datos" / "crudos" / "indec" / "a.csv"
        archivo.parent.mkdir(parents=True)
        archivo.write_bytes(b"x,y\n1,2\n")
        registro = d._registro(URL, archivo, pd.Timestamp("2026-11-25 10:00"), reusado=False)
        resultado = d.guardar_version(registro, "2026-11-19T18:51:19+00:00")
        version = self.raiz / resultado["version"]
        self.assertTrue(version.name.endswith(".csv.gz"))
        self.assertEqual(d.sha256_de(version), registro["sha256"])
        self.assertEqual(d.leer_bytes(version).read(), b"x,y\n1,2\n")
        fila = self.registro().iloc[0]
        self.assertEqual(fila["organismo"], "indec")
        self.assertEqual(fila["sha256"], registro["sha256"])

    def test_no_duplica_una_version_vieja_sin_comprimir(self):
        archivo = self.raiz / "datos" / "crudos" / "secretaria_energia" / "b.csv"
        (archivo.parent / "versiones").mkdir(parents=True)
        archivo.write_bytes(b"z\n3\n")
        registro = d._registro(URL, archivo, pd.Timestamp("2026-11-25 10:00"), reusado=False)
        vieja = archivo.parent / "versiones" / f"b__2026-10-22__{registro['sha256'][:12]}.csv"
        vieja.write_bytes(b"z\n3\n")
        resultado = d.guardar_version(registro, "2026-11-22T21:00:55")
        self.assertFalse(resultado["version_nueva"])
        self.assertEqual(Path(resultado["version"]).name, vieja.name)
        self.assertEqual(len(list((archivo.parent / "versiones").iterdir())), 1)

    def test_republicacion_solo_anota_la_fecha(self):
        archivo = self.raiz / "datos" / "crudos" / "indec" / "c.csv"
        archivo.parent.mkdir(parents=True)
        archivo.write_bytes(b"w\n4\n")
        registro = d._registro(URL, archivo, pd.Timestamp("2026-11-25 10:00"), reusado=False)
        d.guardar_version(registro, "2026-11-18T10:00:00")
        d.guardar_version(registro, "2026-11-24T10:00:00")
        d.guardar_version(registro, "2026-11-24T10:00:00")
        self.assertEqual(list(self.registro()["fecha_publicacion"]), ["2026-11-18T10:00:00", "2026-11-24T10:00:00"])
        self.assertEqual(len(list((archivo.parent / "versiones").iterdir())), 1)


class TestDescargaCondicional(BaseTemporal):

    def correr(self, metadatos):
        with mock.patch.object(d, "metadatos_http", return_value=metadatos), \
                mock.patch.object(d, "descargar", side_effect=self.bajar_simulado) as bajar:
            resultado = d.descargar_condicional(URL, "indec", "prueba.xls")
        return resultado, bajar

    def test_baja_la_primera_vez_y_no_deja_copia_vigente(self):
        resultado, bajar = self.correr({"fecha_publicacion": "2026-11-19T18:51:19+00:00", "etag": '"abc"', "bytes": 18})
        self.assertEqual(bajar.call_count, 1)
        self.assertTrue(resultado["descargado"])
        crudos = self.raiz / "datos" / "crudos" / "indec"
        self.assertEqual([p.name for p in crudos.iterdir() if p.is_file()], [])  # solo queda versiones/
        self.assertEqual(self.registro().iloc[0]["origen_fecha"], "encabezado Last-Modified")

    def test_version_registrada_sin_fecha_se_baja_y_compara_el_hash(self):
        """Los crudos registrados del 18/11 no tienen fecha de publicación anotada: ante una fuente
        con Last-Modified se bajan y, si el contenido es el mismo, solo se anota la fecha."""
        archivo = self.raiz / "datos" / "crudos" / "indec" / "prueba.xls"
        archivo.parent.mkdir(parents=True)
        archivo.write_bytes(self.contenido["actual"])
        registro = d._registro(URL, archivo, pd.Timestamp("2026-11-18 10:57"), reusado=False)
        d.guardar_version(registro, None, origen_fecha="no informada al bajar")
        archivo.unlink()
        resultado, bajar = self.correr({"fecha_publicacion": "2026-11-19T18:51:19+00:00", "etag": '"abc"', "bytes": 18})
        self.assertEqual(bajar.call_count, 1)
        self.assertFalse(resultado["version_nueva"])
        self.assertEqual(list(self.registro()["fecha_publicacion"].fillna("")), ["", "2026-11-19T18:51:19+00:00"])

    def test_mismo_last_modified_no_baja(self):
        metadatos = {"fecha_publicacion": "2026-11-19T18:51:19+00:00", "etag": '"abc"', "bytes": 18}
        self.correr(metadatos)
        resultado, bajar = self.correr(metadatos)
        self.assertEqual(bajar.call_count, 0)
        self.assertFalse(resultado["descargado"])

    def test_last_modified_nuevo_baja_y_guarda_otra_version(self):
        self.correr({"fecha_publicacion": "2026-11-19T18:51:19+00:00", "etag": '"abc"', "bytes": 18})
        self.contenido["actual"] = b"anio,valor\n2026,2\n"
        resultado, bajar = self.correr({"fecha_publicacion": "2026-12-17T18:00:00+00:00", "etag": '"def"', "bytes": 18})
        self.assertEqual(bajar.call_count, 1)
        self.assertTrue(resultado["version_nueva"])
        self.assertEqual(len(self.registro()), 2)

    def test_solo_etag_igual_no_baja(self):
        self.correr({"fecha_publicacion": None, "etag": 'W/"1"', "bytes": 18})
        resultado, bajar = self.correr({"fecha_publicacion": None, "etag": 'W/"1"', "bytes": 18})
        self.assertEqual(bajar.call_count, 0)

    def test_sin_fecha_grande_frena_sin_bajar(self):
        with mock.patch.object(d, "metadatos_http", return_value={"fecha_publicacion": None, "etag": None, "bytes": 60_000_000}), \
                mock.patch.object(d, "descargar") as bajar:
            with self.assertRaises(d.DescargaFrenada):
                d.descargar_condicional(URL, "indec", "prueba.xls")
            bajar.assert_not_called()

    def test_sin_fecha_y_sin_tamanio_conocido_frena_sin_bajar(self):
        with mock.patch.object(d, "metadatos_http", return_value={"fecha_publicacion": None, "etag": None, "bytes": None}), \
                mock.patch.object(d, "descargar") as bajar:
            with self.assertRaises(d.DescargaFrenada):
                d.descargar_condicional(URL, "indec", "prueba.xls")
            bajar.assert_not_called()

    def test_sin_fecha_chica_baja_compara_el_hash_y_anota(self):
        sin_fecha = {"fecha_publicacion": None, "etag": None, "bytes": 18}
        primera, _ = self.correr(sin_fecha)                       # versión nueva, con la fecha de descarga
        segunda, bajar = self.correr(sin_fecha)                   # mismo contenido: solo se anota
        self.assertEqual(bajar.call_count, 1)
        self.assertTrue(primera["version_nueva"])
        self.assertFalse(segunda["version_nueva"])
        self.assertEqual(primera["version"], segunda["version"])
        self.contenido["actual"] = b"anio,valor\n2026,7\n"
        tercera, _ = self.correr(sin_fecha)                       # cambió: versión nueva
        self.assertTrue(tercera["version_nueva"])
        # La verificación sin cambios va al registro de la corrida (lo que devuelve), no al de versiones.
        self.assertTrue(segunda["verificado_sin_cambios"])
        self.assertEqual(segunda["origen_fecha"], d.ORIGEN_SIN_FECHA_SIN_CAMBIOS)
        self.assertFalse(tercera["verificado_sin_cambios"])
        registro = self.registro()
        self.assertEqual(list(registro["origen_fecha"]), [d.ORIGEN_SIN_FECHA, d.ORIGEN_SIN_FECHA])
        self.assertTrue(registro["fecha_publicacion"].isna().all())
        self.assertEqual(len(list((self.raiz / "datos" / "crudos" / "indec" / "versiones").iterdir())), 2)

    def test_mismo_contenido_no_guarda_otra_version(self):
        """Fuente sin fecha cuya respuesta cambia fuera de los datos (como el tiempo de respuesta de la
        API del BLS): si el comparador dice que los datos son los mismos, no se guarda otra versión."""
        sin_fecha = {"fecha_publicacion": None, "etag": None, "bytes": 30}

        def datos(contenido: bytes) -> bytes:  # compara todo menos la primera línea ("sobre" de la respuesta)
            return contenido.split(b"\n", 1)[1]

        def correr():
            with mock.patch.object(d, "metadatos_http", return_value=sin_fecha), \
                    mock.patch.object(d, "descargar", side_effect=self.bajar_simulado):
                return d.descargar_condicional(URL, "bls", "cpi.json", mismo_contenido=lambda v, n: datos(v) == datos(n))
        self.contenido["actual"] = b"tiempo=20\nanio,valor\n2026,1\n"
        primera = correr()
        self.contenido["actual"] = b"tiempo=35\nanio,valor\n2026,1\n"
        segunda = correr()
        self.assertTrue(primera["version_nueva"])
        self.assertTrue(segunda["verificado_sin_cambios"])
        self.assertEqual(segunda["version"], primera["version"])
        self.assertEqual(segunda["origen_fecha"], d.ORIGEN_SIN_FECHA_MISMO_CONTENIDO)
        self.contenido["actual"] = b"tiempo=40\nanio,valor\n2026,9\n"
        tercera = correr()
        self.assertTrue(tercera["version_nueva"])
        self.assertEqual(len(self.registro()), 2)

    def test_si_el_comparador_frena_no_queda_el_temporal_ni_una_version(self):
        """La API del BLS sin cupo diario responde un error: el comparador frena (DescargaFrenada), no se
        guarda una versión y no queda el archivo temporal .descarga con la respuesta de error."""
        sin_fecha = {"fecha_publicacion": None, "etag": None, "bytes": 30}

        def comparar(viejo: bytes, nuevo: bytes) -> bool:
            if nuevo.startswith(b"error"):
                raise d.DescargaFrenada("la API no devolvió datos")
            return viejo == nuevo

        def correr():
            with mock.patch.object(d, "metadatos_http", return_value=sin_fecha), \
                    mock.patch.object(d, "descargar", side_effect=self.bajar_simulado):
                return d.descargar_condicional(URL, "bls", "cpi.json", mismo_contenido=comparar)
        self.contenido["actual"] = b"anio,valor\n2026,1\n"
        correr()
        self.contenido["actual"] = b"error: sin cupo diario\n"
        with self.assertRaises(d.DescargaFrenada):
            correr()
        self.assertEqual(list((self.raiz / "datos" / "crudos" / "bls").glob("*.descarga")), [])
        self.assertEqual(len(self.registro()), 1)

    def test_sin_fecha_ni_tamanio_de_la_fuente_usa_el_de_la_ultima_version(self):
        self.correr({"fecha_publicacion": None, "etag": None, "bytes": 18})
        resultado, bajar = self.correr({"fecha_publicacion": None, "etag": None, "bytes": None})
        self.assertEqual(bajar.call_count, 1)  # la última versión pesa 18 bytes: es chica
        self.assertFalse(resultado["version_nueva"])

    def test_fuente_sin_respuesta_frena_sin_bajar(self):
        with mock.patch.object(d, "metadatos_http", return_value=None), mock.patch.object(d, "descargar") as bajar:
            with self.assertRaises(d.DescargaFrenada):
                d.descargar_condicional(URL, "indec", "prueba.xls")
            bajar.assert_not_called()

    def test_sin_descargar_y_crudos_al_no_usan_internet(self):
        self.ahora = pd.Timestamp("2026-10-21 10:00")  # bajada el 21/10
        self.correr({"fecha_publicacion": "2026-10-20T10:00:00+00:00", "etag": '"a"', "bytes": 18})
        self.contenido["actual"] = b"anio,valor\n2026,9\n"
        self.ahora = pd.Timestamp("2026-11-20 10:00")  # bajada el 20/11
        self.correr({"fecha_publicacion": "2026-11-19T10:00:00+00:00", "etag": '"b"', "bytes": 18})
        with mock.patch.object(d, "metadatos_http") as encabezados, mock.patch.object(d, "descargar") as bajar:
            d.configurar(sin_descargar=True)
            ultima = d.descargar_condicional(URL, "indec", "prueba.xls")
            d.configurar(crudos_al="2026-10-31")
            al_31_10 = d.descargar_condicional(URL, "indec", "prueba.xls")
            d.configurar(crudos_al="2026-09-30")
            with self.assertRaises(d.DescargaFrenada):
                d.descargar_condicional(URL, "indec", "prueba.xls")
            encabezados.assert_not_called()
            bajar.assert_not_called()
        self.assertEqual(d.leer_bytes(ultima["version"]).read(), b"anio,valor\n2026,9\n")
        self.assertEqual(d.leer_bytes(al_31_10["version"]).read(), b"anio,valor\n2026,1\n")

    def test_crudos_al_con_hora(self):
        """--crudos-al acepta "AAAA-MM-DD HH:MM": distingue dos descargas del mismo día."""
        self.ahora = pd.Timestamp("2026-11-25 10:48")
        self.correr({"fecha_publicacion": "2026-11-24T10:00:00+00:00", "etag": '"a"', "bytes": 18})
        self.contenido["actual"] = b"anio,valor\n2026,5\n"
        self.ahora = pd.Timestamp("2026-11-25 12:52")
        self.correr({"fecha_publicacion": "2026-11-25T12:00:00+00:00", "etag": '"b"', "bytes": 18})
        d.configurar(crudos_al="2026-11-25 10:59")
        self.assertEqual(d.leer_bytes(d.descargar_condicional(URL, "indec", "prueba.xls")["version"]).read(), b"anio,valor\n2026,1\n")
        d.configurar(crudos_al="2026-11-25")
        self.assertEqual(d.leer_bytes(d.descargar_condicional(URL, "indec", "prueba.xls")["version"]).read(), b"anio,valor\n2026,5\n")

    def test_crudos_al_usa_la_fecha_de_descarga_no_la_de_publicacion(self):
        # Publicada el 20/10 pero bajada recién el 05/11: al 31/10 no la teníamos.
        self.ahora = pd.Timestamp("2026-11-05 09:00")
        self.correr({"fecha_publicacion": "2026-10-20T10:00:00+00:00", "etag": '"a"', "bytes": 18})
        d.configurar(crudos_al="2026-10-31")
        with self.assertRaises(d.DescargaFrenada):
            d.descargar_condicional(URL, "indec", "prueba.xls")
        d.configurar(crudos_al="2026-11-05")  # el día de la descarga cuenta (inclusive)
        self.assertEqual(d.leer_bytes(d.descargar_condicional(URL, "indec", "prueba.xls")["version"]).read(),
                         b"anio,valor\n2026,1\n")


class TestComprimirVersionesViejas(BaseTemporal):
    """comun/comprimir_versiones.py: versiones sin comprimir de antes del Paso 3a."""

    def version_vieja(self, contenido: bytes, sha256: str | None = None):
        carpeta = self.raiz / "datos" / "crudos" / "secretaria_energia" / "versiones"
        carpeta.mkdir(parents=True, exist_ok=True)
        original = carpeta / "serie__2026-10-21__abc.csv"
        original.write_bytes(contenido)
        fila = {"organismo": "secretaria_energia", "recurso": "r", "archivo": "datos/crudos/secretaria_energia/serie.csv",
                "version": original.relative_to(self.raiz).as_posix(), "url": URL, "fecha_publicacion": "2026-10-21T05:09:09",
                "origen_fecha": "portal CKAN (last_modified)", "etag": None, "fecha_descarga": "2026-11-18 11:38",
                "bytes": len(contenido), "sha256": sha256 or d.sha256_de(original)}
        d._anotar(fila)
        return original

    def test_comprime_verifica_actualiza_el_registro_y_borra_solo_con_ok(self):
        from comun.comprimir_versiones import comprimir_versiones
        original = self.version_vieja(b"a,b\n1,2\n" * 100)
        antes = self.registro()
        tabla = comprimir_versiones(borrar_originales=False)
        despues = self.registro()
        self.assertTrue(original.exists())                                   # sin ok, no se borra
        self.assertEqual(despues.loc[0, "version"], antes.loc[0, "version"] + ".gz")
        otras = [c for c in antes.columns if c != "version"]
        self.assertTrue(despues[otras].equals(antes[otras]))                 # hash, fechas y bytes iguales
        self.assertTrue(tabla.loc[0, "hash_gz_ok"])
        self.assertEqual(d.sha256_de(self.raiz / despues.loc[0, "version"]), antes.loc[0, "sha256"])

    def test_borra_el_original_despues_de_verificar(self):
        from comun.comprimir_versiones import comprimir_versiones
        original = self.version_vieja(b"c,d\n3,4\n")
        tabla = comprimir_versiones(borrar_originales=True)
        self.assertFalse(original.exists())
        self.assertTrue(tabla.loc[0, "original_borrado"])
        self.assertTrue((original.parent / (original.name + ".gz")).exists())

    def test_hash_distinto_frena_sin_tocar_nada(self):
        from comun.comprimir_versiones import comprimir_versiones
        original = self.version_vieja(b"e,f\n5,6\n", sha256="0" * 64)
        antes = self.registro()
        with self.assertRaises(RuntimeError):
            comprimir_versiones(borrar_originales=True)
        self.assertTrue(original.exists())
        self.assertTrue(self.registro().equals(antes))


class TestLimiteDeUnGB(BaseTemporal):
    revision = pd.DataFrame([{"archivo": "a", "estado": "cambió", "publicacion_registrada": None,
                              "publicacion_fuente": "x", "bytes_a_bajar": 1_200_000_000}])

    def test_sin_ok_frena(self):
        with self.assertRaises(d.DescargaFrenada):
            d.autorizar_descarga(self.revision)

    def test_con_el_ok_de_la_corrida_pasa(self):
        d.configurar(ok_mas_de_1gb=True)
        self.assertEqual(len(d.autorizar_descarga(self.revision)), 1)

    def test_sin_fecha_grande_frena_aunque_haya_ok(self):
        d.configurar(ok_mas_de_1gb=True)
        revision = self.revision.assign(estado="sin fecha, grande o sin tamaño")
        with self.assertRaises(d.DescargaFrenada):
            d.autorizar_descarga(revision)

    def test_sin_fecha_chica_se_baja(self):
        revision = self.revision.assign(estado="sin fecha, chica", bytes_a_bajar=2_272)
        self.assertEqual(len(d.autorizar_descarga(revision)), 1)


class TestTopeDeApi(BaseTemporal):
    """Regla 8, precisión (c): una API que no informa el tamaño se baja con tope de 5 MB y se corta si lo supera."""

    def respuesta(self, bloques):
        falsa = mock.MagicMock()
        falsa.__enter__.return_value = falsa
        falsa.iter_content.return_value = bloques
        return falsa

    def test_descarga_que_supera_el_tope_se_corta_y_no_deja_nada(self):
        destino = self.raiz / "x.json"
        with mock.patch.object(d, "esperar_turno"), \
                mock.patch.object(d.requests, "get", return_value=self.respuesta([b"a" * 600, b"a" * 600])):
            with self.assertRaises(d.DescargaFrenada):
                d.descargar("https://api.ejemplo.gob.ar/x", destino, tope_bytes=1000)
        self.assertFalse(destino.exists())
        self.assertEqual(list(self.raiz.glob("*.parcial")), [])

    def test_api_sin_tamanio_se_baja_con_tope(self):
        sin_nada = {"fecha_publicacion": None, "etag": None, "bytes": None}
        topes = []

        def bajar(url, destino, tope_bytes=None, **_):
            topes.append(tope_bytes)
            return self.bajar_simulado(url, destino)
        with mock.patch.object(d, "metadatos_http", return_value=sin_nada), mock.patch.object(d, "descargar", side_effect=bajar):
            with self.assertRaises(d.DescargaFrenada):
                d.descargar_condicional(URL, "bcra", "api.json")      # no es API: frena sin bajar
            d.descargar_condicional(URL, "bcra", "api.json", es_api=True)
        self.assertEqual(topes, [d.TOPE_API_BYTES])


class TestEsperarTurno(unittest.TestCase):
    """Regla 11: al menos 5 segundos entre consultas al mismo sitio (o su Crawl-delay, si es mayor)."""

    def test_pausa_por_sitio(self):
        reloj, dormido = [100.0], []

        def dormir(segundos):
            dormido.append(round(segundos, 6))
            reloj[0] += segundos

        with mock.patch.object(d, "_ULTIMA_CONSULTA", {}), mock.patch.object(d, "CRAWL_DELAY", {"lento.gob.ar": 10.0}), \
                mock.patch.object(d.time, "monotonic", side_effect=lambda: reloj[0]), mock.patch.object(d.time, "sleep", side_effect=dormir):
            d.esperar_turno("https://www.bcra.gob.ar/a.pdf")    # primera consulta al sitio: no espera
            reloj[0] += 2.0
            d.esperar_turno("https://www.bcra.gob.ar/b.pdf")    # 2 segundos después: espera 3
            d.esperar_turno("https://www.indec.gob.ar/c.xls")   # otro sitio: no espera
            reloj[0] += 6.0
            d.esperar_turno("https://www.bcra.gob.ar/d.pdf")    # ya pasaron más de 5: no espera
            d.esperar_turno("https://lento.gob.ar/x")
            d.esperar_turno("https://lento.gob.ar/y")           # Crawl-delay de 10: espera 10
        self.assertEqual(dormido, [3.0, 10.0])

    def test_sitio_frenado_no_se_consulta(self):
        with mock.patch.object(d, "SITIOS_FRENADOS", {"api.bls.gov": "robots.txt prohíbe todo"}), \
                mock.patch.object(d.requests, "head") as head, mock.patch.object(d.requests, "get") as get:
            with self.assertRaises(d.DescargaFrenada):
                d.metadatos_http("https://api.bls.gov/publicAPI/v2/timeseries/data/CUUR0000SA0")
            with self.assertRaises(d.DescargaFrenada):
                d.metadatos_get("https://api.bls.gov/publicAPI/v2/timeseries/data/CUUR0000SA0")
            head.assert_not_called()
            get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
