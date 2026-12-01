# Insumos para el recuadro de método (R)

Son los hechos que el recuadro de método de la nota puede usar, cada uno con su respaldo. No es el texto de la nota. Los números salen de los archivos que se citan; si la base cambia, mandan esos archivos.

## 1. Qué es el saldo energético
- **Definición:** exportaciones de **Combustibles y energía (CyE)** menos importaciones de **Combustibles y lubricantes (CyL)**, del Intercambio comercial argentino (ICA) del INDEC.
  - Es la definición que usan la Secretaría de Energía, el IARAF, Economía & Energía y la prensa (criterios, sección 1).
  - El capítulo 27 de la NCM queda solo como control (`datos/series/sector_externo/ica_anual.csv`, columna `saldo_cap27_musd`).
- **Dato vigente:** se usa el dato vigente del INDEC. La cifra que circuló, cuando difiere, figura en `cifras_para_el_texto.csv`. Por ejemplo, el saldo de 2025 es hoy 7.829,1 y se publicó primero como 7.815,1.

## 2. Tres medidas que no se suman
| Medida | Qué registra | Dónde se usa en la nota |
|---|---|---|
| ICA (INDEC) | El comercio de bienes según el registro aduanero: exportaciones FOB e importaciones CIF | Saldo energético (g1, g3 y la línea energética de g4) |
| Balanza de pagos (INDEC, MBP6) | Todas las transacciones con el exterior, en base devengado: bienes, servicios, rentas y transferencias | Cuenta corriente y sus componentes (g4) |
| Balance cambiario (BCRA) | Lo que pasa por el mercado de cambios, cuando se cobra o se paga (base caja) | Compras netas de billetes y divisas; cuenta corriente cambiaria (en el texto) |

Las tres miden cosas distintas y **nunca se suman ni se empalman** (criterios, secciones 1 y 22).

## 3. Precio contra cantidad
- **Método** (criterios, sección 2, método B):
  - **Cálculo mes a mes:** cada mes se compara con el mismo mes del año anterior, con el índice de precios del INDEC (tipo Paasche):
    - efecto precio = V(t) − V(t)/p;
    - efecto cantidad = V(t)/p − V(t−12);
    - donde p = índice de precios de t / índice de precios de t−12.
  - **Agregación:** los años y los acumulados suman los meses. Sobre el saldo, los efectos de CyE y de CyL se restan, y la suma de los dos efectos es exactamente la variación del saldo.
  - **Fuente del método:** es la fórmula del INDEC para el saldo "a precios del año anterior".
- **Por qué se usa el índice de precios y la cantidad queda implícita:** es lo que hace la metodología oficial. Además, **los índices mensuales del INDEC por rubro no cumplen valor = precio × cantidad**. Fuente: `datos/validacion/sector_externo/indices_comercio_controles.csv`.
  - **CyE:** diferencia de hasta 6,5%, con 203 de 274 meses por encima de 0,1%.
  - **CyL:** diferencia de hasta 16,7%, con 240 de 274 meses por encima de 0,1%.
  - **En la serie trimestral,** CyL sí la cumple y CyE difiere hasta 0,18%.
  - **Qué cambiaría:** con el índice de cantidades en lugar del de precios, 2025 daría precio −730 y cantidad +2.829, en lugar de −884 y +2.983 (`validacion/precio_cantidad_ruta_indice_cantidades.csv`).
- **Revisiones:** el INDEC revisa mucho los índices mensuales. La variación de un mes llegó a cambiar 38,8 puntos porcentuales entre publicaciones (mismo archivo de controles).
- **Contraste con el IARAF** (`validacion/precio_cantidad_variantes_2025.csv`):
  - **Diciembre de 2025:** cierra con la primera publicación: −122,6 y +135,7, contra −119 y +132 del IARAF.
  - **El año 2025:** no cierra. El IARAF publicó −628 y +2.713; nuestras variantes dan:
    - **efecto precio:** entre −730 y −884. El −730 sale de la ruta del índice de cantidades (`validacion/precio_cantidad_ruta_indice_cantidades.csv`); las otras cuatro variantes dan entre −785 y −884;
    - **efecto cantidad:** entre +2.754 y +2.983.
  - **Por qué no se puede reconstruir:** el informe del IARAF no está publicado.
  - **Lo que coincide:** todas las variantes leen lo mismo: en 2025 el saldo mejoró por volumen, con los precios en contra.

