"""
Bloque 3, precios: índice de precios al consumidor (IPC) del INDEC, cobertura nacional, nivel general.

Qué hace (Paso 3d: solo lo que necesita la regla del PIB nominal de la sección 24.2; el resto del IPC,
    el empalme y las divisiones se cargan en el Paso 5):
    - Serie mensual desde 12/2016 (base diciembre de 2016 = 100): índice, variación mensual y
      variación interanual, tal como las publica el INDEC.
    - Controles: meses sin faltantes; la variación mensual publicada coincide con la del índice.
    - Validación: el último mes contra el texto de la página del IPC del INDEC ("registró en <mes>
      una variación de X% con relación al mes anterior").

Fuente: INDEC, https://www.indec.gob.ar/ftp/cuadros/economia/serie_ipc_divisiones.csv (página
    https://www.indec.gob.ar/Nivel4/Tema/3/5/31). Licencia CC BY-SA 4.0.
Genera (lo escribe actualizar.py): datos/series/precios/ipc_nacional_mensual.csv y datos/validacion/precios/ipc_*.csv.
"""

from __future__ import annotations

import re

import pandas as pd

from comun.descargas import descargar_condicional, leer_bytes
from lectores import indec, indec_cuentas

PAGINA_IPC = indec.URL_INDEC + "/Nivel4/Tema/3/5/31"
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
_COMUN = {"frecuencia": "mensual", "ajuste_estacional": "original", "uso": "base", "organismo": "INDEC", "rotulo": "oficial",
          "fuente_id": "serie_ipc_divisiones.csv, código 0 (nivel general), región Nacional",
          "fuente_url": "https://www.indec.gob.ar/Nivel4/Tema/3/5/31", "lector": "lectores/indec_cuentas.py",
          "criterio": "§24.2 (insumo del PIB nominal estimado) y §6 (IPC oficial desde 12/2016; el empalme va en el Paso 5)",
          "estimados": "no", "tiene_revisiones": "no", "discontinuada": "no", "con_reservas": "no",
          "informe_validacion": "datos/validacion/precios/ipc_vs_texto_indec.csv"}
SERIES = [
    {"archivo": "ipc_nacional_mensual.csv", "columna": "ipc_indice", "nombre": "IPC nacional, nivel general",
     "unidad": "índice, diciembre de 2016 = 100", "tipo": "índice", "precios": "no aplica", **_COMUN},
    {"archivo": "ipc_nacional_mensual.csv", "columna": "ipc_var_mensual_pct", "nombre": "IPC nacional, nivel general: variación mensual",
     "unidad": "% respecto del mes anterior", "tipo": "variación", "precios": "no aplica", **_COMUN},
    {"archivo": "ipc_nacional_mensual.csv", "columna": "ipc_var_interanual_pct", "nombre": "IPC nacional, nivel general: variación interanual",
     "unidad": "% respecto del mismo mes del año anterior", "tipo": "variación", "precios": "no aplica", **_COMUN},
]
FORMATO = {"ipc_nacional_mensual.csv": "%.4f"}


def armar() -> dict:
    ruta, registro = indec.descargar_archivo(indec_cuentas.URL_IPC)
    leido = indec_cuentas.leer_ipc_nacional(ruta)
    tabla = leido.rename(columns={"indice": "ipc_indice", "var_mensual_pct": "ipc_var_mensual_pct",
                                  "var_interanual_pct": "ipc_var_interanual_pct"})
    calculada = (tabla["ipc_indice"] / tabla["ipc_indice"].shift(1) - 1) * 100
    dif = (calculada - tabla["ipc_var_mensual_pct"]).abs().max()

    pagina = descargar_condicional(PAGINA_IPC, "indec", "pagina_ipc.html")
    texto = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", leer_bytes(pagina["version"]).read().decode("utf-8", errors="replace")))
    encontrado = re.search(r"registró en (\w+) una variación de (-?[\d,]+)% con relación al mes anterior", texto)
    ultimo = tabla.index.max()
    filas = []
    if encontrado:
        filas.append({"mes_del_texto": encontrado.group(1), "variacion_texto_pct": float(encontrado.group(2).replace(",", ".")),
                      "mes_base": f"{ultimo:%m/%Y}", "variacion_base_pct": tabla.loc[ultimo, "ipc_var_mensual_pct"]})
    validacion = pd.DataFrame(filas)
    coincide = bool(len(validacion)) and validacion["mes_del_texto"].iloc[0].lower() == MESES[ultimo.month - 1] \
        and abs(validacion["variacion_texto_pct"].iloc[0] - validacion["variacion_base_pct"].iloc[0]) < 0.05
    esperado = pd.date_range(tabla.index.min(), ultimo, freq="MS")
    controles = pd.DataFrame([
        {"control": "Meses sin faltantes ni repetidos desde 12/2016", "estado": "OK" if esperado.equals(tabla.index) else "REVISAR",
         "detalle": f"{tabla.index.min():%m/%Y} a {ultimo:%m/%Y}"},
        {"control": "Variación mensual publicada = variación del índice (redondeo a 1 decimal)", "estado": "OK" if dif < 0.051 else "REVISAR",
         "detalle": f"máxima diferencia {dif:.3f} p.p."},
        {"control": "Último mes contra el texto de la página del IPC del INDEC", "estado": "OK" if coincide else "REVISAR",
         "detalle": validacion.to_dict("records")[0] if len(validacion) else "no se pudo leer el texto"},
    ])
    return {"series": {"ipc_nacional_mensual.csv": tabla}, "controles": controles,
            "validacion": {"ipc_vs_texto_indec.csv": (validacion, {"index": False})}, "registros": [registro, pagina]}
