# Plan de Implementación y Roadmap - aTESTgent

Este documento detalla la planificación por fases bajo la metodología **SDD (Spec-Driven Development)**. Cada fase requiere confirmación explícita del usuario antes de avanzar a la siguiente.

---

## Roadmap de Fases

```
[Fase 0: Especificación y Planificación]  <-- FASE ACTUAL (En revisión)
             |
             v (Confirmación requerida)
[Fase 1: Configuración de Entorno y Modelos de Datos]
             |
             v (Confirmación requerida)
[Fase 2: Módulo de Ingesta y Parser del Manual de Pruebas]
             |
             v (Confirmación requerida)
[Fase 3: Módulo Gestor de Evidencias]
             |
             v (Confirmación requerida)
[Fase 4: Adaptador del Gestor de Pruebas (Mock + Conector)]
             |
             v (Confirmación requerida)
[Fase 5: Motor del Agente / Orquestador Paso a Paso]
             |
             v (Confirmación requerida)
[Fase 6: Integración y Validación End-to-End (Objetivo 1)]
             |
             v (Confirmación requerida)
[Fase 7: Evolución - Incorporación del Segundo Objetivo]
             (Se documentará en openspec/evoluciones/)
```

---

## Detalle de Fases

### Fase 0: Especificación y Planificación (Actual)
- **Entregables:**
  - `openspec/README.md`
  - `openspec/01_especificacion_agente_pruebas.md`
  - `openspec/02_plan_implementacion.md`
  - Subcarpeta `openspec/evoluciones/` creada.
- **Punto de control:** Confirmación y visto bueno del usuario sobre el alcance y la arquitectura propuesta.

### Fase 1: Configuración de Entorno y Modelos de Dominio
- Selección del stack tecnológico (recomendado: Python con Pydantic y Typer / FastAPI o TypeScript/Node.js).
- Inicialización del proyecto (`pyproject.toml` o `package.json`, `.gitignore`, `README.md`).
- Definición formal de las clases/modelos de datos (`TestManual`, `TestCase`, `TestStep`, `StepExecutionResult`, `Evidence`).
- **Punto de control:** Validación de los modelos y del stack seleccionado.

### Fase 2: Ingesta y Parseo de Manual de Pruebas
- Creación de un manual de pruebas de ejemplo representativo en `examples/`.
- Implementación de la clase `TestManualParser`.
- Pruebas unitarias para validar que el manual se descompone fielmente en pasos.
- **Punto de control:** Demostración del parseo de un manual de pruebas.

### Fase 3: Gestor de Evidencias
- Implementación del almacenamiento local ordenado por ejecución (`executions/{run_id}/{test_id}/step_{step_number}/`).
- Soporte para adjuntar capturas, logs y ficheros de texto.
- Generación de metadatos y checksums de evidencia.
- **Punto de control:** Validación del guardado y trazabilidad de evidencias.

### Fase 4: Adaptador de Gestor de Pruebas
- Implementación de la interfaz abstracta `TestManagerAdapter`.
- Implementación de `LocalMockTestManager` (para pruebas locales inmediatas sin requerir credenciales externas).
- Plantilla base para conector real (ej. Jira/Xray, TestRail, Zephyr o Azure DevOps, según el gestor elegido por el usuario).
- **Punto de control:** Verificación del registro de pasos y evidencias en el adaptador.

### Fase 5: Motor del Agente / Orquestador de Pruebas
- Implementación del bucle de ejecución:
  1. Iniciar ejecución en el gestor.
  2. Iterar por cada paso del manual.
  3. Ejecutar o registrar acción.
  4. Adjuntar evidencias generadas.
  5. Enviar actualización al gestor a nivel de paso.
  6. Finalizar y consolidar estado del caso de prueba.
- **Punto de control:** Ejecución simulada completa paso a paso.

### Fase 6: Validación End-to-End y Cierre de Objetivo 1
- Prueba integral con un manual real o simulado.
- Verificación de que el gestor de pruebas refleja los estados paso a paso con sus evidencias.
- Commit y sincronización con el repositorio remoto de GitHub.
- **Punto de control:** Aprobación final del Objetivo 1.

### Fase 7: Evolución (Segundo Objetivo)
- Activación del recordatorio para que el usuario detalle el **Segundo Objetivo**.
- Redacción de la especificación evolutiva en `openspec/evoluciones/01_segundo_objetivo.md`.
- Planificación e implementación modular sobre la base construida.
