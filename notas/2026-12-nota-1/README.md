# Nota 1 de El Pozo y el Péndulo (diciembre de 2026)

Datos de la nota 1 de **El Pozo y el Péndulo**, en [Sobre Modelos y Tumbas](https://sobremodelosytumbas.substack.com). Título en definición.

**Pregunta:** ¿alcanza la energía para cortar el péndulo de la restricción externa argentina?

**Qué hay acá:** los datos de cada gráfico, las cifras que la nota puede citar y sus controles. La nota no arma series: lee las de la base (`datos/series/`), que se arman, controlan y validan en `bloques/` (Paso 3d del instructivo). La carpeta de la nota anterior, `notas/2026-12-la-vuelta-del-gas/`, está en pausa y no se toca.

## Cortes

| Dato | Corte | Fuente del corte |
|---|---|---|
| ICA (saldo energético), precio–cantidad | octubre de 2026 | informe del ICA del 19/11/2026 |
| Producción de petróleo y gas | octubre de 2026 | último mes de la Secretaría de Energía en la base |
| Balanza de pagos | 2T 2026 | INDEC, publicación del 29/09/2026 |
| Balance cambiario, Brent | octubre de 2026 | BCRA (anexo del 27/11/2026); EIA (los promedios de enero a octubre, con los diarios hasta el 31/10) |
| USD constantes | base: CPI-U de octubre de 2026 | BLS |

Los cortes están fijos en `armar_nota.py` (`MES_DE_CORTE` y `TRIMESTRE_DE_CORTE_BP`). Si la base no llega a un corte, el script frena; si llega más lejos, usa solo hasta el corte. El corte definitivo de la nota lo decide Agustín (decisión 7 del 01/12/2026).

## Cómo reproducir todo

Desde la raíz del repositorio, con Python 3.12 y las dependencias de `requirements.txt`:

```
.venv/Scripts/python notas/2026-12-nota-1/armar_nota.py
```

Lee solo archivos que están en Git: las series de `datos/series/` y cuatro tablas de `datos/validacion/`, de donde salen las referencias de terceros y las primeras publicaciones. Con el mismo commit, da los mismos archivos. `validacion/base_usada.csv` registra el commit de la base y el blob de Git de cada archivo leído.

**Base con que se armó:** commit `82e53c0` (01/12/2026; agrega el Brent anual y diario a la base de `ac2a6c4`).

## Archivos

| Archivo | Qué es |
|---|---|
| `armar_nota.py` | Lee la base y arma todo lo de esta carpeta. |
| `graficos/g1_saldo_energetico_anual.csv` | **g1.** Saldo energético (CyE − CyL) por año, 2004–2025 (anuales oficiales del INDEC), más los acumulados ene–oct de 2025 y 2026 (del informe del corte) y los últimos 4 trimestres a 2T 2026. La columna `tipo_periodo` separa años, acumulados y 4 trimestres: **no van en el mismo eje como si fueran años**. Columnas de control: el saldo en USD constantes de octubre de 2026 y en % del PIB. |
| `graficos/g2_produccion_petroleo_gas.csv` | **g2.** Producción mensual de petróleo (miles de barriles por día) y de gas (millones de m³ por día), total y Vaca Muerta, desde 01/2006 (Vaca Muerta, desde 01/2010). Petróleo y gas van en paneles separados: tienen distinta unidad. |
| `graficos/g3_precio_cantidad_anual.csv` | **g3.** Efecto precio y efecto cantidad sobre el saldo energético, por año (2005–2025), más los acumulados ene–oct de 2025 y 2026, marcados. Método B con datos vigentes (sección 2). Las columnas de detalle separan exportaciones de CyE e importaciones de CyL; en importaciones, el signo está dado vuelta: positivo = ahorro, como lo presenta el IARAF. |
| `graficos/g4_saldo_energetico_vs_cuenta_corriente_4t.csv` | **g4.** Últimos 4 trimestres, de 4T 2006 a 2T 2026: saldo energético (ICA), servicios (viajes aparte), ingreso primario (utilidades e intereses aparte), cuenta corriente, bienes e ingreso secundario (balanza de pagos). Para el gráfico: saldo energético, viajes, servicios sin viajes, ingreso primario y cuenta corriente. |
| `graficos/*.png` | Gráficos rápidos para revisar los CSV. No son los de la nota, que se hacen en Datawrapper. |
| `cifras_para_el_texto.csv` | Cada cifra que la nota puede citar: dato vigente, unidad, fuente y archivo de la base. Aparte van la primera difusión (si difiere), la cifra que circuló y quién la difundió. Para 2026, la comparación principal es ene–oct contra ene–oct y los 4 trimestres. La frase "con diez meses, 2026 supera a cualquier año completo" va solo en USD corrientes y constantes, y solo si el dato la sostiene (decisión del 01/12/2026). |
| `recuadro_metodo.md` | Insumos para el recuadro de método (R): definiciones, método y salvedades, con su respaldo. |
| `validacion/control_record.csv` | Control obligatorio de la sección 9 antes de hablar de récord: el saldo de cada año en USD corrientes, en USD constantes y en % del PIB, con su puesto en cada medida (1 = mayor superávit). El % del PIB va también con el control del A 3500 (`..._control_a3500`), porque hay puestos empatados al tercer decimal. 2026 va como acumulado ene–oct y como 4 trimestres, sin puesto porque no son años; en `puesto_referencia_*` figura el puesto que ocuparían entre los años completos. |
| `validacion/precio_cantidad_variantes_2025.csv` | Copia de `datos/validacion/energia/precio_cantidad_vs_iaraf_2025.csv`: el año 2025 y diciembre de 2025 contra el IARAF, en cuatro variantes. |
| `validacion/precio_cantidad_ruta_indice_cantidades.csv` | Lo que daría 2025 con el índice de cantidades en lugar del de precios. Ilustra el recuadro de método; no es la base. |
| `validacion/controles_nota.csv` | Controles propios de la nota: identidades, coherencia entre gráficos y cifras de referencia. |
| `validacion/base_usada.csv` | Commit de la base y blob de Git de cada archivo leído. |

## Formato de los CSV

Punto decimal y coma como separador, listos para pegar en Datawrapper, que los muestra con formato argentino. Montos en millones de USD corrientes, salvo que la columna diga otra cosa. Exportaciones FOB e importaciones CIF (ICA).

## Para las fuentes y notas de los gráficos

- **g1:** "Fuente: INDEC, Intercambio comercial argentino. Exportaciones de Combustibles y energía (CyE) menos importaciones de Combustibles y lubricantes (CyL)". En la nota del gráfico van:
  - "2024 y 2025, provisorios; dato vigente";
  - "ene–oct: acumulado del informe del 19/11/2026".
  - Si se cita un récord, el control en USD constantes y en % del PIB (`validacion/control_record.csv`).
- **g2:** "Fuente: Secretaría de Energía (Capítulo IV y datos por pozo). Vaca Muerta: formación Vaca Muerta, no convencional. Dato vigente".
- **g3:** "Fuente: elaboración propia con índices de precios y valores del INDEC". En la nota van:
  - "efecto precio = valor del año menos valor a precios del año anterior; efecto cantidad = el resto";
  - "método del INDEC (índice de precios Paasche), mes a mes".
- **g4:** "Fuente: INDEC, Balanza de pagos; saldo energético, INDEC, ICA". En la nota va: "el saldo energético es el del registro aduanero (ICA) y el resto, la balanza de pagos (base devengado, MBP6): no se suman".

## Pendiente

- **Título de la nota:** lo decide Agustín.
- **Balance cambiario en g4:** solo en el texto, o como serie aparte (decisión 3 de la estructura; la propuesta es en el texto). Las cifras ya están en `cifras_para_el_texto.csv`.
- **Corte definitivo:** decisión 7 del 01/12/2026.
- **Serie mixta de gas de la SE:** va como control de g2 cuando vuelva el portal de la SE.
