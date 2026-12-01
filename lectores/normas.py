"""
Textos oficiales de las normas de los registros (Paso 4: hitos del régimen cambiario, criterios, sección 11).

Qué hace:
    - descargar_textos(): para cada fila de un registro de normas (por ejemplo,
      datos/registros/hitos_cambiarios.csv), baja el texto oficial de su columna `enlace` y lo guarda como
      versión comprimida, con su hash (comun/descargas.py). Sirve para que la fecha de vigencia de cada
      hito se pueda auditar contra el mismo documento que se leyó.
      Las Comunicaciones del BCRA informan Last-Modified; las páginas de InfoLEG no informan fecha: son
      chicas, así que se aplica la regla 8 (a) (se baja y se compara el hash con la última versión).
    - nombre_del_archivo(): el nombre con que se guarda cada texto (A5239.pdf, infoleg_106969.htm).
    Lector (sin criterios económicos): no interpreta las normas. La fecha de vigencia, la cita textual y
    el efecto de cada norma sobre las marcas se cargan a mano en el registro, con la norma y el enlace.

Fuentes: BCRA, Comunicaciones "A" (https://www.bcra.gob.ar/archivos/Pdfs/comytexord/A<número>.pdf), e
    InfoLEG, Ministerio de Justicia (https://servicios.infoleg.gob.ar/infolegInternet/anexos/.../norma.htm y
    la ficha verNorma.do?id=<id>), para decretos, resoluciones de la AFIP y del Ministerio de Hacienda.
    Regla 11 (revisado el 01/12/2026): el robots.txt del BCRA permite /archivos/Pdfs/ y no fija Crawl-delay
    (aviso legal, punto 3: reutilización citando la fuente); InfoLEG no tiene robots.txt. Se respetan 5
    segundos entre consultas al mismo sitio.
Genera: las versiones en datos/crudos/normas/versiones/ (registro en datos/registros/versiones_crudos.csv).
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from comun.descargas import descargar_condicional

DOMINIOS_OFICIALES = ("https://www.bcra.gob.ar/", "https://servicios.infoleg.gob.ar/")
FICHA_INFOLEG = "https://servicios.infoleg.gob.ar/infolegInternet/verNorma.do?id="
COLUMNAS_CON_ENLACES = ("enlace", "ficha_infoleg")  # texto de la norma y, si es del Boletín Oficial, su ficha


def nombre_del_archivo(enlace: str) -> str:
    """A5239.pdf para el BCRA; infoleg_<id>_norma.htm para un texto de InfoLEG e infoleg_ficha_<id>.htm para
    su ficha (dice la fecha de publicación en el Boletín Oficial). Frena con un enlace de otro sitio."""
    if not enlace.startswith(DOMINIOS_OFICIALES):
        raise ValueError(f"{enlace}: no es un enlace oficial de {DOMINIOS_OFICIALES}")
    ficha = re.search(r"verNorma\.do\?id=(\d+)$", enlace)
    if ficha:
        return f"infoleg_ficha_{ficha.group(1)}.htm"
    infoleg = re.search(r"/(\d+)/(norma|texact)\.htm$", enlace)
    return f"infoleg_{infoleg.group(1)}_{infoleg.group(2)}.htm" if infoleg else Path(enlace).name


def descargar_textos(registro: pd.DataFrame) -> list[dict]:
    """Baja (si cambió) cada enlace distinto del registro: el texto de la norma y, si la tiene, la ficha de
    InfoLEG. Entre dos consultas al mismo sitio espera lo que pide la regla 11 (comun/descargas.py,
    esperar_turno). Devuelve los registros de descarga."""
    enlaces = pd.concat([registro[c] for c in COLUMNAS_CON_ENLACES if c in registro]).drop_duplicates()
    return [descargar_condicional(enlace, "normas", nombre_del_archivo(enlace)) for enlace in enlaces if enlace]
