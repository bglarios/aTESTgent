# Especificación Técnica - Evolución: Aislamiento total del navegador por caso de prueba

## 1. Contexto y Problema Detectado

El `BrowserStepExecutor` se instancia **una única vez** por proceso (`run_agent.py`) y `_ensure_browser()` solo lanza Chromium cuando `self.page` es `None`. Con N casos (p. ej. `run_test_manual`), todos compartían el mismo `browser`, `context` y `page`:

- El siguiente caso arrancaba **donde terminó el anterior** (p. ej. `booking/passengers`), sin navegar de vuelta a `base_url`.
- Cookies, almacenamiento, sesión y selecciones previas (incluida la preselección de vuelos de Volotea) se heredaban entre casos — los TCs no eran independientes.

## 2. Alcance

- **FX-11 Aislamiento por caso:** cada caso de prueba se ejecuta sobre un `BrowserContext` **nuevo** (equivalente a incógnito): cookies, storage, sesión, página y estado interno del ejecutor limpios. El proceso Chromium se reutiliza (un solo launch por ejecución del agente) — el aislamiento es de sesión/estado, no de proceso.

### Fuera de alcance
- Sin cambios en adaptadores ni en la subida de evidencias.
- Ejecutores sin navegador (`DefaultStepExecutor`) no se ven afectados.

## 3. Diseño

### 3.1 Contrato del ejecutor: `reset()`
`BrowserStepExecutor.reset()`:
1. Limpia estado interno (`_picked_flights`, `_step_count`).
2. Cierra el `BrowserContext` actual (descarta cookies/storage/sesión/página).
3. Crea un `context` + `page` nuevos, navega a `base_url` (`domcontentloaded`) y aplica `_handle_preconditions()` (cookies/consent por contexto).
4. Si el navegador aún no existe (primer caso), solo limpia el estado: `_ensure_browser()` hará el launch perezoso en el primer `execute()` como hasta ahora.

### 3.2 Integración en el runner
`TestAgentRunner.run_test_case()` invoca `reset()` por *duck typing* (`getattr(executor, "reset", None)`) **antes** del bucle de pasos — igual patrón que `cleanup()` en la CLI. Ejecutores sin `reset()` se comportan igual que antes.

```text
run_agent.py ──1x──> BrowserStepExecutor (1 proceso Chromium)
                         │
   por cada TestCase ────┴─ reset() → context+page nuevos → goto base_url
                         │
                    cleanup() 1x al final del proceso
```

## 4. Criterios de Aceptación

1. `run_test_manual` con N casos: cada caso arranca en `base_url` con contexto limpio (sin cookies ni selecciones del caso anterior).
2. `--testmo-case` (caso único): comportamiento inalterado — `reset()` es no-op antes del primer launch.
3. La evidencia por caso/paso se mantiene sin cambios.
