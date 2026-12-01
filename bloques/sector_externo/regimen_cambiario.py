"""
Bloque 1, sector externo: régimen cambiario (marcas de cepo), diario y mensual.

Qué hace (Paso 4; criterios, sección 11, aprobada el 19/11/2026):
    - Lee datos/registros/hitos_cambiarios.csv: una fila por norma de la tabla 11.2, cargada a mano con la
      fecha de vigencia (verificada en el texto de la norma), la cita textual, el enlace oficial y el efecto
      de la norma sobre cada marca (columnas *_desde; vacía = no cambia la marca).
    - Baja el texto oficial de cada norma (lectores/normas.py) y lo versiona, para que la fecha de vigencia
      se pueda auditar contra el mismo documento; para las normas del Boletín Oficial, también la ficha de
      InfoLEG (columna ficha_infoleg), que dice la fecha de publicación (auditoría del Paso 4, 01/12/2026).
    - Arma las marcas diarias (registro derivado datos/registros/regimen_cambiario.csv), desde el 01/01/2004
      hasta la fecha de la última verificación del registro (columna verificado_el):
        * regimen_personas: cepo (cupo, prohibición o validación previa), parcial (sin cupo, con restricción
          cruzada general) o libre;
        * controles_empresas: sí o no;
        * encaje_ingresos: sí o no (encaje del Decreto 616/2005; control a la entrada de capitales).
      Estado al 01/01/2004: libre, no y no (sección 11.3: "libre: el resto"). Antes de 2004 no hay filas:
      las marcas quedan vacías, nunca "libre" (sección 11.3, punto 4).
    - Serie mensual (datos/series/sector_externo/regimen_cambiario_mensual.csv): proporción de días del mes
      bajo cada valor de cada marca, de 0 a 1, solo meses completos. Columna mes_cepo: "sí" si la
      proporción de días en cepo es de 0,5 o más (sección 11.3, punto 5); mes_de_transicion: "sí" si alguna
      marca cambia dentro del mes.
    - Controles (bloqueantes): registro con columnas, fechas, valores y enlaces válidos; normas de la misma
      fecha que no se contradicen; las marcas armadas dan exactamente los tramos aprobados en la sección
      11.3; días sin faltantes; proporciones que suman 1.

Fuentes: datos/registros/hitos_cambiarios.csv (normas del BCRA, el Poder Ejecutivo, la AFIP y el Ministerio
    de Hacienda, con el enlace oficial de cada una) y los textos de las normas (lectores/normas.py).
Genera (lo escribe actualizar.py): datos/registros/regimen_cambiario.csv,
    datos/series/sector_externo/regimen_cambiario_mensual.csv y datos/validacion/sector_externo/regimen_cambiario_*.csv.
"""

from __future__ import annotations

import pandas as pd

from comun.catalogo import ruta_registro
from lectores import normas

HITOS = "hitos_cambiarios.csv"
REGISTRO_DIARIO = "regimen_cambiario.csv"
REGISTROS_DERIVADOS = [REGISTRO_DIARIO]
INICIO = pd.Timestamp("2004-01-01")  # sección 11.3, punto 4: antes de 2004, vacío
MARCAS = {"regimen_personas": ("cepo", "parcial", "libre"), "controles_empresas": ("sí", "no"), "encaje_ingresos": ("sí", "no")}
ESTADO_INICIAL = {"regimen_personas": "libre", "controles_empresas": "no", "encaje_ingresos": "no"}
# Tramos aprobados en la sección 11.3 (None = vigente). Las marcas que salen de los hitos tienen que dar esto.
TRAMOS_11_3 = {
    "regimen_personas": [("cepo", "2011-10-31", "2015-12-16"), ("cepo", "2019-09-01", "2025-04-13"), ("parcial", "2025-09-26", None)],
    "controles_empresas": [("sí", "2011-10-31", "2015-12-16"), ("sí", "2019-09-01", None)],
    "encaje_ingresos": [("sí", "2005-06-10", "2015-12-17")],
}
COLUMNAS_HITOS = ["id", "fecha_vigencia", "norma", "organismo", "fecha_norma", "publicacion_boletin_oficial", "que_hizo",
                  "regimen_personas_desde", "controles_empresas_desde", "encaje_ingresos_desde", "vigencia_en_el_texto",
                  "enlace", "ficha_infoleg", "verificado_el"]

