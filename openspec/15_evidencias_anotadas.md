# Especificación Técnica - Evolución: Evidencias anotadas (recuadro del elemento verificado)

## 1. Contexto y Objetivo

Las capturas de evidencia por paso mostraban la página completa sin indicar **qué elemento demuestra** el resultado esperado. Objetivo del usuario: recuadrar en rojo el/los elemento(s) que evidencian cada verificación (ej.: si el expected es "aparece el campo Fecha", el pantallazo muestra el campo fecha recuadrado en rojo).

**Granularidad elegida:** **una imagen por paso** con todos los elementos recuadrados y etiquetados `V1`, `V2`… (índice de la línea del `expected_result`, alineado con la tabla de verificaciones).

## 2. Diseño

### 2.1 Elementos a resaltar por comprobación
Las `checks` pasan a ser cuádruplas `(ok, detalle, keywords, elementos)` donde `elementos` son `ElementHandle`s del DOM capturados al evaluar la comprobación (helper `_els(locators…)` — solo elementos visibles, nunca lanza).

### 2.2 Coordenadas de documento
El pantallazo es `full_page` pero `bounding_box()` es relativo al viewport. Se resuelven con `getBoundingClientRect() + window.scrollX/Y` (helper `_doc_box`) → coordenadas absolutas del documento = coordenadas de la imagen.

### 2.3 Anotación (PIL)
`_annotate(png, items)` dibuja con `ImageDraw`: rectángulo rojo `(226,35,26)` de 4 px con padding de 4 px alrededor del elemento, y etiqueta `V{n}` (fondo rojo, texto blanco) encima de la caja.

### 2.4 Capturas intermedias (`_mid_shots`)
Caso real: en el paso 4 las tarjetas de vuelo seleccionadas **salen del DOM al pulsar Continuar** — no podrían recuadrarse en la captura final (página de tarifas). Solución:
1. Tras seleccionar vuelos y **antes** de Continuar, se resuelven las cajas de las tarjetas elegidas y se toma el pantallazo `(png, {check_idx: cajas})`.
2. Al final del paso, `_capture_step_shot` anota la captura final con los checks restantes y **empala verticalmente** (PIL `paste`) las capturas intermedias ya anotadas → una única imagen cronológica.

Checks reclamados por una captura intermedia se excluyen de la anotación final (su página ya no existe).

### 2.5 Asignación etiqueta↔verificación
`_build_verifications` devuelve además `line_to_check` (índice de línea del expected → índice de check). La etiqueta `V{i+1}` usa el índice de la **línea del expected**, consistente con la tabla impresa.

## 3. Elementos recuadrados por paso (flujo Volotea)

| Paso | Verificación | Elemento(s) recuadrado(s) |
|------|--------------|---------------------------|
| 1 | Pestaña VUELOS activa | `a.v7-is-active` (tab) |
| 2 | pax + origen + destino | `passengerInput`, `#input-text_sf-origin`, `#input-text_sf-destination` |
| 2 | campos ida/vuelta | `#departure`, `#return` |
| 3 | fechas introducidas | `#departure`, `#return` |
| 3 | ventana de vuelos | primera `.v7-c-flight-card` |
| 4 | vuelos seleccionados | tarjetas elegidas (captura intermedia) |
| 4 | ventana de tarifas | primer `Continuar por` |
| 5 | ventana pasajeros | título "INFORMACIÓN DE LOS PASAJEROS" |
| 6 | precio = suma | panel `.v7-summary` + `button.v7-totalizer` |
| 6 | características | panel `.v7-summary` / header "De X a Y" |

## 4. Robustez
- Elementos no resueltos (stale, ocultos, `bounding_box` nulo) → se omiten; la captura nunca se rompe por un highlight.
- Sin elementos → la imagen queda sin anotar (comportamiento anterior).
- Si PIL no está disponible → pantallazo sin anotar (degradación silenciosa).

## 5. Criterios de Aceptación
1. Cada verificación con elementos asociados muestra su recuadro rojo + etiqueta `V{n}` en el pantallazo del paso.
2. La etiqueta coincide con la posición de la línea en `expected_result` (y con la tabla por pantalla).
3. Paso 4: la imagen muestra la página de vuelos con las tarjetas elegidas recuadradas encima de la página de tarifas (empalmado).
4. Un elemento no presente no rompe la captura.
