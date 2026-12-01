"""
Nota 1 de El Pozo y el Péndulo (diciembre de 2026): "¿Corta el péndulo?". Datos de la nota (Paso 3d-3).

Pregunta (nota-1-estructura.md, en la carpeta de trabajo): ¿alcanza la energía para cortar el péndulo de
la restricción externa argentina?

Qué hace: lee la base y arma lo propio de la nota, con su corte. No arma series: las series, sus
controles y su validación están en la base (datos/series/ y datos/validacion/).
    1. g1: saldo energético (CyE - CyL) anual, 2004 al último año completo, más los acumulados enero-mes
       de corte del año anterior y del año en curso, SEPARADOS y marcados, y los últimos 4 trimestres
       publicados de la balanza de pagos. Columnas de control al lado: el mismo saldo en USD constantes
       (CPI-U, base = mes de corte) y en % del PIB (PIB en dólares del Ministerio de Economía).
       validacion/control_record.csv: el saldo de cada año en las tres medidas y su puesto en cada una.
    2. g2: producción mensual de petróleo (kbbl/d) y gas (MMm3/d), total y Vaca Muerta.
    3. g3: efecto precio y efecto cantidad sobre el saldo energético, por año (método B con datos
       vigentes), más los acumulados del corte. La tabla de variantes contra el IARAF va a validacion/.
    4. g4: saldo energético contra servicios (viajes aparte), ingreso primario y cuenta corriente,
       últimos 4 trimestres, en millones de USD.
    5. cifras_para_el_texto.csv: cada cifra que la nota puede citar, con el dato vigente, la fuente, el
       período y, aparte, la primera difusión y la cifra que circuló.
    6. Controles propios de la nota (validacion/controles_nota.csv) y la base usada (validacion/base_usada.csv:
       commit de la base y blob de Git de cada archivo de datos/series/ que se lee).
    7. Un PNG rápido por gráfico, solo para revisar los CSV (los gráficos de la nota se hacen en Datawrapper).

Cortes (decisión 7 del 01/12/2026: el corte definitivo se decide después del 3d-3; se arma con el
disponible hoy): ICA, producción, Brent y base del CPI-U, octubre de 2026 (informe del ICA del
19/11/2026); balanza de pagos, 2T 2026. Si la base no llega al corte, el script frena; si llega más
lejos, se usa solo hasta el corte.

Criterios (criterios-metodologicos.md): secciones 1 (saldo CyE - CyL, dato vigente, año completo y
acumulado), 2 (precio y cantidad, método B), 3 (producción), 9 (USD constantes con el CPI-U, base = mes
de corte; control obligatorio antes de hablar de récord), 10 (ventana desde 2004 o desde el inicio de la
serie), 22 (balanza de pagos, balance cambiario y % del PIB) y 24.2.

Fuentes: datos/series/ (sector_externo, energia, precios); para validacion/ y para la columna de cifras
que circularon, tablas de datos/validacion/ (referencias de terceros y primeras publicaciones).
Genera: graficos/g1..g4 (CSV y PNG), cifras_para_el_texto.csv y validacion/*.csv.

Uso (desde la raíz del repositorio):
    .venv/Scripts/python notas/2026-12-nota-1/armar_nota.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))  # para importar comun/ al correr este archivo directamente

import matplotlib

matplotlib.use("Agg")  # sin ventanas: solo guarda los PNG
import matplotlib.pyplot as plt
import pandas as pd

from comun.catalogo import leer_serie

CARPETA_NOTA = Path(__file__).resolve().parent
GRAFICOS = CARPETA_NOTA / "graficos"
VALIDACION = CARPETA_NOTA / "validacion"

PRIMER_ANIO = 2004                               # criterios, secciones 1 y 10
MES_DE_CORTE = pd.Timestamp("2026-10-01")        # ICA (informe del 19/11/2026), producción, Brent, base del CPI-U
TRIMESTRE_DE_CORTE_BP = pd.Timestamp("2026-04-01")  # balanza de pagos: 2T 2026 (publicada el 29/09/2026)
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
MESES_LARGOS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
                "octubre", "noviembre", "diciembre"]
TOLERANCIA_6_DECIMALES = 1e-5  # las series de precio-cantidad se guardan con 6 decimales: sumar 10 a 12 redondeos da hasta ~6e-6
BASE_CONSTANTES = f"USD de {MESES_LARGOS[MES_DE_CORTE.month - 1]} de {MES_DE_CORTE.year}"
COLUMNA_CONSTANTES = f"saldo_musd_constantes_{MESES[MES_DE_CORTE.month - 1]}_{MES_DE_CORTE.year}"

# Paleta de guia-graficos.md (como máximo 4 colores por gráfico; el resto, gris cálido)
TINTA, DORADO, AZUL, OLIVA, LADRILLO, GRIS = "#181410", "#B88C34", "#2F5D7C", "#5E7A4F", "#A63D2F", "#A8A29A"

# Archivos de la base que lee la nota (para validacion/base_usada.csv)
SERIES_USADAS = {
    "ica_anual": ("sector_externo", "ica_anual.csv", False),
    "ica_mensual": ("sector_externo", "ica_mensual.csv", True),
    "acumulados": ("sector_externo", "ica_acumulados_informes.csv", True),
    "saldo_anual": ("energia", "balanza_energetica_anual.csv", False),
    "saldo_mensual": ("energia", "balanza_energetica_mensual.csv", True),
    "cpi": ("precios", "cpi_eeuu_mensual.csv", True),
    "cocientes_anual": ("sector_externo", "cocientes_pib_anual.csv", False),
    "cocientes_trim": ("sector_externo", "cocientes_pib_trimestral.csv", True),
    "produccion": ("energia", "produccion_petroleo_gas_mensual.csv", True),
    "vaca_muerta": ("energia", "produccion_vaca_muerta_mensual.csv", True),
    "pc_mensual": ("energia", "precio_cantidad_mensual.csv", True),
    "pc_anual": ("energia", "precio_cantidad_anual.csv", False),
    "pc_acumulado": ("energia", "precio_cantidad_acumulado.csv", False),
    "indices": ("sector_externo", "indices_comercio_mensual.csv", True),
    "bp_trim": ("sector_externo", "balanza_pagos_trimestral.csv", True),
    "bp_4t": ("sector_externo", "balanza_pagos_4_trimestres.csv", True),
    "bp_anual": ("sector_externo", "balanza_pagos_anual.csv", False),
    "cambiario_mensual": ("sector_externo", "balance_cambiario_mensual.csv", True),
    "cambiario_anual": ("sector_externo", "balance_cambiario_anual.csv", False),
    "brent": ("energia", "precios_internacionales_mensual.csv", True),
    "brent_diario": ("energia", "precios_internacionales_diario.csv", True),
    "brent_anual": ("energia", "precios_internacionales_anual.csv", False),
}
MESES_EN_LETRAS = ["un mes", "dos meses", "tres meses", "cuatro meses", "cinco meses", "seis meses", "siete meses",
                   "ocho meses", "nueve meses", "diez meses", "once meses"]
# Tablas de datos/validacion/ que se copian o citan (referencias de terceros y primeras publicaciones)
VALIDACION_USADA = {
    "iaraf": "datos/validacion/energia/precio_cantidad_vs_iaraf_2025.csv",
    "referencias_saldo": "datos/validacion/energia/cye_cyl_vs_referencias_publicadas.csv",
    "cancilleria": "datos/validacion/sector_externo/cocientes_pib_vs_cancilleria.csv",
    "cambiario": "datos/validacion/sector_externo/balance_cambiario_validacion.csv",
}


def trimestre(fecha: pd.Timestamp) -> str:
    return f"{(fecha.month + 2) // 3}T {fecha.year}"


def acumulado(anio: int) -> str:
    return f"{anio} ene-{MESES[MES_DE_CORTE.month - 1]}"


# ---------------------------------------------------------------------------------------------
# 1. Lectura de la base, con el corte
# ---------------------------------------------------------------------------------------------
def leer_base() -> dict:
    base = {clave: leer_serie(bloque, archivo, indice_fecha=fecha) for clave, (bloque, archivo, fecha) in SERIES_USADAS.items()}
    base["acumulados"]["mes_informe"] = pd.to_datetime(base["acumulados"]["mes_informe"])
    base["validacion"] = {clave: pd.read_csv(RAIZ / ruta) for clave, ruta in VALIDACION_USADA.items()}

    mensuales = {"ica_mensual": "ICA", "saldo_mensual": "saldo energético", "cpi": "CPI-U", "produccion": "producción",
                 "vaca_muerta": "Vaca Muerta", "pc_mensual": "precio-cantidad", "indices": "índices de precios y cantidades",
                 "brent": "Brent", "cambiario_mensual": "balance cambiario"}
    for clave, nombre in mensuales.items():
        if base[clave].index.max() < MES_DE_CORTE:
            raise ValueError(f"La base de {nombre} llega a {base[clave].index.max():%m/%Y}: no tiene el mes de corte ({MES_DE_CORTE:%m/%Y})")
        base[clave] = base[clave].loc[:MES_DE_CORTE]
    fin_del_corte = MES_DE_CORTE + pd.offsets.MonthEnd(0)
    if base["brent_diario"].index.max() < MES_DE_CORTE:
        raise ValueError(f"La base del Brent diario no llega al mes de corte ({MES_DE_CORTE:%m/%Y})")
    base["brent_diario"] = base["brent_diario"].loc[:fin_del_corte]
    for clave in ("bp_trim", "bp_4t", "cocientes_trim"):
        if base[clave].index.max() < TRIMESTRE_DE_CORTE_BP:
            raise ValueError(f"La base de {clave} no llega al trimestre de corte ({trimestre(TRIMESTRE_DE_CORTE_BP)})")
        base[clave] = base[clave].loc[:TRIMESTRE_DE_CORTE_BP]
    if (base["acumulados"]["mes_informe"] == MES_DE_CORTE).sum() != 1:
        raise ValueError(f"La base no tiene (una sola vez) el informe del ICA del mes de corte ({MES_DE_CORTE:%m/%Y})")
    base["ultimo_anio"] = MES_DE_CORTE.year - 1 if MES_DE_CORTE.month < 12 else MES_DE_CORTE.year
    if base["saldo_anual"].index.max() < base["ultimo_anio"]:
        raise ValueError(f"La base no tiene el anual oficial de {base['ultimo_anio']}")
    return base


def deflactado(base: dict) -> pd.Series:
    """Saldo energético mensual en USD constantes del mes de corte (sección 9: valor x CPI base / CPI del mes)."""
    cpi = base["cpi"]["cpi_u_indice"]
    saldo = base["saldo_mensual"]["saldo_cye_cyl_musd"].loc[f"{PRIMER_ANIO}":]
    factor = (cpi.loc[MES_DE_CORTE] / cpi).reindex(saldo.index)
    if factor.isna().any():
        raise ValueError("Falta el CPI-U de algún mes del saldo energético")
    return saldo * factor


# ---------------------------------------------------------------------------------------------
# 2. g1 y control del récord
# ---------------------------------------------------------------------------------------------
def meses_de_4_trimestres(hasta: pd.Timestamp) -> pd.DatetimeIndex:
    return pd.date_range(hasta - pd.DateOffset(months=9), hasta + pd.DateOffset(months=2), freq="MS")


def armar_g1(base: dict, constantes: pd.Series) -> pd.DataFrame:
    ica, saldo, cocientes = base["ica_anual"], base["saldo_anual"], base["cocientes_anual"]
    constantes_anual = constantes.groupby(constantes.index.year).agg(["sum", "count"])
    filas = []
    for anio in range(PRIMER_ANIO, base["ultimo_anio"] + 1):
        if constantes_anual.loc[anio, "count"] != 12:
            raise ValueError(f"{anio}: el saldo mensual no tiene los 12 meses")
        filas.append({"periodo": str(anio), "tipo_periodo": "año",
                      "expo_cye_musd": ica.loc[anio, "expo_cye_musd"], "impo_cyl_musd": ica.loc[anio, "impo_cyl_musd"],
                      "saldo_cye_cyl_musd": saldo.loc[anio, "saldo_cye_cyl_musd"],
                      COLUMNA_CONSTANTES: constantes_anual.loc[anio, "sum"],
                      "saldo_pct_pib": cocientes.loc[anio, "saldo_energetico_pct_pib"],
                      "nota": "provisorio (INDEC)" if bool(saldo.loc[anio, "provisorio"]) else ""})
    informe = base["acumulados"][base["acumulados"]["mes_informe"] == MES_DE_CORTE].iloc[0]
    fecha_informe = pd.Timestamp(informe.name)
    for anio, prefijo in ((MES_DE_CORTE.year - 1, "acum_ant_"), (MES_DE_CORTE.year, "acum_")):
        meses = constantes.loc[f"{anio}-01":f"{anio}-{MES_DE_CORTE.month:02d}"]
        filas.append({"periodo": acumulado(anio), "tipo_periodo": f"acumulado ene-{MESES[MES_DE_CORTE.month - 1]} (no es un año completo)",
                      "expo_cye_musd": informe[f"{prefijo}expo_cye_musd"], "impo_cyl_musd": informe[f"{prefijo}impo_cyl_musd"],
                      "saldo_cye_cyl_musd": informe[f"{prefijo}expo_cye_musd"] - informe[f"{prefijo}impo_cyl_musd"],
                      COLUMNA_CONSTANTES: meses.sum(), "saldo_pct_pib": float("nan"),
                      "nota": f"acumulado del informe del ICA del {fecha_informe:%d/%m/%Y}; % del PIB: no se calcula para un período "
                              "menor a un año (decisión 2.b del 01/12/2026: va el de los últimos 4 trimestres)"})
    meses_4t = meses_de_4_trimestres(TRIMESTRE_DE_CORTE_BP)
    mensual = base["ica_mensual"].loc[meses_4t]
    filas.append({"periodo": f"4 trimestres a {trimestre(TRIMESTRE_DE_CORTE_BP)}",
                  "tipo_periodo": "últimos 4 trimestres publicados de la balanza de pagos (control del % del PIB del año en curso)",
                  "expo_cye_musd": mensual["expo_cye_musd"].sum(), "impo_cyl_musd": mensual["impo_cyl_musd"].sum(),
                  "saldo_cye_cyl_musd": base["saldo_mensual"].loc[meses_4t, "saldo_cye_cyl_musd"].sum(),
                  COLUMNA_CONSTANTES: constantes.loc[meses_4t].sum(),
                  "saldo_pct_pib": base["cocientes_trim"].loc[TRIMESTRE_DE_CORTE_BP, "saldo_energetico_pct_pib_4_trimestres"],
                  "nota": f"{MESES[meses_4t[0].month - 1]} {meses_4t[0].year} a {MESES[meses_4t[-1].month - 1]} {meses_4t[-1].year}, "
                          "suma de la serie mensual vigente; % del PIB con el PIB en dólares del Ministerio de Economía de los mismos 4 trimestres "
                          "(decisión 2.b del 01/12/2026)"})
    return pd.DataFrame(filas)


def armar_control_record(g1: pd.DataFrame, base: dict) -> pd.DataFrame:
    """Puesto de cada año completo en cada medida (1 = mayor superávit). Las filas de 2026 no son años:
    no tienen puesto; van con el que ocuparían entre los años completos, como referencia. Además del % del
    PIB con el PIB del Ministerio de Economía, el control con el A 3500 (pedido de la auditoría del 3d-3)."""
    control_a3500 = {str(a): v for a, v in base["cocientes_anual"]["saldo_energetico_pct_pib_control"].items()}
    control_a3500[f"4 trimestres a {trimestre(TRIMESTRE_DE_CORTE_BP)}"] = \
        base["cocientes_trim"].loc[TRIMESTRE_DE_CORTE_BP, "saldo_energetico_pct_pib_4_trimestres_control"]
    g1 = g1.assign(saldo_pct_pib_control_a3500=g1["periodo"].map(control_a3500))
    medidas = {"saldo_cye_cyl_musd": "corrientes", COLUMNA_CONSTANTES: "constantes", "saldo_pct_pib": "pct_pib",
               "saldo_pct_pib_control_a3500": "pct_pib_control_a3500"}
    anios = g1[g1["tipo_periodo"] == "año"]
    otros = g1[(g1["tipo_periodo"] != "año") & (g1["periodo"] != acumulado(MES_DE_CORTE.year - 1))]  # 2026: acumulado y 4 trimestres
    tabla = pd.concat([anios, otros])[["periodo", "tipo_periodo", *medidas]].rename(columns={"saldo_cye_cyl_musd": "saldo_musd_corrientes"})
    for columna, sufijo in medidas.items():
        nombre = "saldo_musd_corrientes" if columna == "saldo_cye_cyl_musd" else columna
        puestos = anios[columna].rank(ascending=False, method="min")
        tabla[f"puesto_{sufijo}"] = puestos.reindex(tabla.index)
        tabla[f"puesto_referencia_{sufijo}"] = [
            float("nan") if fila["tipo_periodo"] == "año" or pd.isna(fila[nombre]) else 1 + (anios[columna] > fila[nombre]).sum()
            for _, fila in tabla.iterrows()]
    tabla["nota"] = [
        "" if tipo == "año" else f"no es un año calendario: puesto_referencia_* = el puesto que ocuparía entre los {len(anios)} años completos"
        + ("; sin % del PIB (decisión 2.b)" if tipo.startswith("acumulado") else "")
        for tipo in tabla["tipo_periodo"]]
    columnas = ["periodo", "tipo_periodo", "saldo_musd_corrientes", "puesto_corrientes", COLUMNA_CONSTANTES, "puesto_constantes",
                "saldo_pct_pib", "puesto_pct_pib", "saldo_pct_pib_control_a3500", "puesto_pct_pib_control_a3500",
                "puesto_referencia_corrientes", "puesto_referencia_constantes", "puesto_referencia_pct_pib",
                "puesto_referencia_pct_pib_control_a3500", "nota"]
    tabla = tabla[columnas]
    for columna in [c for c in columnas if c.startswith("puesto")]:
        tabla[columna] = tabla[columna].astype("Int64")
    return tabla.reset_index(drop=True)


# ---------------------------------------------------------------------------------------------
# 3. g2, g3 y g4
# ---------------------------------------------------------------------------------------------
def armar_g2(base: dict) -> pd.DataFrame:
    produccion, vm = base["produccion"], base["vaca_muerta"]
    tabla = pd.DataFrame({"petroleo_total_kbbl_d": produccion["petroleo_total_kbbl_d"],
                          "petroleo_vaca_muerta_kbbl_d": vm["petroleo_kbbl_d"].reindex(produccion.index),
                          "gas_total_mm3_d": produccion["gas_total_mm3_d"],
                          "gas_vaca_muerta_mm3_d": vm["gas_mm3_d"].reindex(produccion.index)})
    tabla.index.name = "fecha"
    return tabla


def _efectos(tabla: pd.DataFrame) -> pd.DataFrame:
    """Columnas de g3, con el efecto de las importaciones sobre el saldo (signo invertido: + = ahorro)."""
    return pd.DataFrame({
        "efecto_precio_saldo_musd": tabla["efecto_precio_saldo_musd"],
        "efecto_cantidad_saldo_musd": tabla["efecto_cantidad_saldo_musd"],
        "variacion_saldo_musd": tabla["variacion_saldo_musd"],
        "expo_cye_efecto_precio_musd": tabla["efecto_precio_expo_cye_musd"],
        "expo_cye_efecto_cantidad_musd": tabla["efecto_cantidad_expo_cye_musd"],
        "impo_cyl_efecto_precio_sobre_saldo_musd": -tabla["efecto_precio_impo_cyl_musd"],
        "impo_cyl_efecto_cantidad_sobre_saldo_musd": -tabla["efecto_cantidad_impo_cyl_musd"],
    })


def armar_g3(base: dict) -> pd.DataFrame:
    anual = base["pc_anual"].loc[: base["ultimo_anio"]]
    g3 = _efectos(anual)
    g3.insert(0, "periodo", [str(a) for a in g3.index])
    g3.insert(1, "tipo_periodo", "año")
    filas = [g3]
    mensual = base["pc_mensual"]
    for anio in (MES_DE_CORTE.year - 1, MES_DE_CORTE.year):
        meses = mensual.loc[f"{anio}-01":f"{anio}-{MES_DE_CORTE.month:02d}"]
        if len(meses) != MES_DE_CORTE.month:
            raise ValueError(f"precio-cantidad {anio}: faltan meses")
        suma = _efectos(meses.sum().to_frame().T)
        suma.insert(0, "periodo", acumulado(anio))
        suma.insert(1, "tipo_periodo", f"acumulado ene-{MESES[MES_DE_CORTE.month - 1]} (no es un año completo)")
        filas.append(suma)
    return pd.concat(filas, ignore_index=True)


def armar_g4(base: dict) -> pd.DataFrame:
    bp = base["bp_4t"]
    doce_meses = base["saldo_mensual"]["saldo_cye_cyl_musd"].rolling(12, min_periods=12).sum()
    tabla = pd.DataFrame({"trimestre": [trimestre(f) for f in bp.index]}, index=bp.index)
    tabla["saldo_energetico_musd"] = [doce_meses.get(f + pd.DateOffset(months=2)) for f in bp.index]
    for columna in ("viajes_musd", "servicios_sin_viajes_musd", "ingreso_primario_musd", "utilidades_dividendos_musd",
                    "intereses_musd", "cuenta_corriente_musd", "bienes_musd", "servicios_musd", "ingreso_secundario_musd"):
        tabla[columna] = bp[columna]
    tabla.index.name = "fecha"
    return tabla


# ---------------------------------------------------------------------------------------------
# 4. Cifras para el texto
# ---------------------------------------------------------------------------------------------
def armar_cifras(base: dict, g1: pd.DataFrame, record: pd.DataFrame, g2: pd.DataFrame, g3: pd.DataFrame, g4: pd.DataFrame) -> pd.DataFrame:
    filas = []

    def cifra(tema, nombre, periodo, valor, unidad, fuente, archivo, primera=None, circulo=None, quien="", nota=""):
        if primera is not None and pd.notna(primera) and abs(float(primera) - float(valor)) < 0.001:
            # Sin revisión: la primera difusión es el dato vigente (las columnas aparte quedan vacías).
            primera, circulo, quien = None, None, ""
            nota = "sin revisión: la primera difusión es igual al dato vigente" + (f"; {nota}" if nota else "")
        filas.append({"tema": tema, "cifra": nombre, "periodo": periodo, "valor_vigente": valor, "unidad": unidad,
                      "fuente": fuente, "archivo_base": archivo, "primera_difusion": primera, "cifra_que_circulo": circulo,
                      "quien_la_difundio": quien, "nota": nota})

    ultimo, anterior = base["ultimo_anio"], base["ultimo_anio"] - 1
    g1a = g1.set_index("periodo")
    ref = base["validacion"]["referencias_saldo"].set_index("periodo")
    ica = base["ica_anual"]
    ICA = "INDEC, Intercambio comercial argentino (CyE - CyL)"
    # --- Saldo energético ---
    for anio in (anterior, ultimo):
        r = ref.loc[str(anio)] if str(anio) in ref.index else None
        cifra("saldo energético", "Saldo energético (CyE - CyL)", str(anio), g1a.loc[str(anio), "saldo_cye_cyl_musd"], "millones de USD corrientes",
              ICA + ", anual oficial (provisorio)", "datos/series/energia/balanza_energetica_anual.csv",
              None if r is None else r["primera_publicacion_indec"], None if r is None else r["referencia_publicada"],
              "" if r is None else f"{r['publicado_por']} (primera publicación del INDEC: {r['fuente_primera_publicacion']})",
              "regla de revisiones (sección 1): se usa el vigente; si se cita el que circuló, se aclara")
    for nombre, columna in (("Exportaciones de Combustibles y energía (CyE)", "expo_cye_musd"), ("Importaciones de Combustibles y lubricantes (CyL)", "impo_cyl_musd")):
        cifra("saldo energético", nombre, str(ultimo), ica.loc[ultimo, columna], "millones de USD corrientes", ICA + ", anual oficial (provisorio)",
              "datos/series/sector_externo/ica_anual.csv", None if str(ultimo) not in ref.index else ref.loc[str(ultimo), columna.replace("_musd", "_primera")])
    cifra("saldo energético", "Saldo comercial de bienes (ICA)", str(ultimo), ica.loc[ultimo, "saldo_total_musd"], "millones de USD corrientes",
          "INDEC, Intercambio comercial argentino, anual oficial (provisorio)", "datos/series/sector_externo/ica_anual.csv")
    primera_2025 = base["acumulados"][base["acumulados"]["mes_informe"] == pd.Timestamp(f"{ultimo}-12-01")]
    peso_primera = None
    if len(primera_2025):
        p = primera_2025.iloc[0]
        peso_primera = (p["acum_expo_cye_musd"] - p["acum_impo_cyl_musd"]) / p["acum_saldo_total_musd"] * 100
    cifra("saldo energético", "Peso del saldo energético en el saldo comercial de bienes", str(ultimo),
          g1a.loc[str(ultimo), "saldo_cye_cyl_musd"] / ica.loc[ultimo, "saldo_total_musd"] * 100, "% del saldo de bienes",
          "INDEC, ICA (cálculo con anuales oficiales)", "datos/series/sector_externo/ica_anual.csv y energia/balanza_energetica_anual.csv",
          peso_primera, None, "IARAF lo difundió como \"alrededor del 70%\" (criterios, sección 1)",
          "se usa siempre junto con el saldo en dólares (sección 1)")
    for anio in (MES_DE_CORTE.year - 1, MES_DE_CORTE.year):
        cifra("saldo energético", "Saldo energético (CyE - CyL), acumulado", acumulado(anio), g1a.loc[acumulado(anio), "saldo_cye_cyl_musd"],
              "millones de USD corrientes", ICA + ", acumulado del informe del mes de corte", "datos/series/sector_externo/ica_acumulados_informes.csv",
              nota="período parcial: no se compara con años completos")
    actual, previo = g1a.loc[acumulado(MES_DE_CORTE.year), "saldo_cye_cyl_musd"], g1a.loc[acumulado(MES_DE_CORTE.year - 1), "saldo_cye_cyl_musd"]
    comparacion = f"{acumulado(MES_DE_CORTE.year)} contra {acumulado(MES_DE_CORTE.year - 1)}"
    principal = "comparación principal de 2026: ene-oct contra ene-oct y los últimos 4 trimestres (decisión del 01/12/2026)"
    cifra("saldo energético", "Saldo energético (CyE - CyL), variación interanual del acumulado", comparacion, actual - previo,
          "millones de USD corrientes", ICA + ", acumulados del informe del mes de corte", "datos/series/sector_externo/ica_acumulados_informes.csv",
          nota=principal + "; en USD corrientes, como toda comparación contra el año anterior (sección 9)")
    cifra("saldo energético", "Saldo energético (CyE - CyL), variación interanual del acumulado", comparacion, (actual / previo - 1) * 100,
          "%", ICA + ", acumulados del informe del mes de corte", "datos/series/sector_externo/ica_acumulados_informes.csv", nota=principal)
    cuatro = f"4 trimestres a {trimestre(TRIMESTRE_DE_CORTE_BP)}"
    cifra("saldo energético", "Saldo energético (CyE - CyL), últimos 4 trimestres", cuatro, g1a.loc[cuatro, "saldo_cye_cyl_musd"],
          "millones de USD corrientes", ICA + ", suma de la serie mensual vigente", "datos/series/energia/balanza_energetica_mensual.csv")
    # --- Control del récord (sección 9) ---
    rec = record.set_index("periodo")
    anios = record[record["tipo_periodo"] == "año"]
    for medida, columna, unidad, puesto in (("USD corrientes", "saldo_musd_corrientes", "millones de USD corrientes", "puesto_corrientes"),
                                            (BASE_CONSTANTES, COLUMNA_CONSTANTES, f"millones de {BASE_CONSTANTES}", "puesto_constantes"),
                                            ("% del PIB", "saldo_pct_pib", "% del PIB", "puesto_pct_pib")):
        fuente = {"USD corrientes": ICA, "% del PIB": ICA + "; PIB en dólares del Ministerio de Economía"}.get(
            medida, ICA + f"; CPI-U del BLS, base {MESES_LARGOS[MES_DE_CORTE.month - 1]} de {MES_DE_CORTE.year}")
        cifra("récord (sección 9)", f"Saldo energético {ultimo} en {medida}", str(ultimo), rec.loc[str(ultimo), columna], unidad, fuente,
              "notas/2026-12-nota-1/validacion/control_record.csv")
        cifra("récord (sección 9)", f"Puesto de {ultimo} entre los {len(anios)} años completos ({PRIMER_ANIO}-{ultimo}), en {medida}", str(ultimo),
              rec.loc[str(ultimo), puesto], "puesto (1 = mayor superávit)", fuente, "notas/2026-12-nota-1/validacion/control_record.csv")
        mejor = anios.loc[anios[columna].idxmax()]
        cifra("récord (sección 9)", f"Año con el mayor superávit energético en {medida}", mejor["periodo"], mejor[columna], unidad, fuente,
              "notas/2026-12-nota-1/validacion/control_record.csv")
        for periodo in (acumulado(MES_DE_CORTE.year), cuatro):
            if pd.notna(rec.loc[periodo, columna]):
                cifra("récord (sección 9)", f"Saldo energético {periodo} en {medida} (no es un año calendario)", periodo, rec.loc[periodo, columna],
                      unidad, fuente, "notas/2026-12-nota-1/validacion/control_record.csv",
                      nota=f"puesto que ocuparía entre los años completos: {rec.loc[periodo, puesto.replace('puesto_', 'puesto_referencia_')]}")
    # Decisión 1 del 01/12/2026 (auditoría del 3d-3): la frase va solo en USD corrientes y constantes, con el
    # período explícito, y solo si el dato la sostiene. En % del PIB no se afirma.
    periodo_actual = acumulado(MES_DE_CORTE.year)
    for medida, columna, unidad, fuente in (("USD corrientes", "saldo_musd_corrientes", "millones de USD corrientes", ICA),
                                            (BASE_CONSTANTES, COLUMNA_CONSTANTES, f"millones de {BASE_CONSTANTES}",
                                             ICA + f"; CPI-U del BLS, base {MESES_LARGOS[MES_DE_CORTE.month - 1]} de {MES_DE_CORTE.year}")):
        mejor = anios.loc[anios[columna].idxmax()]
        if rec.loc[periodo_actual, columna] > mejor[columna]:
            cifra("récord (sección 9)", f"Con {MESES_EN_LETRAS[MES_DE_CORTE.month - 1]}, {MES_DE_CORTE.year} supera a cualquier año completo ({medida})",
                  periodo_actual, rec.loc[periodo_actual, columna], unidad, fuente, "notas/2026-12-nota-1/validacion/control_record.csv",
                  nota=f"período explícito: enero a {MESES_LARGOS[MES_DE_CORTE.month - 1]} de {MES_DE_CORTE.year} contra los {len(anios)} años completos "
                       f"{PRIMER_ANIO}-{ultimo}; el mayor año completo es {mejor['periodo']} ({mejor[columna]:.1f}). En % del PIB no se afirma "
                       "(decisión del 01/12/2026)")
    # --- Precio y cantidad ---
    g3a = g3.set_index("periodo")
    iaraf = base["validacion"]["iaraf"]
    iaraf = iaraf[(iaraf["periodo"].astype(str) == str(ultimo)) & iaraf["variante"].str.startswith("IARAF")]
    for columna, nombre in (("efecto_precio_saldo_musd", "Efecto precio sobre el saldo energético"),
                            ("efecto_cantidad_saldo_musd", "Efecto cantidad sobre el saldo energético")):
        clave = "saldo_precio" if "precio" in columna else "saldo_cantidad"
        cifra("precio y cantidad", nombre, str(ultimo), g3a.loc[str(ultimo), columna], "millones de USD corrientes (contra el año anterior)",
              "Estimación propia con índices de precios y valores del INDEC (método B, sección 2)", "datos/series/energia/precio_cantidad_anual.csv",
              None, None if iaraf.empty else iaraf.iloc[0][clave], "IARAF (N. Argañaraz, Revista Mercado, 22/01/2026)",
              "no cierra contra el IARAF en el año (ver validacion/precio_cantidad_variantes_2025.csv); diciembre sí cierra")
        cifra("precio y cantidad", nombre, acumulado(MES_DE_CORTE.year), g3a.loc[acumulado(MES_DE_CORTE.year), columna],
              "millones de USD corrientes (contra el mismo período del año anterior)", "Estimación propia (método B, sección 2)",
              "datos/series/energia/precio_cantidad_mensual.csv")
    # Brent (decisión 2 del 01/12/2026): el anual oficial de la EIA y, para los acumulados, el promedio de los
    # diarios (el mismo método); el promedio simple de los meses va como control en la nota de cada cifra.
    brent, diario = base["brent"]["brent_usd_bbl"], base["brent_diario"]["brent_usd_bbl"]
    cifra("precio y cantidad", "Brent spot FOB, promedio anual (EIA)", str(ultimo), base["brent_anual"].loc[ultimo, "brent_usd_bbl"],
          "USD por barril (corrientes)", "EIA (RBRTE, anual)", "datos/series/energia/precios_internacionales_anual.csv",
          nota=f"control: promedio simple de los 12 meses, {base['brent_anual'].loc[ultimo, 'brent_promedio_meses_usd_bbl']:.3f}")
    promedios = {}
    for anio in (MES_DE_CORTE.year - 1, MES_DE_CORTE.year):
        dias = diario.loc[f"{anio}-01":f"{anio}-{MES_DE_CORTE.month:02d}"]  # enero al último día del mes de corte
        meses = brent.loc[f"{anio}-01":f"{anio}-{MES_DE_CORTE.month:02d}"]
        promedios[anio] = dias.mean()
        cifra("precio y cantidad", "Brent spot FOB, promedio de los diarios", acumulado(anio), dias.mean(), "USD por barril (corrientes)",
              "EIA (RBRTE, diario)", "datos/series/energia/precios_internacionales_diario.csv",
              nota=f"{len(dias)} días con dato; mismo método que el anual de la EIA; control: promedio simple de los meses, {meses.mean():.3f}")
    cifra("precio y cantidad", "Brent spot FOB, variación interanual del promedio de los diarios",
          f"{acumulado(MES_DE_CORTE.year)} contra {acumulado(MES_DE_CORTE.year - 1)}",
          (promedios[MES_DE_CORTE.year] / promedios[MES_DE_CORTE.year - 1] - 1) * 100, "%", "EIA (RBRTE, diario)",
          "datos/series/energia/precios_internacionales_diario.csv")
    cifra("precio y cantidad", "Brent spot FOB, promedio mensual", f"{MESES[MES_DE_CORTE.month - 1]} {MES_DE_CORTE.year}", brent.loc[MES_DE_CORTE],
          "USD por barril (corrientes)", "EIA (RBRTE, mensual)", "datos/series/energia/precios_internacionales_mensual.csv")
    # --- Producción ---
    hace_un_anio = MES_DE_CORTE - pd.DateOffset(years=1)
    for columna, nombre, unidad in (("petroleo_total_kbbl_d", "Producción de petróleo, total", "miles de barriles por día"),
                                    ("petroleo_vaca_muerta_kbbl_d", "Producción de petróleo, Vaca Muerta", "miles de barriles por día"),
                                    ("gas_total_mm3_d", "Producción de gas, total", "millones de m3 por día"),
                                    ("gas_vaca_muerta_mm3_d", "Producción de gas, Vaca Muerta", "millones de m3 por día")):
        archivo = "datos/series/energia/produccion_" + ("vaca_muerta_mensual.csv" if "vaca" in columna else "petroleo_gas_mensual.csv")
        nota = ("dato vigente de la SE; el gas total difiere de los comunicados de la SE (-0,42% en 07/2026 y -0,51% en 09/2026; Paso 3d-1): "
                "la serie mixta de gas va como control cuando vuelva el portal de la SE") if columna == "gas_total_mm3_d" else "dato vigente de la SE"
        cifra("producción", nombre, f"{MESES[MES_DE_CORTE.month - 1]} {MES_DE_CORTE.year}", g2.loc[MES_DE_CORTE, columna], unidad,
              "Secretaría de Energía (Capítulo IV y datos por pozo)", archivo, nota=nota)
        cifra("producción", nombre + ", variación interanual", f"{MESES[MES_DE_CORTE.month - 1]} {MES_DE_CORTE.year}",
              (g2.loc[MES_DE_CORTE, columna] / g2.loc[hace_un_anio, columna] - 1) * 100, "%", "Secretaría de Energía", archivo)
    for fluido in ("petroleo", "gas"):
        cifra("producción", f"Participación de Vaca Muerta en la producción de {'petróleo' if fluido == 'petroleo' else 'gas'}",
              f"{MESES[MES_DE_CORTE.month - 1]} {MES_DE_CORTE.year}",
              g2.loc[MES_DE_CORTE, f"{fluido}_vaca_muerta_{'kbbl_d' if fluido == 'petroleo' else 'mm3_d'}"]
              / g2.loc[MES_DE_CORTE, f"{fluido}_total_{'kbbl_d' if fluido == 'petroleo' else 'mm3_d'}"] * 100, "% del total",
              "Secretaría de Energía", "datos/series/energia/produccion_*.csv")
    # --- Balanza de pagos ---
    canc = base["validacion"]["cancilleria"].set_index("periodo")
    bp_anual, bp_trim = base["bp_anual"], base["bp_trim"]
    BP = "INDEC, Balanza de pagos (MBP6)"
    for periodo, valor, archivo in ((str(ultimo), bp_anual.loc[ultimo, "cuenta_corriente_musd"], "datos/series/sector_externo/balanza_pagos_anual.csv"),
                                    (trimestre(TRIMESTRE_DE_CORTE_BP - pd.DateOffset(months=3)), bp_trim.loc[TRIMESTRE_DE_CORTE_BP - pd.DateOffset(months=3), "cuenta_corriente_musd"],
                                     "datos/series/sector_externo/balanza_pagos_trimestral.csv"),
                                    (trimestre(TRIMESTRE_DE_CORTE_BP), bp_trim.loc[TRIMESTRE_DE_CORTE_BP, "cuenta_corriente_musd"],
                                     "datos/series/sector_externo/balanza_pagos_trimestral.csv")):
        clave = periodo if " " not in periodo else f"{periodo.split()[1]}T{periodo.split()[0][0]}"
        r = canc.loc[clave] if clave in canc.index else None
        cifra("balanza de pagos", "Cuenta corriente", periodo, valor, "millones de USD", BP, archivo,
              None if r is None else r["cc_primera_publicacion_musd"], None if r is None else round(r["cc_primera_publicacion_musd"]),
              "" if r is None else f"INDEC, primera publicación ({r['primera_publicacion']}); es la que usó Cancillería",
              "se usa el vigente (sección 1); el INDEC revisa los trimestres anteriores en cada publicación")
        if r is not None:
            revisada = abs(r["cc_primera_publicacion_musd"] - valor) >= 0.001
            cifra("balanza de pagos", "Cuenta corriente en % del PIB", periodo, r["mecon_pct"], "% del PIB",
                  BP + "; PIB en dólares del Ministerio de Economía", "datos/series/sector_externo/cocientes_pib_*.csv",
                  None, r["cancilleria_pct"], "Cancillería (con la cuenta corriente de la primera publicación)",
                  (f"con la cuenta corriente de la primera publicación y el mismo PIB daría {r['mecon_con_cc_primera_publicacion_pct']:.3f} "
                   "(cálculo propio, datos/validacion/sector_externo/cocientes_pib_vs_cancilleria.csv)") if revisada
                  else "la cuenta corriente no se revisó; Cancillería publica un decimal")
    cifra("balanza de pagos", "Cuenta corriente en % del PIB, últimos 4 trimestres", cuatro,
          base["cocientes_trim"].loc[TRIMESTRE_DE_CORTE_BP, "cuenta_corriente_pct_pib_4_trimestres"], "% del PIB",
          BP + "; PIB en dólares del Ministerio de Economía", "datos/series/sector_externo/cocientes_pib_trimestral.csv")
    ultimo_4t = g4.loc[TRIMESTRE_DE_CORTE_BP]
    for columna, nombre in (("cuenta_corriente_musd", "Cuenta corriente"), ("bienes_musd", "Bienes"), ("servicios_musd", "Servicios"),
                            ("viajes_musd", "Servicios: viajes"), ("servicios_sin_viajes_musd", "Servicios sin viajes"),
                            ("ingreso_primario_musd", "Ingreso primario"), ("utilidades_dividendos_musd", "Ingreso primario: utilidades y dividendos"),
                            ("intereses_musd", "Ingreso primario: intereses"), ("ingreso_secundario_musd", "Ingreso secundario")):
        if columna != "cuenta_corriente_musd":
            cifra("balanza de pagos", nombre, str(ultimo), bp_anual.loc[ultimo, columna], "millones de USD", BP,
                  "datos/series/sector_externo/balanza_pagos_anual.csv")
        cifra("balanza de pagos", nombre + ", últimos 4 trimestres", cuatro, ultimo_4t[columna], "millones de USD", BP,
              "datos/series/sector_externo/balanza_pagos_4_trimestres.csv")
    # --- Balance cambiario (complemento; nunca se suma con la balanza de pagos) ---
    camb = base["validacion"]["cambiario"]
    cepa = camb[camb["fuente_referencia"].str.startswith("CEPA")]
    BC = "BCRA, balance cambiario (base caja, mercado de cambios)"
    mensual = base["cambiario_mensual"]
    for columna, nombre in (("compras_netas_billetes_divisas_spnf_positivo_compras_musd",
                             "Compras netas de billetes y divisas sin fines específicos, sector privado no financiero"),
                            ("compras_netas_billetes_divisas_personas_humanas_positivo_compras_musd",
                             "Compras netas de billetes y divisas sin fines específicos, personas humanas"),
                            ("cuenta_corriente_cambiaria_musd", "Cuenta corriente cambiaria")):
        es_spnf = "spnf" in columna
        cifra("balance cambiario", nombre, str(ultimo), base["cambiario_anual"].loc[ultimo, columna], "millones de USD", BC,
              "datos/series/sector_externo/balance_cambiario_anual.csv", None,
              cepa.iloc[0]["referencia"] if es_spnf and len(cepa) else None, "CEPA (\"formación de activos externos\")" if es_spnf else "",
              "es lo que los analistas llaman formación de activos externos; el BCRA aclara que no todo incrementa la posición de activos "
              "externos (una parte queda depositada en bancos locales)" if "compras" in columna else "")
        for anio in (MES_DE_CORTE.year - 1, MES_DE_CORTE.year):
            cifra("balance cambiario", nombre, acumulado(anio), mensual.loc[f"{anio}-01":f"{anio}-{MES_DE_CORTE.month:02d}", columna].sum(),
                  "millones de USD", BC, "datos/series/sector_externo/balance_cambiario_mensual.csv")
    tabla = pd.DataFrame(filas)
    tabla.insert(0, "id", range(1, len(tabla) + 1))
    return tabla


# ---------------------------------------------------------------------------------------------
# 5. Validación propia de la nota
# ---------------------------------------------------------------------------------------------
def ruta_indice_cantidades(base: dict) -> pd.DataFrame:
    """Para el recuadro de método: el reparto que daría usar el índice de CANTIDADES del INDEC en lugar del
    de precios (efecto cantidad = V(t-12) x (Q(t)/Q(t-12) - 1); efecto precio = el resto). Como los índices
    mensuales por rubro no cumplen V = P x Q, da otro reparto. No es la base: es una ilustración."""
    ica, indices = base["ica_mensual"], base["indices"]
    filas = []
    for anio in (base["ultimo_anio"],):
        fila = {"anio": anio}
        for flujo, valor, cantidad, signo in (("expo_cye", "expo_cye_musd", "expo_cye_cantidad_indice", 1),
                                              ("impo_cyl", "impo_cyl_musd", "impo_cyl_cantidad_indice", -1)):
            v, q = ica[valor], indices[cantidad]
            efecto_cantidad = (v.shift(12) * (q / q.shift(12) - 1)).loc[str(anio)].sum()
            variacion = (v - v.shift(12)).loc[str(anio)].sum()
            fila[f"{flujo}_efecto_cantidad_sobre_saldo_musd"] = signo * efecto_cantidad
            fila[f"{flujo}_efecto_precio_sobre_saldo_musd"] = signo * (variacion - efecto_cantidad)
        fila["saldo_efecto_precio_musd"] = fila["expo_cye_efecto_precio_sobre_saldo_musd"] + fila["impo_cyl_efecto_precio_sobre_saldo_musd"]
        fila["saldo_efecto_cantidad_musd"] = fila["expo_cye_efecto_cantidad_sobre_saldo_musd"] + fila["impo_cyl_efecto_cantidad_sobre_saldo_musd"]
        base_b = base["pc_anual"].loc[anio]
        fila["base_metodo_b_efecto_precio_musd"] = base_b["efecto_precio_saldo_musd"]
        fila["base_metodo_b_efecto_cantidad_musd"] = base_b["efecto_cantidad_saldo_musd"]
        filas.append(fila)
    return pd.DataFrame(filas)


def armar_controles(base: dict, g1: pd.DataFrame, constantes: pd.Series, g3: pd.DataFrame, g4: pd.DataFrame, cifras: pd.DataFrame) -> pd.DataFrame:
    controles = []

    def control(nombre, ok, detalle):
        controles.append({"control": nombre, "estado": "OK" if ok else "REVISAR", "detalle": detalle})

    identidad = (g1["expo_cye_musd"] - g1["impo_cyl_musd"] - g1["saldo_cye_cyl_musd"]).abs().max()
    control("g1: saldo = CyE - CyL en todas las filas", identidad < 0.01, f"máxima diferencia {identidad:.6f}")
    mensual = base["saldo_mensual"]["saldo_cye_cyl_musd"].loc[f"{PRIMER_ANIO}":f"{base['ultimo_anio']}"]
    suma = mensual.groupby(mensual.index.year).sum()
    dif = (suma - base["saldo_anual"]["saldo_cye_cyl_musd"].reindex(suma.index)).abs().max()
    control("g1: anual oficial = suma de los meses (los USD constantes suman meses deflactados)", dif < 0.01, f"máxima diferencia {dif:.6f}")
    control(f"g1: el mes base vale lo mismo en corrientes y en constantes ({BASE_CONSTANTES})",
            abs(constantes.loc[MES_DE_CORTE] - base["saldo_mensual"].loc[MES_DE_CORTE, "saldo_cye_cyl_musd"]) < 1e-9, "factor 1 en el mes de corte")
    cuatro = g1[g1["periodo"].str.startswith("4 trimestres")].iloc[0]
    pib_4t = (base["cocientes_trim"]["pib_usd_anualizado_mecon_musd"] / 4).rolling(4).sum().loc[TRIMESTRE_DE_CORTE_BP]
    dif = abs(cuatro["saldo_pct_pib"] * pib_4t / 100 - cuatro["saldo_cye_cyl_musd"])
    control("g1: % del PIB de los 4 trimestres = saldo de esos 12 meses / PIB en dólares de los 4 trimestres", dif < 0.01,
            f"saldo implícito en el cociente de la base contra el de g1: diferencia {dif:.6f}")
    vigente = round(base["saldo_anual"].loc[2025, "saldo_cye_cyl_musd"], 3)
    control("Saldo energético 2025 vigente = 7.829,063 (prompt del Paso 3d)", vigente == 7829.063, f"base: {vigente}")
    identidad = (g3["efecto_precio_saldo_musd"] + g3["efecto_cantidad_saldo_musd"] - g3["variacion_saldo_musd"]).abs().max()
    control("g3: efecto precio + efecto cantidad = variación del saldo", identidad < TOLERANCIA_6_DECIMALES,
            f"máxima diferencia {identidad:.2e} (la base guarda 6 decimales)")
    anios = g3[g3["tipo_periodo"] == "año"].set_index("periodo")
    saldo = base["saldo_anual"]["saldo_cye_cyl_musd"]
    dif = max(abs(anios.loc[str(a), "variacion_saldo_musd"] - (saldo.loc[a] - saldo.loc[a - 1])) for a in range(PRIMER_ANIO + 1, base["ultimo_anio"] + 1))
    control("g3: variación de cada año = saldo del año - saldo del año anterior (anuales oficiales)", dif < 0.01, f"máxima diferencia {dif:.6f}")
    acum = base["pc_acumulado"]
    if int(acum["hasta_mes"].iloc[0]) == MES_DE_CORTE.month:
        g3a = g3.set_index("periodo")
        dif = max(abs(g3a.loc[acumulado(a), "efecto_precio_saldo_musd"] - acum.loc[a, "efecto_precio_saldo_musd"]) for a in (MES_DE_CORTE.year - 1, MES_DE_CORTE.year))
        control("g3: acumulados (suma de meses) = precio_cantidad_acumulado.csv de la base", dif < TOLERANCIA_6_DECIMALES,
                f"máxima diferencia {dif:.2e} (la base guarda 6 decimales)")
    dif = abs(g4.loc[TRIMESTRE_DE_CORTE_BP, "saldo_energetico_musd"] - cuatro["saldo_cye_cyl_musd"])
    control("g4: saldo energético de los 4 trimestres = fila de g1", dif < 1e-6, f"diferencia {dif:.2e}")
    brent, diario = base["brent"]["brent_usd_bbl"], base["brent_diario"]["brent_usd_bbl"]
    dif = abs(diario.loc[f"{MES_DE_CORTE:%Y-%m}"].mean() - brent.loc[MES_DE_CORTE])
    control("Brent: el mes de corte está completo en la serie diaria (promedio de los diarios = mensual de la EIA)", dif <= 0.006,
            f"diferencia {dif:.4f} USD (la EIA publica 2 decimales)")
    ultimo = base["ultimo_anio"]
    dif = abs(diario.loc[str(ultimo)].mean() - base["brent_anual"].loc[ultimo, "brent_usd_bbl"])
    control(f"Brent {ultimo}: anual de la EIA = promedio de los diarios (el método de los acumulados)", dif <= 0.006, f"diferencia {dif:.4f} USD")
    c = cifras.set_index(["cifra", "periodo"])["valor_vigente"]
    for clave, esperado, quien in ((("Cuenta corriente", "2025"), -7788.1, "Agustín, 01/12/2026"), (("Cuenta corriente", "1T 2026"), -2411.1, "Agustín, 01/12/2026"),
                                   (("Compras netas de billetes y divisas sin fines específicos, sector privado no financiero", "2025"), 32339.7, "nota-1-estructura.md")):
        valor = round(float(c.loc[clave]), 1)
        control(f"Cifra: {clave[0]} {clave[1]} = {esperado} ({quien})", valor == esperado, f"base: {valor}")
    return pd.DataFrame(controles)


def base_usada() -> pd.DataFrame:
    """Commit de la base (el último que tocó los archivos que lee la nota) y el blob de Git de cada archivo,
    para que el auditor compruebe que la nota se armó con esa base."""
    archivos = [f"datos/series/{bloque}/{archivo}" for bloque, archivo, _ in SERIES_USADAS.values()] + list(VALIDACION_USADA.values())

    def git(*argumentos):
        return subprocess.run(["git", *argumentos], cwd=RAIZ, capture_output=True, text=True, check=True).stdout.strip()

    commit = git("log", "-1", "--format=%h", "--", *archivos)
    filas = []
    for archivo in archivos:
        cambios = git("status", "--porcelain", "--", archivo)
        filas.append({"archivo": archivo, "commit_de_la_base": commit, "blob_en_ese_commit": git("rev-parse", f"{commit}:{archivo}"),
                      "cambios_sin_commitear": "sí" if cambios else "no"})
    return pd.DataFrame(filas)


# ---------------------------------------------------------------------------------------------
# 6. PNG rápidos (solo para revisar los CSV)
# ---------------------------------------------------------------------------------------------
def _ejes(ax, titulo):
    ax.set_title(titulo, loc="left", fontsize=10, color=TINTA)
    ax.grid(axis="y", color="#E6E1D8", linewidth=0.6)
    ax.set_axisbelow(True)
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    ax.axhline(0, color=TINTA, linewidth=0.8)


def graficar(g1: pd.DataFrame, g2: pd.DataFrame, g3: pd.DataFrame, g4: pd.DataFrame) -> None:
    pie = "Gráfico rápido para revisar el CSV; no es el gráfico de la nota."
    # g1: años completos y, en un panel aparte, los acumulados (no comparten eje)
    anios = g1[g1["tipo_periodo"] == "año"]
    acum = g1[g1["tipo_periodo"].str.startswith("acumulado")]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.5), gridspec_kw={"width_ratios": [5, 1]}, sharey=True)
    a1.bar(anios["periodo"], anios["saldo_cye_cyl_musd"], color=[DORADO if v >= 0 else LADRILLO for v in anios["saldo_cye_cyl_musd"]], width=0.7)
    a1.plot(anios["periodo"], anios[COLUMNA_CONSTANTES], color=AZUL, marker="o", markersize=3, linewidth=1.2, label=f"control: {BASE_CONSTANTES}")
    a1.tick_params(axis="x", rotation=90, labelsize=8)
    a1.legend(frameon=False, fontsize=8, loc="upper left")
    _ejes(a1, "g1. Saldo energético (CyE - CyL), millones de USD corrientes (barras)")
    a2.bar(acum["periodo"], acum["saldo_cye_cyl_musd"], color=GRIS, width=0.6)
    a2.tick_params(axis="x", rotation=90, labelsize=8)
    _ejes(a2, "Acumulados")
    fig.text(0.01, 0.01, pie, fontsize=7, color=GRIS)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(GRAFICOS / "g1_saldo_energetico_anual.png", dpi=110, metadata={"Software": None})
    plt.close(fig)
    # g2: petróleo y gas en paneles separados (unidades distintas: un eje por panel)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4))
    for ax, fluido, unidad in ((a1, "petroleo", "kbbl_d"), (a2, "gas", "mm3_d")):
        ax.plot(g2.index, g2[f"{fluido}_total_{unidad}"], color=TINTA, linewidth=1.3, label="total")
        ax.plot(g2.index, g2[f"{fluido}_vaca_muerta_{unidad}"], color=DORADO, linewidth=1.3, label="Vaca Muerta")
        ax.legend(frameon=False, fontsize=8, loc="upper left")
        _ejes(ax, f"g2. {'Petróleo, miles de barriles por día' if fluido == 'petroleo' else 'Gas, millones de m3 por día'}")
    fig.text(0.01, 0.01, pie, fontsize=7, color=GRIS)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(GRAFICOS / "g2_produccion_petroleo_gas.png", dpi=110, metadata={"Software": None})
    plt.close(fig)
    # g3: efecto precio y efecto cantidad por año; acumulados en panel aparte
    anios = g3[g3["tipo_periodo"] == "año"]
    acum = g3[g3["tipo_periodo"] != "año"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.5), gridspec_kw={"width_ratios": [5, 1]}, sharey=True)
    for ax, tabla in ((a1, anios), (a2, acum)):
        x = range(len(tabla))
        ax.bar([i - 0.2 for i in x], tabla["efecto_precio_saldo_musd"], width=0.4, color=AZUL, label="efecto precio")
        ax.bar([i + 0.2 for i in x], tabla["efecto_cantidad_saldo_musd"], width=0.4, color=DORADO, label="efecto cantidad")
        ax.scatter(list(x), tabla["variacion_saldo_musd"], color=TINTA, s=14, zorder=3, label="variación del saldo")
        ax.set_xticks(list(x), tabla["periodo"], rotation=90, fontsize=8)
    a1.legend(frameon=False, fontsize=8, loc="upper left")
    _ejes(a1, "g3. Variación del saldo energético contra el año anterior, millones de USD corrientes")
    _ejes(a2, "Acumulados")
    fig.text(0.01, 0.01, pie, fontsize=7, color=GRIS)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(GRAFICOS / "g3_precio_cantidad_anual.png", dpi=110, metadata={"Software": None})
    plt.close(fig)
    # g4: un solo eje (todo en millones de USD, últimos 4 trimestres)
    fig, ax = plt.subplots(figsize=(11, 4.5))
    for columna, color, nombre, estilo in (("saldo_energetico_musd", DORADO, "saldo energético (ICA)", "-"),
                                           ("viajes_musd", AZUL, "servicios: viajes", "-"),
                                           ("servicios_sin_viajes_musd", GRIS, "servicios sin viajes", "--"),
                                           ("ingreso_primario_musd", LADRILLO, "ingreso primario", "-"),
                                           ("cuenta_corriente_musd", TINTA, "cuenta corriente", "-")):
        ax.plot(g4.index, g4[columna], color=color, linewidth=1.4, linestyle=estilo, label=nombre)
    ax.legend(frameon=False, fontsize=8, loc="lower left", ncol=3)
    _ejes(ax, "g4. Últimos 4 trimestres, millones de USD (balanza de pagos del INDEC; saldo energético del ICA)")
    fig.text(0.01, 0.01, pie, fontsize=7, color=GRIS)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(GRAFICOS / "g4_saldo_energetico_vs_cuenta_corriente_4t.png", dpi=110, metadata={"Software": None})
    plt.close(fig)


# ---------------------------------------------------------------------------------------------
# 7. Escritura
# ---------------------------------------------------------------------------------------------
def _cifras_para_csv(cifras: pd.DataFrame) -> pd.DataFrame:
    """Puestos como enteros; el resto con 3 decimales (los redondeos para el texto los hace la nota)."""
    salida = cifras.copy()
    for columna in ("valor_vigente", "primera_difusion", "cifra_que_circulo"):
        salida[columna] = [
            "" if pd.isna(v) else (str(int(v)) if unidad.startswith("puesto") else f"{float(v):.3f}")
            for v, unidad in zip(salida[columna], salida["unidad"])]
    return salida


def main() -> None:
    GRAFICOS.mkdir(exist_ok=True)
    VALIDACION.mkdir(exist_ok=True)
    base = leer_base()
    constantes = deflactado(base)
    g1 = armar_g1(base, constantes)
    record = armar_control_record(g1, base)
    g2 = armar_g2(base)
    g3 = armar_g3(base)
    g4 = armar_g4(base)
    cifras = armar_cifras(base, g1, record, g2, g3, g4)
    controles = armar_controles(base, g1, constantes, g3, g4, cifras)

    g1.to_csv(GRAFICOS / "g1_saldo_energetico_anual.csv", index=False, float_format="%.3f", lineterminator="\n")
    g2.to_csv(GRAFICOS / "g2_produccion_petroleo_gas.csv", float_format="%.3f", lineterminator="\n")
    g3.to_csv(GRAFICOS / "g3_precio_cantidad_anual.csv", index=False, float_format="%.3f", lineterminator="\n")
    g4.to_csv(GRAFICOS / "g4_saldo_energetico_vs_cuenta_corriente_4t.csv", float_format="%.3f", lineterminator="\n")
    _cifras_para_csv(cifras).to_csv(CARPETA_NOTA / "cifras_para_el_texto.csv", index=False, lineterminator="\n")
    record.to_csv(VALIDACION / "control_record.csv", index=False, float_format="%.3f", lineterminator="\n")
    base["validacion"]["iaraf"].to_csv(VALIDACION / "precio_cantidad_variantes_2025.csv", index=False, float_format="%.3f", lineterminator="\n")
    ruta_indice_cantidades(base).to_csv(VALIDACION / "precio_cantidad_ruta_indice_cantidades.csv", index=False, float_format="%.3f", lineterminator="\n")
    controles.to_csv(VALIDACION / "controles_nota.csv", index=False, lineterminator="\n")
    base_usada().to_csv(VALIDACION / "base_usada.csv", index=False, lineterminator="\n")
    graficar(g1, g2, g3, g4)

    print(controles.to_string(index=False))
    if (controles["estado"] != "OK").any():
        raise SystemExit("Hay controles de la nota en REVISAR: revisar validacion/controles_nota.csv")
    print(f"\nListo: g1 a g4, cifras_para_el_texto.csv y validacion/ en {CARPETA_NOTA.relative_to(RAIZ).as_posix()}/")


if __name__ == "__main__":
    main()
