"""
Descargas y versiones de los crudos (código común, sin criterios económicos).

Qué hace:
    - descargar(): baja un archivo de una URL, por partes, y devuelve un registro con la URL, la
      ruta, la fecha de descarga, los bytes y el SHA-256.
    - guardar_version(): guarda cada versión distinta de un crudo **comprimida** en
      datos/crudos/<organismo>/versiones/<nombre>__<fecha de publicación>__<12 caracteres del hash>.<ext>.gz.
      El hash se calcula sobre el archivo original, sin comprimir (y se verifica al descomprimir).
      Nunca pisa ni borra una versión. Las versiones viejas sin comprimir (anteriores al Paso 3a)
      se reconocen por el hash y no se duplican. Anota cada versión, y cada republicación del mismo
      contenido con otra fecha, en datos/registros/versiones_crudos.csv (solo agrega filas).
    - metadatos_http(): pide solo los encabezados (HEAD): Last-Modified, ETag y tamaño.
    - descargar_condicional(): para fuentes que publican por HTTP (INDEC, BCRA, ...): baja solo si el
      Last-Modified o el ETag cambiaron respecto de la última versión registrada. No deja una copia
      "vigente": solo la versión comprimida. Si la fuente no informa ninguno de los dos (regla 8 del
      instructivo, precisada el 25/11/2026): si pesa menos de 50 MB, se baja, se compara el hash y,
      si ya estaba, solo se anota la verificación en el registro de descargas de la corrida (no en
      versiones_crudos.csv); si cambió, se guarda con la fecha de descarga
      (origen_fecha lo dice). Si es grande o no se sabe cuánto pesa, frena sin bajar.
    - revisar_http() y autorizar_descarga(): antes de bajar, qué cambió y cuánto pesa; frenan si la
      fuente no responde, si no informa fecha ni ETag y es grande o de tamaño desconocido, o si lo
      que hay que bajar pasa 1 GB sin el ok de Agustín (regla 8).
    - configurar(): los modos de actualizar.py: sin descargar (usa las últimas versiones bajadas) y
      crudos al AAAA-MM-DD (usa, de cada crudo, la última versión bajada hasta esa fecha: lo que
      teníamos ese día, según la fecha de descarga del registro).
    - version_registrada() y leer_bytes(): ubican la versión que corresponde y la abren (comprimida o no).
    - esperar_turno(): regla 11 del instructivo (01/12/2026): entre dos consultas al mismo sitio pasan
      al menos 5 segundos, o el Crawl-delay de su robots.txt si es mayor (CRAWL_DELAY). Lo llaman todas
      las consultas HTTP de este módulo y de los lectores.

Columnas de datos/registros/versiones_crudos.csv (COLUMNAS_REGISTRO): organismo, recurso (ID en la
    fuente, si tiene), archivo (nombre lógico del crudo), version (ruta de la copia guardada), url,
    fecha_publicacion, origen_fecha (de dónde sale la fecha), etag, fecha_descarga, bytes y sha256
    (del archivo original).

datos/registros/notas_versiones.csv (se carga a mano): version, fecha y nota, para anotar algo de una
    versión sin tocar el registro de versiones, que solo agrega filas. Por ejemplo, que su fuente se retiró
    (FRED, 01/12/2026).

Fuentes: cualquiera. Lo usan los lectores (lectores/).
Genera: datos/crudos/<organismo>/versiones/ (no va a Git) y datos/registros/versiones_crudos.csv (va a Git).
"""

from __future__ import annotations

import gzip
import hashlib
import io
import re
import shutil
import time
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import pandas as pd
import requests

# Carpetas del repositorio (este archivo está en <raiz>/comun/)
RAIZ = Path(__file__).resolve().parents[1]
CRUDOS = RAIZ / "datos" / "crudos"
REGISTRO_VERSIONES = RAIZ / "datos" / "registros" / "versiones_crudos.csv"

COLUMNAS_REGISTRO = ["organismo", "recurso", "archivo", "version", "url", "fecha_publicacion", "origen_fecha",
                     "etag", "fecha_descarga", "bytes", "sha256"]

