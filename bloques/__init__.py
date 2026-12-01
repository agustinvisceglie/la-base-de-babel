"""
Armadores, uno o más por bloque (bloques/<bloque>/<armador>.py). Aplican los criterios validados
(criterios-metodologicos.md), arman las series y corren los controles. No bajan nada ni leen crudos
directamente: usan los lectores.

Cada armador declara SERIES, y opcionalmente AUXILIARES, DEPENDE_DE y FORMATO, y una función armar()
(el detalle está en comun/catalogo.py). actualizar.py los encuentra, los corre en orden y escribe sus
series en datos/series/<bloque>/ solo si ningún control bloqueante falla sin excepción aprobada.
Hoy (Paso 3d): sector_externo/ (comercio_exterior, indices_comercio, balanza_pagos, balance_cambiario,
tipo_cambio, cocientes_pib), energia/ (produccion, produccion_gas_mixta, balanza_energetica, precio_cantidad,
precios_internacionales), precios/ (ipc, cpi_eeuu), actividad/ (pib, pib_nominal) y expectativas/ (rem).
"""
