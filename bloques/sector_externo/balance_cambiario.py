"""
Bloque 1, sector externo: balance cambiario del BCRA (base caja, mercado de cambios).

Qué hace (Paso 3d; criterios, sección 22; decisión 5 del 01/12/2026):
    - Serie mensual desde 01/2003, en millones de USD:
        * cuenta corriente cambiaria (bal001) y sus componentes (bienes bal002, servicios bal005,
          ingreso primario bal008, ingreso secundario bal019), con el signo del BCRA (ingresos de
          divisas positivos);
        * compras netas de billetes y divisas sin fines específicos del sector privado no financiero
          (el BCRA: "Compra-venta de billetes y transferencia de divisas sin fines específicos del
          sector privado no financiero", bal040), con signo positivo cuando hay compras netas (= -bal040;
          aprobado el 01/12/2026 al auditar el 3d-2, con el signo explícito en el nombre de la columna:
          ..._positivo_compras_musd);
        * lo mismo para personas humanas (desde 01/2007, hoja larga "Datos Mercado de Cambios").
      Nota de la serie (decisión 5): "es lo que los analistas llaman formación de activos externos; el
      BCRA aclara que no todo incrementa la posición de activos externos".
    - Rótulo fijo "base caja, mercado de cambios": registra los cobros y pagos cuando pasan por el
      mercado de cambios. Nunca se suma ni se empalma con la balanza de pagos (sección 1).
    - Controles: meses sin faltantes; cuenta corriente = suma de sus componentes; bal040 = bal041 - bal042;
      cuenta corriente + cuenta capital + cuenta financiera + concepto no informado por el cliente (bal049)
      = variación de reservas por transacciones; suma de los meses = total anual publicado en la misma hoja.
    - Validación: el total de 2025 de compras netas del sector privado no financiero contra el que
      publica el propio anexo y contra el que difunde CEPA (32.340, referencia de terceros).

Fuente: BCRA, anexo estadístico del mercado de cambios y balance cambiario,
    https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/informes/anexo-estadistico-mercado-cambios-balance-cambiario.xlsx
    (reutilización con fines informativos, educativos o académicos, citando al BCRA).
Genera (lo escribe actualizar.py): datos/series/sector_externo/balance_cambiario_{mensual,anual}.csv y
    datos/validacion/sector_externo/balance_cambiario_*.csv.
"""

from __future__ import annotations

import pandas as pd

from lectores import bcra

CONCEPTO_BILLETES = "03- Compra-venta de billetes y transferencia de divisas sin fines específicos"
REFERENCIA_CEPA_2025 = 32340.0  # CEPA, formación de activos externos 2025 (criterios, sección 22); referencia de terceros
NOTA_FAE = ("es lo que los analistas llaman formación de activos externos; el BCRA aclara que no todo incrementa "
            "la posición de activos externos")
COLUMNAS = {
    "cuenta_corriente_cambiaria_musd": ("Cuenta corriente cambiaria", "bal001", 1),
    "cc_cambiaria_bienes_musd": ("Cuenta corriente cambiaria: bienes", "bal002", 1),
    "cc_cambiaria_servicios_musd": ("Cuenta corriente cambiaria: servicios", "bal005", 1),
    "cc_cambiaria_ingreso_primario_musd": ("Cuenta corriente cambiaria: ingreso primario", "bal008", 1),
    "cc_cambiaria_ingreso_secundario_musd": ("Cuenta corriente cambiaria: ingreso secundario", "bal019", 1),
    "compras_netas_billetes_divisas_spnf_positivo_compras_musd": ("Compras netas de billetes y divisas sin fines específicos, sector privado no financiero (positivo = compras netas)", "bal040", -1),
}
_COMUN = {"unidad": "millones de USD (base caja, mercado de cambios)", "tipo": "saldo", "precios": "corrientes",
          "ajuste_estacional": "original", "uso": "base", "organismo": "BCRA", "rotulo": "oficial",
          "fuente_url": "https://www.bcra.gob.ar/estadisticas-estandarizadas-sobre-la-evolucion-del-mercado-de-cambios/",
          "lector": "lectores/bcra.py", "estimados": "no",
          "tiene_revisiones": "sí: el BCRA aclara que la información es provisoria", "discontinuada": "no", "con_reservas": "no",
          "informe_validacion": "datos/validacion/sector_externo/balance_cambiario_validacion.csv"}
_CRITERIO = "§22 Balance cambiario del BCRA, base caja, mercado de cambios; nunca se suma ni se empalma con la balanza de pagos"
SERIES = []
for _archivo, _frecuencia in (("balance_cambiario_mensual.csv", "mensual"), ("balance_cambiario_anual.csv", "anual")):
    for _columna, (_nombre, _codigo, _signo) in COLUMNAS.items():
        compras = _codigo == "bal040"
        SERIES.append({"archivo": _archivo, "columna": _columna, "frecuencia": _frecuencia, "nombre": _nombre,
                       "fuente_id": f"anexo del balance cambiario, hoja Balance Cambiario, columna {_codigo}" + (" con el signo invertido" if _signo < 0 else ""),
                       "criterio": _CRITERIO + (f". Positivo = compras netas; {NOTA_FAE}" if compras else ". Signo del BCRA: ingresos de divisas positivos"),
                       **_COMUN})
    SERIES.append({"archivo": _archivo, "columna": "compras_netas_billetes_divisas_personas_humanas_positivo_compras_musd", "frecuencia": _frecuencia,
                   "nombre": "Compras netas de billetes y divisas sin fines específicos, personas humanas (positivo = compras netas)",
                   "fuente_id": f"anexo del balance cambiario, hoja Datos Mercado de Cambios, sector Personas Humanas, concepto {CONCEPTO_BILLETES} (desde 2007)",
                   "criterio": _CRITERIO + f". Positivo = compras netas; {NOTA_FAE}", **_COMUN})