# Encabezado genérico: algunos sitios rechazan pedidos sin "User-Agent".
ENCABEZADOS = {"User-Agent": "Mozilla/5.0 (compatible; descarga-datos-publicos/1.0)"}
ZONA_HORARIA = ZoneInfo("America/Argentina/Buenos_Aires")
LIMITE_SIN_OK_BYTES = 1_000_000_000  # regla 8 del instructivo: más de 1 GB en total requiere el ok de Agustín
# Regla 8 (precisada el 25/11/2026): una fuente sin fecha de publicación ni ETag se baja solo si es
# chica (menos de 50 MB según lo que informa la fuente o, si no lo informa, según la última versión).
LIMITE_SIN_FECHA_BYTES = 50_000_000
# Regla 8, precisión (c) (aprobada el 01/12/2026): una API que no informa el tamaño se puede consultar con un tope
# de 5 MB por respuesta, cortando si lo supera y pidiendo solo el rango de fechas necesario.
TOPE_API_BYTES = 5_000_000
ORIGEN_SIN_FECHA = "sin fecha ni ETag de la fuente: se usa la fecha de descarga"
ORIGEN_SIN_FECHA_SIN_CAMBIOS = "sin fecha ni ETag de la fuente: verificada por hash en la fecha de descarga, sin cambios"
ORIGEN_SIN_FECHA_MISMO_CONTENIDO = ("sin fecha ni ETag de la fuente: verificada en la fecha de descarga; el archivo difiere "
                                    "solo fuera de los datos (los datos son los de la última versión)")

# Modo de la corrida (lo fija actualizar.py con configurar()).
_MODO = {"sin_descargar": False, "crudos_al": None, "ok_mas_de_1gb": False}

# Regla 11 del instructivo (01/12/2026): al menos 5 segundos entre consultas al mismo sitio, o el
# Crawl-delay de su robots.txt si es mayor. CRAWL_DELAY = {sitio: segundos}, de los robots.txt revisados
# el 01/12/2026 (Paso 4, revisión de fuentes): datos.gob.ar y www.argentina.gob.ar fijan 10 segundos. Hoy
# ningún lector los consulta; queda para cuando lo haga.
PAUSA_MINIMA_SEGUNDOS = 5.0
CRAWL_DELAY: dict[str, float] = {"datos.gob.ar": 10.0, "www.argentina.gob.ar": 10.0}
# Sitios cuyo robots.txt o términos de uso prohíben lo que hace el lector (regla 11: "en ese caso, frenás").
# Ninguna consulta automática llega a ellos hasta que Agustín decida; las versiones ya guardadas se pueden
# seguir usando con --sin-descargar o --crudos-al.
SITIOS_FRENADOS: dict[str, str] = {
    "api.bls.gov": "frenado hasta que esté la clave de la API v2 (decisión del 01/12/2026: la API se usa con clave, bajo sus términos de "
                   "servicio; el robots.txt rige para el rastreo de páginas)",
    "fred.stlouisfed.org": "sus términos dicen \"Don't do any data mining, scraping or extraction of FRED data\" (https://fred.stlouisfed.org/legal/), "
                           "revisado el 01/12/2026; FRED quedó fuera de las fuentes (decisión del 01/12/2026)",
}
_ULTIMA_CONSULTA: dict[str, float] = {}


def esperar_turno(url: str) -> None:
    """Espera lo necesario para que entre esta consulta y la anterior al mismo sitio pasen al menos
    PAUSA_MINIMA_SEGUNDOS (o el Crawl-delay del sitio, si es mayor), y anota la hora de esta. Si el sitio
    está en SITIOS_FRENADOS, frena sin consultar (DescargaFrenada)."""
    sitio = urlparse(url).netloc.lower()
    if sitio in SITIOS_FRENADOS:
        raise DescargaFrenada(f"{sitio}: {SITIOS_FRENADOS[sitio]}. No se consulta (regla 11 del instructivo).")
    pausa = max(PAUSA_MINIMA_SEGUNDOS, CRAWL_DELAY.get(sitio, 0.0))
    anterior = _ULTIMA_CONSULTA.get(sitio)
    if anterior is not None:
        falta = pausa - (time.monotonic() - anterior)
        if falta > 0:
            time.sleep(falta)
    _ULTIMA_CONSULTA[sitio] = time.monotonic()


