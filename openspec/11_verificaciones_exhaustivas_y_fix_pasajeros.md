# Especificación Técnica - Evolución: Verificaciones exhaustivas por paso, tabla de resultados y corrección del selector de pasajeros

## 1. Contexto y Problema Detectado

Durante las ejecuciones reales del caso **TC02** (id Testmo `5645`, "TC02_Seleccion de vuelos de ida y vuelta -Volotea") se detectaron dos deficiencias:

1. **Selector de pasajeros roto:** el ejecutor intentaba hacer clic en `input#pax`, que existe en el DOM pero pertenece a un formulario `form.c-sb-form` **oculto** (variante legacy). El control visible real del buscador es `div[data-testid="passengerInput"]` (`.v7-sf__group--passengers`). El fallo se tragaba con un `WARN` y el sitio continuaba con el valor por defecto (**1 pasajero**), sin que el paso reflejara el incumplimiento.
2. **Verificación insuficiente:** el `actual_result` solo comprobaba hechos parciales (p. ej. campos ida/vuelta visibles) y nunca validaba los datos introducidos (nº de pasajeros, origen/destino, fechas). Con el TC02 actualizado en Testmo, cada `expected_result` contiene **varias verificaciones independientes (una por línea)** que deben evaluarse de forma individual y trazable.

Además, el paso 4 cambia el criterio de selección: en empate de precio se elige **el segundo vuelo** que aparezca.

## 2. Alcance

### Cambios funcionales
- **FX-01 Corrección del selector de pasajeros:** abrir el desplegable clicando `div[data-testid="passengerInput"]` e incrementar adultos con `button[data-testid="addAdult"]`. El número real de adultos se lee del atributo `aria-valuenow` del stepper `div.c-stepper` que contiene dicho botón. Al fijar pasajeros se abre un modal `article.c-popin` (título "PASAJEROS") que sustituye temporalmente al widget de búsqueda: se cierra con `button.c-popin__close` (ni Escape ni clic exterior lo cierran).
- **FX-02 Datos del paso extraídos de `step.action`:** el ejecutor pasa a ser dirigido por los datos del propio caso de prueba:
  - Nº de pasajeros: `"(un|dos|tres|...|\d+) pasajeros"` → entero (defecto: el nativo del sitio).
  - Origen/destino: `origen (Ciudad)` y `destino (Ciudad)` → pista de ciudad para `_pick_airport`.
  - Fechas: `ida (dd/mm/aaaa)` y `vuelta (dd/mm/aaaa)` → navegación del calendario hasta el mes/año objetivo (`p.c-calendar__title`, nombres de mes en español; avance con el botón interno `.is-next button`) y selección del día exacto en `button.c-calendar-day` no deshabilitado. También se resuelven expresiones relativas `ida/vuelta (el próximo <día-de-semana>)` a la fecha concreta posterior a hoy.
- **FX-03 Verificaciones por línea de resultado esperado:** cada línea no vacía de `step.expected_result` se trata como una verificación independiente (`StepVerification`), evaluada contra el estado real del navegador y emparejada **por orden** con las comprobaciones implementadas para ese paso.
- **FX-04 Tabla por pantalla y fail-fast:** la CLI imprime una tabla con todas las verificaciones realizadas (Paso | Verificación | Estado | Detalle). La ejecución se detiene en la **primera verificación FAILED**: el paso se marca FAILED y no se ejecutan los pasos restantes.
- **FX-05 Criterio de desempate en vuelos:** al seleccionar el vuelo más barato de ida/vuelta, si varios comparten el precio mínimo se selecciona el **segundo** en orden de aparición.

### Fuera de alcance
- Sin cambios en adaptadores de gestores de pruebas ni en la subida de evidencias.
- Las verificaciones se implementan para el flujo Volotea; otros sitios mantienen el comportamiento genérico.

## 3. Diseño

### 3.1 Modelo de datos (`models.py`)
```yaml
StepVerification:
  check: str              # línea del resultado esperado evaluada
  status: PASSED | FAILED | SKIPPED
  detail: str             # valor observado / motivo
```
- `StepExecutionResult.verifications: List[StepVerification]` (persiste en el summary).
- `StepExecutionData.verifications: List[StepVerification]` (salida del executor).

### 3.2 Contrato del ejecutor
`execute(step)` devuelve `verifications` alineadas 1:1 por orden con las líneas no vacías de `step.expected_result`. Una línea sin comprobación implementada se marca `SKIPPED` con detalle "sin aserción implementada". El estado del paso es FAILED si alguna verificación es FAILED.

### 3.3 Comprobaciones del flujo Volotea (por paso)
| Paso | Verificación (orden) | Aserción técnica |
|------|----------------------|------------------|
| 1 | Pestaña vuelo seleccionada con raya | `a.v7-menu__link.v7-is-active` con texto VUELOS existe |
| 2 | N pasajeros + origen + destino | `aria-valuenow` del stepper de adultos == N; `#input-text_sf-origin`/`-destination` contienen las ciudades |
| 2 | Campos ida y vuelta visibles | `#departure` y `#return` visibles |
| 3 | Fechas introducidas | valor de `#departure`/`#return` coincide en día y mes con las fechas del paso |
| 3 | Ventana de selección de vuelos | `button.v7-c-flight-cta` visibles o URL `booking/flights` |
| 4 | Vuelos seleccionados con el criterio | se clicó el vuelo correcto de ida y de vuelta (precio mínimo, 2º en empate) |
| 4 | Ventana de selección de tarifas | botones "Continuar por" / texto 'tarifa' visibles |
| 5 | Ventana de información de pasajeros | URL contiene `booking/passengers` |

### 3.4 Fail-fast y tabla CLI
- El `TestAgentRunner` adjunta `verifications` al `StepExecutionResult`; ante la primera `FAILED` marca el paso FAILED, registra evidencias y **detiene el caso** (pasos restantes no ejecutados).
- `run_agent.py` imprime la tabla de verificaciones en el resumen, seguida de las evidencias.

## 4. Criterios de Aceptación
1. Ejecutar `python run_agent.py --testmo-case 5645 --browser --base-url https://www.volotea.com` fija **2 pasajeros** reales (verificable en el log y en la captura).
2. La tabla muestra cada línea de `expected_result` con su estado y el valor observado.
3. Si una verificación falla, el paso es FAILED, se adjunta evidencia y no se ejecutan pasos posteriores.
4. Las evidencias (screenshot + log) por paso se mantienen.
