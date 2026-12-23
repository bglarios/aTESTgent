# Especificación Técnica - Evolución: Paso 6 (desglose de precio) y emparejamiento de verificaciones por keywords

## 1. Contexto y Problema Detectado

El caso **TC03** (id Testmo `5650`) extiende el flujo de TC02 con un **sexto paso**:

> *"Se pulsa sobre el botón que contiene el precio"*
> - El precio se corresponde con la suma de los precios de los vuelos de ida y vuelta
> - Las siguientes características son las indicadas en los pasos anteriores: Origen, Destino, Fecha de ida, Fecha de vuelta, Número de pasajeros

Problemas detectados antes de ejecutar:

1. **Sin paso 6, la lógica era incorrecta:** el `else` del despacho ejecutaba siempre la lógica de tarifas (paso 5) para cualquier `step_number >= 5`, con lo que el paso 6 se habría ejecutado mal.
2. **Emparejamiento posicional frágil:** TC03 tiene `expected_result` con distinto número de líneas por paso (paso 3 y 4 con 1 línea; paso 6 con 7 líneas incluyendo `- Origen`, `- Destino`…). El emparejamiento 1:1 por orden desalineaba las verificaciones con su aserción.

## 2. Hallazgos del DOM (sondas en vivo)

- **Botón de precio:** `button.v7-totalizer:visible` (header, texto `TOTAL 213,78€`). Existen varias instancias ocultas — hay que filtrar `:visible`.
- **Popin de desglose:** `.v7-summary` ("CARRITO DE LA COMPRA") — se abre con el click real. Estructura:
  ```
  Reserva con 2 Vuelos · 28 dic - 29 dic · 2 pasajeros
  Vuelo ida    <fecha> <horas> x N pasajeros  <importe>€
  Vuelo vuelta <fecha> <horas> x N pasajeros  <importe>€
  COMPLEMENTOS ...
  SUBTOTAL <subtotal>€
  Ahorros con Megavolotea Plus -<dto>€
  Gastos de gestión <fee>€
  TOTAL <total>€
  ```
- **Invariante real:** `ida + vuelta = SUBTOTAL` y `SUBTOTAL + ahorros + gastos = TOTAL`. El TOTAL **no** es la suma directa de vuelos cuando hay descuentos/tasas — la verificación comprueba la aritmética completa del desglose.
- Las características del paso (origen/destino "De X a Y", fechas "DD dic - DD dic", "N pasajeros") aparecen en el header de página y en el propio panel.

## 3. Cambios implementados (`browser_executor.py`)

- **FX-12 Checks con keywords:** las comprobaciones pasan a ser tripletas `(ok, detalle, keywords)`. `_build_verifications` empareja cada línea del `expected_result` con el check libre de mayor puntuación por keywords; si ninguna coincide, fallback al primer check libre por orden. Las líneas `- Origen`/`- Destino`/`- Fecha de ida`… del paso 6 se emparejan con su aserción específica.
- **FX-13 `_search_ctx`:** los datos introducidos en pasos 2-3 (pasajeros, origen, destino, fechas) se guardan para verificaciones cruzadas en pasos posteriores; se limpia en `reset()` (aislamiento por caso).
- **FX-14 Paso 6 — desglose de precio:** click en `button.v7-totalizer:visible` → `.v7-summary`. Verificación de precio: `ida + vuelta == SUBTOTAL` y `SUBTOTAL + ahorros + gastos == TOTAL` (tolerancia 0,05€). Verificación de características: origen, destino, fecha ida (`DD dic`/`DD <mes>`), fecha vuelta y `N pasajeros` presentes en página/panel — una aserción por línea `- X` del expected.
- **FX-15 `else` explícito:** los pasos `n > 6` (o sin lógica implementada) ya no ejecutan la lógica de tarifas: se registran como FAILED "sin aserción implementada" y el caso se detiene (fail-fast), evitando ejecuciones incorrectas silenciosas.

## 4. Resultado E2E (TC03, run TESTMO-RUN-20261223150307)

PASSED — 6/6 pasos, 13/13 verificaciones:
- Paso 6: `ida 139,98 + vuelta 99,98 = SUBTOTAL 239,96 − 32 ahorros + 5,82 gastos = TOTAL 213,78` ✓; características todas presentes ✓.
- Emparejamiento por keywords correcto en pasos 3-4 (1 línea) y 6 (7 líneas).

## 5. Criterios de Aceptación

1. El paso 6 abre el desglose y verifica la aritmética completa (subtotal + ajustes = total).
2. Cada línea `- X` de características se verifica contra los datos introducidos en pasos 2-3.
3. El emparejamiento por keywords funciona con `expected_result` de cualquier cardinalidad sin desalinear (válido también para TC02).
4. Un paso sin lógica implementada falla explícitamente en vez de ejecutar código equivocado.