class DescargaFrenada(RuntimeError):
    """Se frena antes de bajar: la fuente no informa fecha de publicación ni ETag (no se puede saber
    si cambió), no respondió, o lo que hay que bajar supera 1 GB sin ok (regla 8 del instructivo)."""


def configurar(sin_descargar: bool = False, crudos_al: str | None = None, ok_mas_de_1gb: bool = False) -> None:
    """Modo de la corrida: sin_descargar usa las últimas versiones bajadas, sin internet;
    crudos_al ("AAAA-MM-DD") usa, de cada crudo, la última versión bajada hasta esa fecha (lo que
    teníamos ese día);
    ok_mas_de_1gb es el ok de Agustín para bajar más de 1 GB en esta corrida (regla 8)."""
    _MODO["sin_descargar"] = bool(sin_descargar)
    _MODO["crudos_al"] = crudos_al
    _MODO["ok_mas_de_1gb"] = bool(ok_mas_de_1gb)


# ---------------------------------------------------------------------------------------------
# Descarga y hash
# ---------------------------------------------------------------------------------------------
def sha256_de(ruta: Path) -> str:
    """SHA-256 del contenido original: si la ruta es una versión .gz, del contenido descomprimido."""
    hash_ = hashlib.sha256()
    abrir = gzip.open if Path(ruta).suffix == ".gz" else open
    with abrir(ruta, "rb") as archivo:
        for bloque in iter(lambda: archivo.read(1024 * 1024), b""):
            hash_.update(bloque)
    return hash_.hexdigest()


def descargar(url: str, destino: Path, reusar_si_existe: bool = False,
              intentos: int = 3, timeout: int = 120, tope_bytes: int | None = None) -> dict:
    """Baja `url` a `destino` y devuelve un registro de la descarga.

    - Escribe por partes (streaming), así funciona también con archivos grandes.
    - Si `reusar_si_existe` es True y el archivo ya está, no lo vuelve a bajar
      (lo usa la descarga condicional para calcular el hash del archivo local).
    - Si `tope_bytes` está fijado (regla 8, precisión c: API que no informa el tamaño), corta apenas la
      respuesta lo supera, borra lo bajado y frena (DescargaFrenada).
    """
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)

    if reusar_si_existe and destino.exists():
        fecha = datetime.fromtimestamp(destino.stat().st_mtime, ZONA_HORARIA)
        return _registro(url, destino, fecha, reusado=True)

    ultimo_error = None
    for intento in range(1, intentos + 1):
        try:
            esperar_turno(url)
            with requests.get(url, headers=ENCABEZADOS, timeout=timeout, stream=True) as respuesta:
                respuesta.raise_for_status()
                temporal = destino.with_suffix(destino.suffix + ".parcial")
                bajados = 0
                with open(temporal, "wb") as archivo:
                    for bloque in respuesta.iter_content(chunk_size=256 * 1024):
                        bajados += len(bloque)
                        if tope_bytes is not None and bajados > tope_bytes:
                            break
                        archivo.write(bloque)
                if tope_bytes is not None and bajados > tope_bytes:
                    temporal.unlink(missing_ok=True)
                    raise DescargaFrenada(f"{url}: la respuesta superó el tope de {tope_bytes:,} bytes y se cortó "
                                          "(regla 8, precisión c). No se guardó nada.")
                temporal.replace(destino)  # recién al terminar reemplaza al archivo anterior
            return _registro(url, destino, datetime.now(ZONA_HORARIA), reusado=False)
        except requests.RequestException as error:
            ultimo_error = error
            print(f"    intento {intento} de {intentos} fallido para {url}: {error}")

    raise RuntimeError(f"No se pudo descargar {url}. Último error: {ultimo_error}")


def _registro(url: str, destino: Path, fecha: datetime, reusado: bool) -> dict:
    """Arma el registro de una descarga (incluye el hash para detectar cambios)."""
    return {
        "archivo": Path(destino).relative_to(RAIZ).as_posix(),
        "url": url,
        "fecha_descarga": fecha.strftime("%Y-%m-%d %H:%M"),
        "bytes": Path(destino).stat().st_size,
        "sha256": sha256_de(destino),
        "reusado_de_corrida_anterior": reusado,
    }