FORMATO = {"balance_cambiario_mensual.csv": "%.6f", "balance_cambiario_anual.csv": "%.6f"}


def armar() -> dict:
    ruta, registro = bcra.descargar(bcra.URL_ANEXO_CAMBIARIO)
    leido = bcra.leer_balance_cambiario(ruta)
    hoja, anual_publicado = leido["mensual"], leido["anual"]
    mensual = pd.DataFrame({col: signo * hoja[codigo] for col, (_, codigo, signo) in COLUMNAS.items()})
    personas = bcra.leer_mercado_cambios_por_sector(ruta, "Personas Humanas", CONCEPTO_BILLETES)
    mensual["compras_netas_billetes_divisas_personas_humanas_positivo_compras_musd"] = -personas["neto"] / 1e6
    mensual.index.name = "fecha"

    completos = mensual.groupby(mensual.index.year).filter(lambda g: len(g) == 12)
    anual = completos.groupby(completos.index.year).sum(min_count=1)
    anual.index.name = "anio"

    controles = []
    esperado = pd.date_range(mensual.index.min(), mensual.index.max(), freq="MS")
    controles.append({"control": "Meses sin faltantes ni repetidos", "estado": "OK" if esperado.equals(mensual.index) else "REVISAR",
                      "detalle": f"{mensual.index.min():%m/%Y} a {mensual.index.max():%m/%Y}, {len(mensual)} meses"})
    suma = (hoja["bal002"] + hoja["bal005"] + hoja["bal008"] + hoja["bal019"] - hoja["bal001"]).abs().max()
    controles.append({"control": "Cuenta corriente cambiaria = bienes + servicios + ingreso primario + ingreso secundario",
                      "estado": "OK" if suma < 0.01 else "REVISAR", "detalle": f"máxima diferencia {suma:.6f}"})
    neto = (hoja["bal041"] - hoja["bal042"] - hoja["bal040"]).abs().max()
    controles.append({"control": "Billetes y divisas del SPNF: neto (bal040) = ingresos (bal041) - egresos (bal042)",
                      "estado": "OK" if neto < 0.01 else "REVISAR", "detalle": f"máxima diferencia {neto:.6f}"})
    # El "concepto no informado por el cliente" (bal049) va aparte de la cuenta financiera (tiene valores en 2017-2019).
    reservas = (hoja["bal001"] + hoja["bal023"] + hoja["bal024"] + hoja["bal049"].fillna(0) - hoja["bal050"]).abs().max()
    controles.append({"control": "Cuenta corriente + cuenta capital + cuenta financiera + concepto no informado = variación de reservas por transacciones",
                      "estado": "OK" if reservas < 0.5 else "REVISAR", "detalle": f"máxima diferencia {reservas:.4f} millones de USD"})
    comparables = anual.index.intersection(anual_publicado.index)
    dif_anual = max((anual.loc[comparables, col] - signo * anual_publicado.loc[comparables, codigo]).abs().max()
                    for col, (_, codigo, signo) in COLUMNAS.items())
    controles.append({"control": "Suma de los 12 meses = total anual publicado en la misma hoja", "estado": "OK" if dif_anual < 0.01 else "REVISAR",
                      "detalle": f"{len(comparables)} años; máxima diferencia {dif_anual:.6f}"})
    total_ph = personas.loc["2007":].shape[0]
    controles.append({"control": "Personas humanas: hay dato todos los meses desde 01/2007", "estado": "OK" if total_ph == len(mensual.loc["2007":]) else "REVISAR",
                      "detalle": f"{total_ph} meses"})

    validacion = pd.DataFrame([
        {"serie": "compras_netas_billetes_divisas_spnf_positivo_compras_musd", "periodo": "2025", "base": anual.loc[2025, "compras_netas_billetes_divisas_spnf_positivo_compras_musd"],
         "referencia": -anual_publicado.loc[2025, "bal040"], "fuente_referencia": "BCRA, mismo anexo, fila Totales anuales, columna bal040 (signo invertido)"},
        {"serie": "compras_netas_billetes_divisas_spnf_positivo_compras_musd", "periodo": "2025", "base": anual.loc[2025, "compras_netas_billetes_divisas_spnf_positivo_compras_musd"],
         "referencia": REFERENCIA_CEPA_2025, "fuente_referencia": "CEPA, formación de activos externos 2025 (citado en criterios, sección 22; tercero)"},
        {"serie": "cuenta_corriente_cambiaria_musd", "periodo": "2025", "base": anual.loc[2025, "cuenta_corriente_cambiaria_musd"],
         "referencia": anual_publicado.loc[2025, "bal001"], "fuente_referencia": "BCRA, mismo anexo, fila Totales anuales, columna bal001"},
    ])
    validacion["diferencia"] = validacion["base"] - validacion["referencia"]
    dif_cepa = abs(validacion.loc[1, "diferencia"])
    controles.append({"control": "Compras netas del SPNF 2025 contra CEPA (32.340)", "estado": "OK" if dif_cepa <= 1 else "DIFERENCIAS",
                      "detalle": f"base {validacion.loc[1, 'base']:.1f}; diferencia {validacion.loc[1, 'diferencia']:+.1f} (CEPA redondea a millones)"})
    return {
        "series": {"balance_cambiario_mensual.csv": mensual, "balance_cambiario_anual.csv": anual},
        "controles": pd.DataFrame(controles),
        "validacion": {"balance_cambiario_validacion.csv": (validacion, {"index": False, "float_format": "%.3f"})},
        "registros": [registro],
    }
