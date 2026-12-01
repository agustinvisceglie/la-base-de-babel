"""
PIB nominal para los cocientes en % del PIB: la regla de la sección 24.2 de los criterios (función común).

Qué hace (criterios, sección 24.2; decisión 4 del 01/12/2026):
    - Trimestres publicados: el dato del INDEC (pesos corrientes; los trimestres vienen anualizados).
    - Trimestre transcurrido sin dato (el EMAE tiene los tres meses): mismo trimestre del año anterior
      x (1 + variación interanual real del EMAE) x (1 + variación interanual del IPC). Las dos
      variaciones son las del promedio del trimestre (EMAE original e IPC nacional, nivel general).
    - Trimestre futuro del año (el EMAE no tiene los tres meses): el crecimiento real se despeja para que
      el promedio anual del año dé la mediana del REM ("var. % prom. anual"); si hay más de un trimestre
      futuro en el año, todos llevan la misma variación interanual real. La inflación sale de encadenar
      sobre el IPC las medianas mensuales del REM para los meses sin dato.
    - PIB anual = promedio de sus cuatro trimestres anualizados; PIB de los últimos 12 meses = promedio de
      los últimos cuatro trimestres (decisión 4.a: es lo mismo que sumar los trimestres sin anualizar).
    - Cada trimestre lleva en `fuente` "INDEC" o "estimado: ..." con el método; el valor anual y el de 12
      meses llevan la marca si algún trimestre es estimado. El método de armado es propio (salvedad de
      la sección 24.2): toda nota o gráfico que use un valor estimado tiene que declarar el monto y la marca.

Fuentes: las series de la base que le pasa el armador (bloques/actividad/pib_nominal.py).
Genera: nada (devuelve tablas).
"""

from __future__ import annotations

import pandas as pd

TRANSCURRIDO = "estimado: trimestre transcurrido sin dato (mismo trimestre del año anterior x EMAE x IPC, §24.2)"
FUTURO = "estimado: trimestre futuro (crecimiento real despejado del promedio anual del REM; inflación: IPC y medianas mensuales del REM, §24.2)"


def ipc_extendido(ipc: pd.Series, rem_ipc: pd.Series, hasta: pd.Timestamp) -> tuple[pd.Series, list]:
    """IPC mensual hasta `hasta`: los meses sin dato se completan encadenando las medianas mensuales del REM."""
    serie, completados = ipc.copy(), []
    mes = ipc.index.max()
    while mes < hasta:
        mes = mes + pd.DateOffset(months=1)
        if mes not in rem_ipc.index or pd.isna(rem_ipc[mes]):
            raise ValueError(f"No hay mediana del REM para la inflación de {mes:%m/%Y}")
        serie[mes] = serie[mes - pd.DateOffset(months=1)] * (1 + rem_ipc[mes] / 100)
        completados.append(mes)
    return serie.sort_index(), completados


def _promedio_trimestral(mensual: pd.Series, trimestre: pd.Timestamp) -> float | None:
    meses = pd.date_range(trimestre, periods=3, freq="MS")
    valores = mensual.reindex(meses)
    return None if valores.isna().any() else float(valores.mean())


def estimar(pib: pd.DataFrame, emae: pd.Series, ipc: pd.Series, rem_pib: pd.Series, rem_ipc: pd.Series,
            hasta: pd.Timestamp) -> pd.DataFrame:
    """PIB trimestral nominal (y real) hasta el trimestre que empieza en `hasta`, con la regla de la sección 24.2.

    `pib`: columnas pib_corrientes y pib_constantes (anualizados, índice = primer día del trimestre).
    Devuelve una tabla con pib_corrientes, pib_constantes, var_real_ia_pct, var_ipc_ia_pct y fuente."""
    tabla = pib[["pib_corrientes", "pib_constantes"]].copy()
    tabla["fuente"] = "INDEC"
    tabla["var_real_ia_pct"] = None
    tabla["var_ipc_ia_pct"] = None
    trimestres = pd.date_range(tabla.index.max() + pd.DateOffset(months=3), hasta, freq="QS")
    if len(trimestres) == 0:
        return tabla
    precios, _ = ipc_extendido(ipc, rem_ipc, trimestres[-1] + pd.DateOffset(months=2))

    def inflacion(trimestre):
        actual, anterior = _promedio_trimestral(precios, trimestre), _promedio_trimestral(precios, trimestre - pd.DateOffset(years=1))
        return actual / anterior - 1

    futuros = []
    for trimestre in trimestres:  # primero los transcurridos (el EMAE tiene los tres meses)
        emae_actual = _promedio_trimestral(emae, trimestre)
        if emae_actual is None:
            futuros.append(trimestre)
            continue
        real = emae_actual / _promedio_trimestral(emae, trimestre - pd.DateOffset(years=1)) - 1
        tabla.loc[trimestre] = _fila(tabla, trimestre, real, inflacion(trimestre), TRANSCURRIDO)
    for anio in sorted({t.year for t in futuros}):  # después los futuros, año por año
        del_anio = [t for t in futuros if t.year == anio]
        if anio not in rem_pib.index:
            raise ValueError(f"No hay mediana del REM para el crecimiento del PIB de {anio}")
        anterior = tabla.loc[str(anio - 1), "pib_constantes"]
        if len(anterior) != 4:
            raise ValueError(f"Faltan trimestres de {anio - 1} para despejar el crecimiento de {anio}")
        objetivo = anterior.sum() * (1 + rem_pib[anio] / 100)
        conocidos = tabla.loc[[t for t in pd.date_range(f"{anio}-01-01", periods=4, freq="QS") if t not in del_anio], "pib_constantes"]
        base = sum(tabla.loc[t - pd.DateOffset(years=1), "pib_constantes"] for t in del_anio)
        real = (objetivo - conocidos.sum()) / base - 1
        for trimestre in del_anio:
            tabla.loc[trimestre] = _fila(tabla, trimestre, real, inflacion(trimestre), FUTURO)
    numericas = ["pib_corrientes", "pib_constantes", "var_real_ia_pct", "var_ipc_ia_pct"]
    tabla[numericas] = tabla[numericas].astype(float)
    return tabla.sort_index()


def _fila(tabla: pd.DataFrame, trimestre: pd.Timestamp, real: float, inflacion: float, fuente: str) -> list:
    anterior = tabla.loc[trimestre - pd.DateOffset(years=1)]
    return [anterior["pib_corrientes"] * (1 + real) * (1 + inflacion), anterior["pib_constantes"] * (1 + real),
            fuente, real * 100, inflacion * 100]


def anual_y_doce_meses(trimestral: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """PIB anual (promedio de los 4 trimestres del año) y de los últimos 12 meses (promedio de los últimos
    4 trimestres), con la marca de estimado si algún trimestre lo es."""
    estimado = trimestral["fuente"] != "INDEC"
    completos = trimestral.groupby(trimestral.index.year).filter(lambda g: len(g) == 4)
    anual = completos.groupby(completos.index.year).agg(pib_corrientes=("pib_corrientes", "mean"))
    anual["fuente"] = [("estimado: incluye " + ", ".join(f"{t.year}T{(t.month + 2) // 3}" for t in completos.loc[str(a)][estimado.loc[str(a)]].index))
                       if estimado.loc[str(a)].any() else "INDEC" for a in anual.index]
    anual.index.name = "anio"
    doce = trimestral["pib_corrientes"].rolling(4).mean().dropna().to_frame()
    doce["fuente"] = ["estimado: incluye trimestres estimados" if estimado.loc[:t].iloc[-4:].any() else "INDEC" for t in doce.index]
    return anual, doce