def guardar_registro(registros: list[dict], ruta_csv: Path) -> None:
    """Guarda la lista de descargas de una corrida en un CSV."""
    ruta_csv = Path(ruta_csv)
    ruta_csv.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(registros).to_csv(ruta_csv, index=False)


# ---------------------------------------------------------------------------------------------
# Versiones
# ---------------------------------------------------------------------------------------------
def leer_registro() -> pd.DataFrame:
    """El registro de versiones, con todas las columnas (vacío si todavía no existe)."""
    if not REGISTRO_VERSIONES.exists():
        return pd.DataFrame(columns=COLUMNAS_REGISTRO)
    registro = pd.read_csv(REGISTRO_VERSIONES, dtype={c: "string" for c in COLUMNAS_REGISTRO if c != "bytes"})
    return registro.reindex(columns=COLUMNAS_REGISTRO)


def _anotar(fila: dict) -> None:
    REGISTRO_VERSIONES.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([fila]).reindex(columns=COLUMNAS_REGISTRO).to_csv(
        REGISTRO_VERSIONES, mode="a", header=not REGISTRO_VERSIONES.exists(), index=False)


def _organismo(archivo: str) -> str | None:
    partes = Path(archivo).parts  # datos/crudos/<organismo>/...
    return partes[2] if len(partes) > 3 and partes[:2] == ("datos", "crudos") else None


def _recurso_ckan(url: str) -> str | None:
    encontrado = re.search(r"/resource/([0-9a-f-]{36})/", url or "")
    return encontrado.group(1) if encontrado else None


def comprimir(origen: Path, destino: Path) -> None:
    """Copia `origen` comprimido con gzip en `destino` (primero a un temporal, después lo renombra)."""
    temporal = destino.with_name(destino.name + ".parcial")
    with open(origen, "rb") as entrada, gzip.open(temporal, "wb", compresslevel=6) as salida:
        shutil.copyfileobj(entrada, salida, 1024 * 1024)
    temporal.replace(destino)


def guardar_version(registro: dict, fecha_publicacion: str | None, origen_fecha: str | None = None,
                    etag: str | None = None, organismo: str | None = None, recurso: str | None = None,
                    origen: Path | None = None) -> dict:
    """Guarda una copia comprimida del archivo descargado como versión, sin pisar ninguna anterior.

    - La copia va a <carpeta del archivo>/versiones/<nombre>__<fecha>__<hash 12>.<ext>.gz. La fecha es la
      de publicación que informa la fuente; si no la informa, la de descarga (y origen_fecha lo dice).
    - Si ya hay una versión con ese hash (comprimida, o sin comprimir de antes del Paso 3a), no se
      copia de nuevo. Si la fuente la republicó con otra fecha u otro ETag, se anota igual en el
      registro (apunta a la versión ya guardada): así la descarga condicional no la vuelve a bajar.
    - `origen` es el archivo descargado, si no está en la ruta lógica `registro["archivo"]`.
    Devuelve el registro con la ruta de la versión y si es nueva.
    """
    logico = RAIZ / registro["archivo"]
    origen = Path(origen) if origen else logico
    carpeta = logico.parent / "versiones"
    carpeta.mkdir(parents=True, exist_ok=True)
    fecha = (fecha_publicacion or registro["fecha_descarga"])[:10]
    corto = registro["sha256"][:12]
    ya_guardadas = sorted(carpeta.glob(f"{logico.stem}__*__{corto}{logico.suffix}*"))
    ya_guardadas = [v for v in ya_guardadas if not v.name.endswith(".parcial")]
    nueva = not ya_guardadas
    version = ya_guardadas[0] if ya_guardadas else carpeta / f"{logico.stem}__{fecha}__{corto}{logico.suffix}.gz"
    if nueva:
        comprimir(origen, version)
        if sha256_de(version) != registro["sha256"]:
            raise RuntimeError(f"La versión comprimida {version} no reproduce el hash del original")

    if origen_fecha is None:
        if fecha_publicacion and _recurso_ckan(registro["url"]):
            origen_fecha = "portal CKAN (last_modified)"
        elif fecha_publicacion:
            origen_fecha = "informada por la fuente"
        else:
            origen_fecha = "sin fecha de la fuente: se usa la de descarga"
    anotadas = leer_registro()
    misma = ((anotadas["archivo"] == registro["archivo"]) & (anotadas["sha256"] == registro["sha256"])
             & (anotadas["fecha_publicacion"].fillna("") == (fecha_publicacion or ""))
             & (anotadas["etag"].fillna("") == (etag or "")))
    if nueva or ((fecha_publicacion or etag) and not misma.any()):
        _anotar({"organismo": organismo or _organismo(registro["archivo"]),
                 "recurso": recurso or _recurso_ckan(registro["url"]),
                 "archivo": registro["archivo"], "version": version.relative_to(RAIZ).as_posix(),
                 "url": registro["url"], "fecha_publicacion": fecha_publicacion, "origen_fecha": origen_fecha,
                 "etag": etag, "fecha_descarga": registro["fecha_descarga"], "bytes": registro["bytes"],
                 "sha256": registro["sha256"]})
    return {**registro, "version": version.relative_to(RAIZ).as_posix(), "version_nueva": nueva,
            "fecha_publicacion": fecha_publicacion}


