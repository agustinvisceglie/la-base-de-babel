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
    InfoLEG, Ministerio de Justicia (https://servicios.infoleg.gob.ar/infolegInternet/anexos/.../norma.htm),
    para decretos, resoluciones de la AFIP y del Ministerio de Hacienda.
Genera: las versiones en datos/crudos/normas/versiones/ (registro en datos/registros/versiones_crudos.csv).
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from comun.descargas import descargar_condicional

DOMINIOS_OFICIALES = ("https://www.bcra.gob.ar/", "https://servicios.infoleg.gob.ar/")


def nombre_del_archivo(enlace: str) -> str:
    """A5239.pdf para el BCRA; infoleg_<id>.htm para InfoLEG. Frena con un enlace de otro sitio."""
    if not enlace.startswith(DOMINIOS_OFICIALES):
        raise ValueError(f"{enlace}: no es un enlace oficial de {DOMINIOS_OFICIALES}")
    infoleg = re.search(r"/(\d+)/(norma|texact)\.htm$", enlace)
    return f"infoleg_{infoleg.group(1)}_{infoleg.group(2)}.htm" if infoleg else Path(enlace).name


def descargar_textos(registro: pd.DataFrame) -> list[dict]:
    """Baja (si cambió) el texto de cada enlace distinto del registro. Devuelve los registros de descarga."""
    return [descargar_condicional(enlace, "normas", nombre_del_archivo(enlace)) for enlace in registro["enlace"].drop_duplicates()]