MENSUAL = "regimen_cambiario_mensual.csv"
_COMUN = {"archivo": MENSUAL, "frecuencia": "mensual", "unidad": "proporción de días del mes (0 a 1)", "tipo": "tasa",
          "precios": "no aplica", "ajuste_estacional": "original", "uso": "base",
          "organismo": "BCRA, Poder Ejecutivo Nacional, AFIP y Ministerio de Hacienda (normas)", "rotulo": "estimación propia",
          "fuente_id": "datos/registros/hitos_cambiarios.csv (una fila por norma, con su enlace oficial)",
          "fuente_url": "https://www.bcra.gob.ar/archivos/Pdfs/comytexord/", "lector": "lectores/normas.py (textos de las normas)",
          "estimados": "no", "tiene_revisiones": "sí: se agrega un hito cuando una norma cambia el régimen (sección 11.3, punto 7)",
          "discontinuada": "no", "con_reservas": "no", "informe_validacion": "datos/validacion/sector_externo/regimen_cambiario_controles.csv"}
_CRITERIO = "§11 Fechas del cepo: marcas diarias desde los hitos normativos (tabla 11.2); mensual = proporción de días (11.3, punto 5)"
SERIES = [
    {"columna": "personas_cepo_prop_dias", "nombre": "Régimen cambiario de personas humanas: proporción de días en cepo",
     "criterio": _CRITERIO + ". Cepo: cupo, prohibición o validación previa", **_COMUN},
    {"columna": "personas_parcial_prop_dias", "nombre": "Régimen cambiario de personas humanas: proporción de días en régimen parcial",
     "criterio": _CRITERIO + ". Parcial: sin cupo, con restricción cruzada general", **_COMUN},
    {"columna": "personas_libre_prop_dias", "nombre": "Régimen cambiario de personas humanas: proporción de días sin restricciones",
     "criterio": _CRITERIO, **_COMUN},
    {"columna": "controles_empresas_prop_dias", "nombre": "Controles cambiarios a empresas: proporción de días con controles",
     "criterio": _CRITERIO, **_COMUN},
    {"columna": "encaje_ingresos_prop_dias", "nombre": "Encaje a los ingresos de capitales (Decreto 616/2005): proporción de días vigente",
     "criterio": _CRITERIO + ". Control a la entrada de capitales, no un cepo", **_COMUN},
]
AUXILIARES = {MENSUAL: ["mes_cepo", "mes_de_transicion"]}
FORMATO = {MENSUAL: "%.6f"}


def leer_hitos() -> pd.DataFrame:
    hitos = pd.read_csv(ruta_registro(HITOS), dtype=str, keep_default_na=False)
    for columna in ("fecha_vigencia", "verificado_el"):
        hitos[columna] = pd.to_datetime(hitos[columna], format="%Y-%m-%d")
    return hitos


def problemas_del_registro(hitos: pd.DataFrame) -> list[str]:
    """Columnas, valores de las marcas, enlaces oficiales y normas de la misma fecha que no se contradicen."""
    problemas = []
    if list(hitos.columns) != COLUMNAS_HITOS:
        problemas.append(f"columnas: {list(hitos.columns)}")
    for marca, validos in MARCAS.items():
        malos = sorted(set(hitos[f"{marca}_desde"]) - set(validos) - {""})
        if malos:
            problemas.append(f"{marca}_desde con valores fuera de {validos}: {malos}")
    for fila in hitos.itertuples():
        if not fila.enlace.startswith(normas.DOMINIOS_OFICIALES):
            problemas.append(f"{fila.norma}: enlace no oficial {fila.enlace}")
        if not fila.vigencia_en_el_texto:
            problemas.append(f"{fila.norma}: falta la cita de la vigencia")
        # Normas del Boletín Oficial (texto en InfoLEG): la ficha de InfoLEG respalda la fecha de publicación.
        if "infoleg" in fila.enlace and not fila.ficha_infoleg.startswith(normas.FICHA_INFOLEG):
            problemas.append(f"{fila.norma}: falta la ficha de InfoLEG ({normas.FICHA_INFOLEG}<id>)")
        if fila.ficha_infoleg and not fila.ficha_infoleg.startswith(normas.FICHA_INFOLEG):
            problemas.append(f"{fila.norma}: ficha que no es de InfoLEG {fila.ficha_infoleg}")
    for fecha, grupo in hitos.groupby("fecha_vigencia"):
        for marca in MARCAS:
            valores = set(grupo[f"{marca}_desde"]) - {""}
            if len(valores) > 1:
                problemas.append(f"{fecha:%d/%m/%Y}: normas que se contradicen en {marca} ({sorted(valores)})")
    if hitos["fecha_vigencia"].min() < INICIO:
        problemas.append("hay hitos anteriores al 01/01/2004: la sección 11.3 los deja fuera")
    return problemas