def version_registrada(archivo: Path | str, al: str | None = None) -> dict:
    """La última versión BAJADA de un crudo (por fecha de descarga), o la última bajada hasta `al`
    ("AAAA-MM-DD" o "AAAA-MM-DD HH:MM", inclusive): reconstruye lo que teníamos en ese momento
    (criterio aprobado por Agustín el 25/11/2026). Frena si no hay ninguna o si falta la copia."""
    archivo = Path(archivo)
    logico = (archivo.relative_to(RAIZ) if archivo.is_absolute() else archivo).as_posix()
    filas = leer_registro()
    filas = filas[filas["archivo"] == logico]
    if al:
        filas = filas[filas["fecha_descarga"].str[:len(al)] <= al]
    if filas.empty:
        raise DescargaFrenada(f"No hay ninguna versión registrada de {logico}" + (f" bajada hasta el {al}" if al else ""))
    ultima = filas.sort_values("fecha_descarga", kind="stable").iloc[-1]
    if not (RAIZ / ultima["version"]).exists():
        raise DescargaFrenada(f"Falta la copia {ultima['version']} registrada para {logico}")
    return {**ultima.to_dict(), "descargado": False}


def sin_red() -> bool:
    """¿La corrida es sin internet (--sin-descargar o --crudos-al)?"""
    return bool(_MODO["sin_descargar"] or _MODO["crudos_al"])


def leer_bytes(version: Path | str) -> io.BytesIO:
    """El contenido original de una versión (la descomprime si es .gz). Sirve para read_excel."""
    ruta = RAIZ / version if not Path(version).is_absolute() else Path(version)
    abrir = gzip.open if ruta.suffix == ".gz" else open
    with abrir(ruta, "rb") as archivo:
        return io.BytesIO(archivo.read())


# ---------------------------------------------------------------------------------------------
# Descarga condicional para fuentes HTTP (INDEC, BCRA, ...)
# ---------------------------------------------------------------------------------------------
def metadatos_http(url: str) -> dict | None:
    """Solo los encabezados (HEAD): Last-Modified (como fecha ISO), ETag y tamaño. None si no responde."""
    try:
        esperar_turno(url)
        respuesta = requests.head(url, headers=ENCABEZADOS, timeout=60, allow_redirects=True)
        respuesta.raise_for_status()
    except requests.RequestException:
        return None
    return _metadatos_de_encabezados(respuesta)


def metadatos_get(url: str) -> dict | None:
    """Lo mismo que metadatos_http, para servidores que no responden HEAD (por ejemplo, la API
    del BLS): pide la URL con GET, lee solo los encabezados y corta la conexión sin bajar el cuerpo."""
    try:
        esperar_turno(url)
        with requests.get(url, headers=ENCABEZADOS, timeout=60, stream=True, allow_redirects=True) as respuesta:
            respuesta.raise_for_status()
            return _metadatos_de_encabezados(respuesta)
    except requests.RequestException:
        return None


