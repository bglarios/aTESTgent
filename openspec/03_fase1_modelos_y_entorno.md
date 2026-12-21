# Especificación Técnica - Fase 1: Entorno y Modelos de Dominio

## 1. Stack Tecnológico Seleccionado
- **Lenguaje:** Python 3.13+
- **Gestión de Modelos y Tipado:** `Pydantic` (v2) para validación de esquemas y serialización JSON.
- **Pruebas:** `pytest` para testing automatizado.
- **Estructura del Proyecto:** Empaquetado estándar modular `src/atestgent/`.

---

## 2. Estructura de Directorios

```
D:\1. Cellst\20261221_aTESTgent\
├── openspec/                     # Especificaciones SDD
│   ├── README.md
│   ├── 01_especificacion_agente_pruebas.md
│   ├── 02_plan_implementacion.md
│   ├── 03_fase1_modelos_y_entorno.md
│   └── evoluciones/              # Reservado para Objetivo 2 y futuras evoluciones
├── src/
│   └── atestgent/
│       ├── __init__.py
│       ├── models.py             # Modelos Pydantic del dominio
│       ├── parser/               # Módulo de parseo (Fase 2)
│       ├── evidence/             # Módulo de evidencias (Fase 3)
│       ├── adapters/             # Adaptadores de gestores de pruebas (Fase 4)
│       └── core/                 # Orquestador del agente (Fase 5)
├── tests/
│   ├── __init__.py
│   └── test_models.py            # Pruebas unitarias de los modelos
├── .gitignore
└── pyproject.toml
```

---

## 3. Definición de Modelos de Dominio

1. **`ExecutionStatus` (Enum):**
   - `PASSED`: Paso ejecutado exitosamente.
   - `FAILED`: Paso ejecutado con discrepancia o error.
   - `BLOCKED`: Paso que no puede ejecutarse por un bloqueo previo.
   - `SKIPPED`: Paso omitido intencionalmente.
   - `PENDING`: Paso aún no ejecutado.

2. **`EvidenceType` (Enum):**
   - `SCREENSHOT`, `LOG`, `JSON_PAYLOAD`, `FILE`, `TEXT`.

3. **`Evidence`:**
   - `id`: Identificador único (UUID o cadena).
   - `type`: `EvidenceType`.
   - `file_path`: Ruta relativa o absoluta al archivo.
   - `description`: Descripción o contexto de la evidencia.
   - `created_at`: Marca de tiempo ISO.

4. **`TestStep`:**
   - `step_number`: Número secuencial del paso (entero positivo).
   - `action`: Descripción de la acción a realizar.
   - `test_data`: Datos de entrada opcionales.
   - `expected_result`: Resultado esperado.

5. **`TestCase`:**
   - `id`: Identificador único del caso (ej. `TC-001`).
   - `title`: Título o resumen.
   - `description`: Descripción detallada.
   - `preconditions`: Lista de precondiciones.
   - `steps`: Lista de `TestStep`.

6. **`TestManual`:**
   - `id`: Identificador del manual.
   - `title`: Nombre del manual o suite.
   - `version`: Versión del documento.
   - `test_cases`: Lista de `TestCase`.

7. **`StepExecutionResult`:**
   - `step_number`: Paso referenciado.
   - `status`: `ExecutionStatus`.
   - `actual_result`: Resultado obtenido en la ejecución.
   - `evidences`: Lista de `Evidence`.
   - `executed_at`: Marca de tiempo.
   - `comment`: Comentarios u observaciones adicionales.

8. **`TestExecutionSummary`:**
   - `execution_id`: ID de la ejecución de pruebas en el gestor.
   - `test_case_id`: Caso evaluado.
   - `overall_status`: Estado consolidado.
   - `step_results`: Lista de `StepExecutionResult`.
   - `started_at`: Fecha/hora de inicio.
   - `completed_at`: Fecha/hora de fin.