## 4. Dólares constantes y % del PIB (control de los récords)
- **USD constantes** (criterios, sección 9):
  - **Deflactor:** CPI-U de EE.UU., sin desestacionalizar (BLS, `CUUR0000SA0`), con base en octubre de 2026, el mes de corte.
  - **Cálculo:** se deflacta cada mes y después se suman los meses.
  - **Octubre de 2025:** el BLS no lo publicó por el cierre del gobierno federal. Se completó con la media geométrica de septiembre y noviembre de 2025 (excepción aprobada el 01/12/2026, `datos/registros/excepciones.csv`).
- **% del PIB** (criterios, sección 22):
  - **PIB en dólares:** el del Ministerio de Economía; en los años, al tipo de cambio promedio del año. El trimestral viene anualizado: se verificó contra el PIB del INDEC.
  - **2026:** no se calcula el año completo. Va el cociente de los últimos 4 trimestres publicados (a 2T 2026).
  - **Control:** el PIB del INDEC convertido trimestre por trimestre con el A 3500. La diferencia es de hasta 0,03 puntos del PIB en la cuenta corriente trimestral.
  - **Salvedad:** en los años de cepo, el PIB en dólares al tipo de cambio oficial queda sobrevaluado y el cociente, subestimado.
- **Qué muestra el control:** el lugar de cada año en cada medida está en `validacion/control_record.csv`.
- **Puestos empatados en % del PIB:** dos puestos están empatados al tercer decimal y dependen del tipo de cambio con que se pasa el PIB a dólares (`validacion/control_record.csv`, columnas con y sin `_control_a3500`).
  - **2025:** 1,146% contra 1,145% de 2009, con el PIB del Ministerio: queda quinto. Con el control del A 3500, 1,142% contra 1,146%: queda sexto.
  - **4 trimestres a 2T 2026:** 1,427% contra 1,426% de 2007. Queda cuarto con las dos conversiones, pero por 0,001 a 0,002 puntos del PIB.
  - **Consecuencia:** en % del PIB, el puesto exacto de esos dos períodos no se afirma.

## 4 bis. Brent
- **Promedio anual:** el oficial de la EIA (RBRTEa).
- **Promedios de enero a octubre:** se calculan con los precios diarios de la EIA (RBRTEd). Es el mismo método que el del anual: entre 2016 y 2025, el anual de la EIA coincide con el promedio de sus diarios (diferencia máxima 0,005 USD, `datos/validacion/energia/brent_anual_vs_diario_y_meses.csv`).
- **Control:** el promedio simple de los meses.
- **Salvedad para series largas:** antes de 2015, el anual de la EIA no siempre coincide con el promedio de su archivo diario, que tiene huecos en 1993–2007.

## 5. Producción
- **Fuente:** la serie oficial agregada de la Secretaría de Energía (Capítulo IV), con el dato vigente.
- **Vaca Muerta:** formación Vaca Muerta, recurso no convencional, armada con los datos por pozo (criterios, sección 3).
- **Unidades:** petróleo en miles de barriles por día; gas en millones de m³ por día.
- **Salvedad del gas:** el total de la base difiere de los comunicados de la SE (−0,42% en 07/2026 y −0,51% en 09/2026; Paso 3d-1). La serie que difunde la SE se carga como control cuando vuelva su portal de datos.

## 6. Balance cambiario
- **Nombre de la serie:** "compras netas de billetes y divisas sin fines específicos", el del BCRA, con signo positivo para las compras netas.
- **Qué es:** es lo que los analistas llaman formación de activos externos. El BCRA aclara que no todo incrementa la posición de activos externos: una parte queda depositada en bancos locales.

## 7. Código y datos
Todo es reproducible desde el repositorio público [La Base de Babel](https://github.com/agustinvisceglie/la-base-de-babel). Esta carpeta se rearma con `armar_nota.py`.