def _metadatos_de_encabezados(respuesta: requests.Response) -> dict:
    ultima_modificacion = respuesta.headers.get("Last-Modified")
    if ultima_modificacion:
        try:
            ultima_modificacion = parsedate_to_datetime(ultima_modificacion).isoformat()
        except (TypeError, ValueError):
            ultima_modificacion = None
    tamanio = respuesta.headers.get("Content-Length")
    return {"fecha_publicacion": ultima_modificacion, "etag": respuesta.headers.get("ETag"),
            "bytes": int(tamanio) if tamanio and tamanio.isdigit() else None}


def _ultima_fila(logico: str) -> pd.Series | None:
    filas = leer_registro()
    filas = filas[filas["archivo"] == logico]
    if filas.empty:
        return None
    orden = filas["fecha_publicacion"].fillna(filas["fecha_descarga"]).str[:10]
    return filas.assign(_orden=orden).sort_values(["_orden", "fecha_descarga"], kind="stable").iloc[-1]


def _misma_publicacion(fila: pd.Series, metadatos: dict) -> bool:
    """¿La última versión registrada es la que publica hoy la fuente? Si la versión registrada no
    tiene fecha (o ETag) anotada, no se puede saber: se toma como distinta (se baja y se compara el hash)."""
    if metadatos["fecha_publicacion"]:
        registrada = fila["fecha_publicacion"]
        return pd.notna(registrada) and str(registrada) == metadatos["fecha_publicacion"]
    registrada = fila["etag"]
    return bool(metadatos["etag"]) and pd.notna(registrada) and str(registrada) == metadatos["etag"]


def descargar_condicional(url: str, organismo: str, nombre: str, recurso: str | None = None,
                          obtener_metadatos=None, timeout: int = 600, mismo_contenido=None,
                          es_api: bool = False) -> dict:
    """Baja `url` solo si cambió, y la guarda como versión comprimida (sin copia "vigente").

    `obtener_metadatos(url)` devuelve {"fecha_publicacion", "etag", "bytes"} (y opcionalmente
    "origen", de dónde sale la fecha) o None si la fuente no responde. Por defecto, los encabezados
    HTTP (metadatos_http); el lector de la SE pasa los del portal CKAN.
    `mismo_contenido(viejo, nuevo)` (opcional, solo para fuentes sin fecha ni ETag): compara los bytes
    de la última versión con los recién bajados cuando el hash difiere; si devuelve True, no se guarda
    una versión nueva y solo se anota la verificación. Sirve para respuestas que cambian en algo que no
    son los datos (por ejemplo, el tiempo de respuesta que agrega la API del BLS).

    - Si la corrida es sin descargar o con crudos al AAAA-MM-DD, no usa internet: devuelve la versión
      registrada que corresponde.
    - Pide los encabezados: si el Last-Modified (o, si no hay, el ETag) es el de la última versión
      registrada y la copia existe, no baja nada.
    - Si la fuente no responde, frena. Si no informa Last-Modified ni ETag, aplica la regla 8 (a) y
      (b): ver _descargar_sin_fecha().
    Devuelve el registro de la versión (con "version", la ruta de la copia, y "descargado")."""
    logico = CRUDOS / organismo / nombre
    relativo = logico.relative_to(RAIZ).as_posix()
    if _MODO["sin_descargar"] or _MODO["crudos_al"]:
        return version_registrada(relativo, _MODO["crudos_al"])
    metadatos = (obtener_metadatos or metadatos_http)(url)
    if metadatos is None:
        raise DescargaFrenada(f"La fuente no respondió los encabezados de {url}: {nombre} queda sin verificar.")
    ultima = _ultima_fila(relativo)
    if not metadatos["fecha_publicacion"] and not metadatos["etag"]:
        return _descargar_sin_fecha(url, logico, relativo, organismo, recurso, metadatos, ultima, mismo_contenido, es_api)
    if ultima is not None and _misma_publicacion(ultima, metadatos) and (RAIZ / ultima["version"]).exists():
        return {**ultima.drop(labels="_orden").to_dict(), "descargado": False}
    temporal = logico.with_name(logico.name + ".descarga")
    registro = descargar(url, temporal, timeout=timeout)
    registro["archivo"] = relativo
    origen_fecha = metadatos.get("origen") or ("encabezado Last-Modified" if metadatos["fecha_publicacion"]
                                               else "sin Last-Modified: se usa la de descarga (cambio detectado por ETag)")
    resultado = guardar_version(registro, metadatos["fecha_publicacion"], origen_fecha=origen_fecha,
                                etag=metadatos["etag"], organismo=organismo, recurso=recurso, origen=temporal)
    temporal.unlink()  # el archivo descargado ya quedó como versión comprimida (no se guarda copia "vigente")
    return {**resultado, "descargado": True}


