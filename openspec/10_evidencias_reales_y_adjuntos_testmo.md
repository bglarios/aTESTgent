# Especificación Técnica - Evidencias Reales en Web y Adjuntado en Testmo

## 1. Propósito y Requisitos del Usuario
El usuario especificó que las evidencias del agente deben ser:
1. **Pantallazos reales de la web** donde se ejecuta la prueba, capturando el estado visual real del sistema bajo prueba.
2. **Evidencias contextualizadas:** Deben demostrar el resultado del paso (ej. si el resultado esperado indica que se abrió la ventana de selección de vuelos, el pantallazo debe corresponder a esa ventana).
3. **Adjuntadas al paso:** La evidencia debe vincularse directamente al paso específico en la ejecución de Testmo.

---

## 2. Arquitectura de Captura de Evidencias Reales

### Módulo: `BrowserStepExecutor` (Playwright)
- Implementado sobre la librería `playwright`.
- Controla un navegador real (Chromium/Edge) en modo *headless* para navegar en `www.aireuropa.com`.
- Interpreta el `TestStep` (`action` y `expected_result`) para navegar, interactuar y capturar el DOM.
- Al finalizar cada paso, extrae un pantallazo real de la página activa en el navegador.

---

## 3. Lógica de Flujo por Paso

1. **Precondiciones:** El navegador accede a la URL base. Acepta cookies y configuraciones iniciales.
2. **Paso 1:** Selecciona/valida la pestaña de vuelos. Genera captura real de la ventana principal.
3. **Paso 2:** Interactúa con el formulario de búsqueda (Ida y vuelta, origen, destino, pasajeros, fechas). Genera captura de la ventana de vuelos de ida.
4. **Pasos subsecuentes:** Genera capturas de la ventana de vuelos de vuelta y resumen de selección.
5. **Guardado:** `EvidenceManager` guarda los bytes reales de la captura en disco.
6. **Adjuntado en Testmo:** Se sube cada fichero `.png` generado al paso correspondiente en el resultado de Testmo.

---

## 4. Envío de Evidencias a Testmo API

### Hallazgos verificados contra la API real de Testmo (domovik.testmo.net)
1. **Adjuntos:** `POST /runs/{run_id}/tests/{test_id}/results` como `multipart/form-data` con campo `attachment` (repetible para varios ficheros). Cada fichero puede nombrarse `step_{n}_{nombre}` para identificar el paso. La ruta `/attachments` independiente no existe (404) y no hay endpoint para adjuntar a un resultado ya creado.
2. **Estados por paso:** el mismo endpoint en modo JSON acepta `custom_steps: [{status_id, comment}]`. El campo de nota del paso es `comment` (el campo `notes` se ignora silenciosamente).
3. **Limitación de la API:** no es posible combinar `custom_steps` + `attachment` en un mismo request multipart (`status_id` de paso siempre falla validación en form-data; `custom_steps` serializado como JSON-string → 422/500).

### Estrategia implementada en `TestmoAdapter.finish_execution`
Dado que cada `POST .../results` crea un resultado independiente en el historial del test:
1. **Resultado 1 (multipart):** todas las evidencias de todos los pasos adjuntas como `attachment`, con `status_id` global y comentario "Evidencias de ejecucion por paso (aTESTgent)".
2. **Resultado 2 (JSON, último):** `status_id` global + `custom_steps` con el `status_id` y `comment` de cada paso. Al ser el más reciente, es el que determina el estado mostrado del test y el detalle por paso en la UI.

### Mapeo de estados (proyecto 8)
`PASSED→2`, `FAILED→3`, `BLOCKED→5`, `SKIPPED→6`, `PENDING→1` (verificado contra `GET /projects/8/statuses`).

### Nota de implementación
La sesión HTTP del adaptador fija `Content-Type: application/json`; para el request multipart se usa una petición directa con solo `Authorization`/`Accept` para que `requests` genere la cabecera `multipart/form-data` con boundary.

---

## 6. Automatización real del flujo web (Volotea)

`BrowserStepExecutor` automatiza el flujo real de reserva cuando `--base-url` apunta a Volotea (selectores verificados contra el DOM real, dic-2026):

| Paso | Acción real | Selectores clave |
|------|-------------|------------------|
| 1 | Pestaña VUELOS | `a:visible:has-text('VUELOS')` / `form[volotea-search-bar-form]` |
| 2 | Pasajeros/origen/destino | `#pax` + `button[data-testid=addAdult]`; `#input-text_sf-origin`/`#input-text_sf-destination` → tarjetas `button.c-search-flow-destination` |
| 3 | Fechas + búsqueda | `#departure`/`#return`; `button.c-calendar-day` (activos sin `is-disabled`); nav `.c-search-flow-card__nav-btn.is-next`; `button:has-text('Buscar vuelos')` → `book.volotea.com/booking/flights` |
| 4 | Vuelo ida+vuelta más barato + Continuar | `button.v7-c-flight-cta` (precio parseado, agrupados ida/vuelta por posición respecto al encabezado "VUELTA"); `a/button:visible:has-text('Continuar')` → ventana de tarifas |
| 5 | Tarifa más barata + Continuar | botones `:text('Continuar por')` con precio mínimo → `book.volotea.com/booking/passengers` |

Cada paso captura un pantallazo real de la página en su estado (`page.screenshot`), guardado por `EvidenceManager` y opcionalmente adjuntado a Testmo (`--upload`).

---

## 5. Criterios de Aceptación
1. Las imágenes en `executions/{run_id}/{case_id}/step_{step_number}/` son pantallazos reales abriles en cualquier visor.
2. El contenido del pantallazo muestra la página de Air Europa en el estado exacto del paso.
3. Los ficheros se adjuntan directamente al resultado del paso en el panel de Testmo.
4. Ejecución completa validada End-to-End en el caso de prueba 5638.