def marcas_diarias(hitos: pd.DataFrame) -> pd.DataFrame:
    """Una fila por día, del 01/01/2004 a la última verificación del registro, con el valor de cada marca:
    el estado inicial, cambiado en cada fecha de vigencia por las normas que lo cambian."""
    fin = hitos["verificado_el"].max()
    dias = pd.date_range(INICIO, fin, freq="D")
    tabla = pd.DataFrame(index=dias)
    for marca in MARCAS:
        cambios = hitos.loc[hitos[f"{marca}_desde"] != "", ["fecha_vigencia", f"{marca}_desde"]].drop_duplicates()
        serie = pd.Series(cambios[f"{marca}_desde"].values, index=cambios["fecha_vigencia"])
        serie = pd.concat([pd.Series([ESTADO_INICIAL[marca]], index=[INICIO]), serie])
        tabla[marca] = serie[~serie.index.duplicated(keep="last")].reindex(dias, method="ffill")
    tabla.index.name = "fecha"
    return tabla


def tramos(diario: pd.DataFrame, marca: str) -> list[tuple]:
    """Tramos con un valor distinto del estado inicial: (valor, desde, hasta); hasta = None si sigue al final."""
    serie = diario[marca]
    bloques = (serie != serie.shift()).cumsum()
    resultado = []
    for _, tramo in serie.groupby(bloques):
        if tramo.iloc[0] != ESTADO_INICIAL[marca]:
            hasta = None if tramo.index[-1] == serie.index[-1] else f"{tramo.index[-1]:%Y-%m-%d}"
            resultado.append((tramo.iloc[0], f"{tramo.index[0]:%Y-%m-%d}", hasta))
    return resultado


def mensual(diario: pd.DataFrame) -> pd.DataFrame:
    """Proporción de días de cada mes completo bajo cada valor de cada marca."""
    ultimo = diario.index[-1]
    fin_completo = ultimo if (ultimo + pd.Timedelta(days=1)).day == 1 else ultimo.replace(day=1) - pd.Timedelta(days=1)
    completos = diario.loc[:fin_completo]
    por_mes = completos.groupby(completos.index.to_period("M"))
    tabla = pd.DataFrame({
        "personas_cepo_prop_dias": por_mes["regimen_personas"].apply(lambda s: (s == "cepo").mean()),
        "personas_parcial_prop_dias": por_mes["regimen_personas"].apply(lambda s: (s == "parcial").mean()),
        "personas_libre_prop_dias": por_mes["regimen_personas"].apply(lambda s: (s == "libre").mean()),
        "controles_empresas_prop_dias": por_mes["controles_empresas"].apply(lambda s: (s == "sí").mean()),
        "encaje_ingresos_prop_dias": por_mes["encaje_ingresos"].apply(lambda s: (s == "sí").mean()),
    })
    tabla["mes_cepo"] = ["sí" if p >= 0.5 else "no" for p in tabla["personas_cepo_prop_dias"]]
    tabla["mes_de_transicion"] = ["sí" if t else "no" for t in por_mes[list(MARCAS)].nunique().max(axis=1) > 1]
    tabla.index = tabla.index.to_timestamp()
    tabla.index.name = "fecha"
    return tabla