def tamanio_conocido(metadatos: dict, ultima: pd.Series | None) -> int | None:
    """Lo que pesa el recurso: lo que informa la fuente (Content-Length) o, si no lo informa, la
    última versión registrada. None si no se puede saber."""
    if metadatos.get("bytes") is not None:
        return int(metadatos["bytes"])
    if ultima is not None and pd.notna(ultima["bytes"]):
        return int(ultima["bytes"])
    return None


def _descargar_sin_fecha(url: str, logico: Path, relativo: str, organismo: str, recurso: str | None,
                         metadatos: dict, ultima: pd.Series | None, mismo_contenido=None, es_api: bool = False) -> dict:
    """Regla 8 (a) y (b): la fuente no informa fecha de publicación ni ETag.
    - Si se sabe que pesa menos de 50 MB: se baja y se compara el hash con las versiones guardadas.
      Si es una versión que ya estaba, solo se anota la verificación en el registro de descargas de
      la corrida (lo que devuelve esta función, con verificado_sin_cambios = True), no en
      versiones_crudos.csv: ese registro cambia solo cuando la fuente publica algo nuevo (criterio
      aprobado por Agustín el 25/11/2026). Si cambió, se guarda la versión nueva con la fecha de descarga.
    - Si es grande o no se puede saber cuánto pesa: frena sin bajar.
    - Regla 8 (c): si es una API (`es_api`) y no se sabe cuánto pesa, se baja con un tope de TOPE_API_BYTES
      y se corta si lo supera. El lector tiene que pedir solo el rango de fechas necesario."""
    tamanio = tamanio_conocido(metadatos, ultima)
    tope = TOPE_API_BYTES if es_api and tamanio is None else None
    if (tamanio is None and tope is None) or (tamanio is not None and tamanio >= LIMITE_SIN_FECHA_BYTES):
        cuanto = "no se puede saber cuánto pesa" if tamanio is None else f"pesa {tamanio / 1e6:.1f} MB (50 MB o más)"
        raise DescargaFrenada(f"{url} no informa fecha de publicación ni ETag y {cuanto}: no se baja a ciegas "
                              f"(regla 8 del instructivo).")
    temporal = logico.with_name(logico.name + ".descarga")
    try:
        registro = descargar(url, temporal, tope_bytes=tope)
        registro["archivo"] = relativo
        if (mismo_contenido is not None and ultima is not None and registro["sha256"] != ultima["sha256"]
                and (RAIZ / ultima["version"]).exists()
                and mismo_contenido(leer_bytes(ultima["version"]).read(), temporal.read_bytes())):
            # los datos son los de la última versión: no se guarda otra
            return {**ultima.drop(labels="_orden").to_dict(), "descargado": True, "verificado_sin_cambios": True,
                    "origen_fecha": ORIGEN_SIN_FECHA_MISMO_CONTENIDO}
        resultado = guardar_version(registro, None, origen_fecha=ORIGEN_SIN_FECHA, organismo=organismo,
                                    recurso=recurso, origen=temporal)
    finally:
        # El temporal nunca queda: o su contenido quedó como versión comprimida (nueva o ya guardada), o era
        # igual a la última, o la descarga o el comparador frenaron (por ejemplo, la API del BLS sin cupo
        # diario; corregido el 01/12/2026: antes quedaba el .descarga con la respuesta de error).
        temporal.unlink(missing_ok=True)
    sin_cambios = not resultado["version_nueva"]
    return {**resultado, "descargado": True, "verificado_sin_cambios": sin_cambios,
            "origen_fecha": ORIGEN_SIN_FECHA_SIN_CAMBIOS if sin_cambios else ORIGEN_SIN_FECHA}


