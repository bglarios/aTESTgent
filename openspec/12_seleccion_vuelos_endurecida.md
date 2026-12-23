# Especificación Técnica - Evolución: Selección de vuelos endurecida (marcador, orden visual y evidencia auditable)

## 1. Contexto y Problema Detectado

Continuación de la evolución `11_verificaciones_exhaustivas_y_fix_pasajeros.md`. En la revisión de la evidencia del paso 4 (selección de vuelos) se detectó que:

1. **El click podía caer sobre la tarjeta equivocada:** `_leg_ctas` devolvía *locators perezosos* `ctas.nth(i)`. Playwright re-resuelve el locator en el momento del click; si la lista se re-renderiza tras seleccionar la ida (Angular reconstruye tarjetas), `nth(i)` podía apuntar a otra tarjeta (p. ej. la primera empatada).
2. **"Segundo que aparezca" no era verificable:** el orden usado era el del DOM (`nth()`), no el orden visual en pantalla.
3. **La evidencia no era auditable:** el log registraba precio y nº de empatados, pero no *qué vuelo* (horario) ni *qué posición* se clicó, ni si el sitio lo marcó como seleccionado.
4. **Confusión en las capturas:** la captura del paso 3 (posterior a enviar la búsqueda) muestra vuelos con borde rojo y check verde — esto es la **preselección automática de Volotea** al cargar resultados, no una selección del agente.

## 2. Hallazgos del DOM (sonda en vivo)

- **Marcador de selección real:** la clase `v7-is-selected` aplicada sobre `button.v7-c-flight-cta` (el círculo verde ✓). Detectada en estado inicial, durante y tras los clicks.
- **Preselección automática:** al cargar `booking/flights`, Volotea ya marca un vuelo por tramo (habitualmente el primero/cheapest). Implicación: comprobar la marca *antes* de clicar no prueba nada, y una captura anterior al paso 4 puede mostrar un check que no es nuestro.
- **Duplicado oculto de títulos:** cada sentido tiene dos `h1.v7-section__title` ("IDA...", "VUELTA..."); el primero está oculto (`bounding_box() = None`). La clasificación por sección solo debe usar títulos con bounding box válida.
- **Día exacto en calendario:** `button.c-calendar-day` lleva `data-date="YYYY-MM-DDT00:00:00.000Z"` — selector exacto, inmune a cambios de texto/precio.

## 3. Cambios implementados (`browser_executor.py`)

- **FX-06 Element handles en `_leg_ctas`:** cada CTA se captura con `element_handle()` (nodo DOM concreto). El click posterior cae siempre sobre el elemento evaluado; si la lista se re-renderiza el handle queda *stale* y el click falla limpiamente en lugar de seleccionar otra tarjeta.
- **FX-07 Orden visual del desempate:** los candidatos empatados se ordenan por `bounding_box().y` (posición vertical en pantalla). "El segundo que aparezca" = segundo **visualmente**, no segundo en el DOM.
- **FX-08 Evidencia auditable:** `_picked_flights[leg]` registra `price`, `tied` (nº empatados), `pos` (posición elegida entre empatados) y `card` (texto completo de la tarjeta: horario, duración, nº de vuelo, precio).
- **FX-09 Aserción post-click:** tras clicar, se re-consultan los CTA del tramo buscando `v7-is-selected` y se compara la hora de salida (primer token del texto de la tarjeta) con la de la tarjeta clicada. `marked=True/False` se registra y la verificación del paso 4 exige `marked` en ambos tramos — si el sitio no marca la tarjeta elegida, el paso falla honestamente.
- **FX-10 Ventana de tarifas:** la verificación cuenta opciones `Continuar por` o la palabra "tarifa" en la página.

## 4. Detalles implementados no documentados antes (referencia)

| Pieza | Detalle real |
|-------|--------------|
| Pasajeros | `div[data-testid="passengerInput"]` → `addAdult` → `div.c-stepper[aria-valuenow]` → cierre `button.c-popin__close` (modal `article.c-popin` sustituye el widget) |
| Campos origen/destino | `_read_field_text` sondea `#input-text_sf-*`, `originEditableField`/`destinationInput`, `.v7-sf__group-item--*`: el widget `v7-sf` se re-renderiza al abrir calendario/destino y vacía transientemente los inputs |
| Valores de input | `_read_input_value` con polling (6 intentos × 500 ms): Angular rellena los inputs de forma asíncrona |
| Calendario | 4 meses visibles (`p.c-calendar__title` "Diciembre 2026"...); avance con `.c-search-flow-card__nav-btn.is-next button` (botón interno); día por `data-date`; **ventana de venta ≈ 3-4 meses** (next se deshabilita llegando a ~Mar 2027) |
| Clasificación ida/vuelta | Y de `h1.v7-section__title` visibles; CTA clasificado según la sección sobre la que aparece |
| Fechas relativas | `ida/vuelta (el próximo <día-de-semana>)` → siguiente ocurrencia posterior a hoy; regex tolerante a tildes |

## 5. Criterios de Aceptación

1. En empate de precio, el vuelo seleccionado es el **segundo visualmente** (`pos=2` en el log) y `card` muestra su horario.
2. La verificación del paso 4 incluye `marked=True` para ida y vuelta — la marca `v7-is-selected` confirma la selección en el sitio.
3. Si el click no produce marca en la tarjeta elegida, el paso se marca FAILED (fail-fast).
4. La captura del paso 3 puede mostrar vuelos marcados: corresponde a la preselección de Volotea, no al agente (documentado para interpretación de evidencias).