def anual_para_areaer(diario: pd.DataFrame) -> pd.DataFrame:
    """Nuestro lado de la validación contra el AREAER: por año completo, la proporción de días bajo cada
    marca, el valor al 30 de abril (fecha de corte de la clasificación de facto del AREAER) y al 31 de
    diciembre. No incluye datos del FMI: la comparación queda pendiente (ver el informe del Paso 4)."""
    completos = diario.loc[: f"{diario.index[-1].year - 1}-12-31"]
    filas = []
    for anio, dias in completos.groupby(completos.index.year):
        filas.append({"anio": anio,
                      "personas_cepo_prop_dias": (dias["regimen_personas"] == "cepo").mean(),
                      "personas_parcial_prop_dias": (dias["regimen_personas"] == "parcial").mean(),
                      "controles_empresas_prop_dias": (dias["controles_empresas"] == "sí").mean(),
                      "encaje_ingresos_prop_dias": (dias["encaje_ingresos"] == "sí").mean(),
                      "regimen_personas_30_abr": dias.loc[f"{anio}-04-30", "regimen_personas"],
                      "regimen_personas_31_dic": dias.loc[f"{anio}-12-31", "regimen_personas"],
                      "controles_empresas_31_dic": dias.loc[f"{anio}-12-31", "controles_empresas"]})
    return pd.DataFrame(filas).set_index("anio")


def armar() -> dict:
    hitos = leer_hitos()
    problemas = problemas_del_registro(hitos)
    registros = normas.descargar_textos(hitos)
    diario = marcas_diarias(hitos)
    tabla = mensual(diario)

    armados = {marca: tramos(diario, marca) for marca in MARCAS}
    distintos = {m: (armados[m], TRAMOS_11_3[m]) for m in MARCAS if armados[m] != TRAMOS_11_3[m]}
    esperado = pd.date_range(INICIO, diario.index[-1], freq="D")
    suma = (tabla[["personas_cepo_prop_dias", "personas_parcial_prop_dias", "personas_libre_prop_dias"]].sum(axis=1) - 1).abs().max()
    transicion = tabla[tabla["mes_de_transicion"] == "sí"]
    controles = pd.DataFrame([
        {"control": "Registro de hitos: columnas, valores de las marcas, enlaces oficiales y cita de la vigencia; normas de la misma fecha que no se contradicen",
         "estado": "OK" if not problemas else "REVISAR", "detalle": "; ".join(problemas) if problemas else f"{len(hitos)} normas"},
        {"control": "Marcas armadas desde los hitos = tramos aprobados en la sección 11.3",
         "estado": "OK" if not distintos else "REVISAR",
         "detalle": "; ".join(f"{m}: armado {a}, aprobado {b}" for m, (a, b) in distintos.items()) if distintos
                    else "; ".join(f"{m}: {armados[m]}" for m in MARCAS)},
        {"control": "Marcas diarias: un día por fila, sin faltantes, desde el 01/01/2004 (antes, vacío)",
         "estado": "OK" if esperado.equals(diario.index) and diario.notna().all().all() else "REVISAR",
         "detalle": f"01/01/2004 a {diario.index[-1]:%d/%m/%Y} (última verificación del registro), {len(diario)} días"},
        {"control": "Mensual: las proporciones de cepo, parcial y libre suman 1 cada mes", "estado": "OK" if suma < 1e-12 else "REVISAR",
         "detalle": f"{tabla.index[0]:%m/%Y} a {tabla.index[-1]:%m/%Y} (meses completos); máxima diferencia {suma:.1e}"},
        {"control": "Validación año por año contra el AREAER del FMI (sección 11.3)", "estado": "EVIDENCIA",
         "detalle": "pendiente: los términos del FMI no permiten la descarga automática o sistemática sin permiso, y faltan decisiones "
                    "de criterio (qué edición corresponde a cada año y qué marca del AREAER se compara con cepo); ver el informe del "
                    "Paso 4. Nuestro lado de la comparación: regimen_cambiario_anual_para_areaer.csv"},
        {"control": "Meses de transición y regla del mes cepo (proporción de días en cepo de 0,5 o más)", "estado": "EVIDENCIA",
         "detalle": "; ".join(f"{f:%m/%Y}: cepo {r.personas_cepo_prop_dias:.3f}, parcial {r.personas_parcial_prop_dias:.3f}, "
                              f"empresas {r.controles_empresas_prop_dias:.3f}, encaje {r.encaje_ingresos_prop_dias:.3f} (mes cepo: {r.mes_cepo})"
                              for f, r in transicion.iterrows())},
    ])
    return {"series": {MENSUAL: tabla}, "controles": controles,
            "validacion": {"regimen_cambiario_anual_para_areaer.csv": (anual_para_areaer(diario), {"float_format": "%.6f"})},
            "registros": registros,
            "registros_derivados": {REGISTRO_DIARIO: (diario, {})}}