def revisar_http(archivos: list[tuple[str, str, str]], obtener_metadatos=None) -> pd.DataFrame:
    """Sin bajar nada: para cada (organismo, nombre, url), compara los encabezados con la última
    versión registrada. estado: "sin cambios", "cambió", "nuevo" o "sin respuesta"; si la fuente no
    informa Last-Modified ni ETag, "sin fecha, chica" (menos de 50 MB: se baja y se compara el hash)
    o "sin fecha, grande o sin tamaño" (frena). bytes_a_bajar: el Content-Length, o el de la última versión."""
    filas = []
    for organismo, nombre, url in archivos:
        relativo = (CRUDOS / organismo / nombre).relative_to(RAIZ).as_posix()
        ultima = _ultima_fila(relativo)
        metadatos = (obtener_metadatos or metadatos_http)(url)
        bytes_registrados = None if ultima is None else int(ultima["bytes"])
        if metadatos is None:
            estado, tamanio = "sin respuesta", bytes_registrados
        elif not metadatos["fecha_publicacion"] and not metadatos["etag"]:
            tamanio = tamanio_conocido(metadatos, ultima)
            chica = tamanio is not None and tamanio < LIMITE_SIN_FECHA_BYTES
            estado = "sin fecha, chica" if chica else "sin fecha, grande o sin tamaño"
        else:
            tamanio = metadatos["bytes"] or bytes_registrados
            estado = "nuevo" if ultima is None else ("sin cambios" if _misma_publicacion(ultima, metadatos) else "cambió")
        filas.append({"archivo": relativo, "url": url, "estado": estado,
                      "publicacion_registrada": None if ultima is None else ultima["fecha_publicacion"],
                      "publicacion_fuente": None if metadatos is None else metadatos["fecha_publicacion"],
                      "bytes_registrados": bytes_registrados, "bytes_a_bajar": tamanio})
    return pd.DataFrame(filas)


def autorizar_descarga(revision: pd.DataFrame, ok_mas_de_1gb: bool | None = None) -> pd.DataFrame:
    """Frena (DescargaFrenada) si algún archivo no se puede verificar (sin respuesta o sin fecha), o si
    lo que cambió supera 1 GB y no hay ok (si no se pasa, vale el de la corrida: configurar()).
    Devuelve los archivos que hay que bajar."""
    if ok_mas_de_1gb is None:
        ok_mas_de_1gb = _MODO["ok_mas_de_1gb"]
    sin_verificar = revision[revision["estado"].isin(["sin respuesta", "sin fecha, grande o sin tamaño"])]
    if len(sin_verificar):
        total = sin_verificar["bytes_a_bajar"].fillna(0).sum()
        raise DescargaFrenada(
            "Estos archivos no se pueden verificar (la fuente no respondió, o no informa Last-Modified ni ETag y es "
            f"grande o no se sabe cuánto pesa) y no se bajan sin el ok de Agustín ({total / 1e9:.2f} GB en total):\n"
            + sin_verificar[["archivo", "estado", "publicacion_registrada", "bytes_a_bajar"]].to_string(index=False))
    a_bajar = revision[revision["estado"].isin(["cambió", "nuevo", "sin fecha, chica"])]
    total = a_bajar["bytes_a_bajar"].fillna(0).sum()
    if total > LIMITE_SIN_OK_BYTES and not ok_mas_de_1gb:
        raise DescargaFrenada(
            f"Hay que bajar {total / 1e9:.2f} GB (más de 1 GB): falta el ok de Agustín (regla 8 del instructivo).\n"
            + a_bajar[["archivo", "publicacion_registrada", "publicacion_fuente", "bytes_a_bajar"]].to_string(index=False))
    return a_bajar
