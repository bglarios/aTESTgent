# Especificación de Diseño de Software (SDD) - Agente de Pruebas

## 1. Resumen Ejecutivo y Objetivos

El proyecto **aTESTgent** tiene como propósito desarrollar un agente inteligente para la gestión y automatización de pruebas de software.

### Objetivos del Sistema
1. **Objetivo 1 (Fase Actual):** 
   - Recibir e interpretar un manual o protocolo de pruebas.
   - Gestionar la ejecución paso a paso.
   - Registrar los resultados (Pass/Fail/Blocked/Skipped) y adjuntar evidencias (capturas, logs, respuestas) a nivel de paso individual en un gestor de pruebas (ej. Xray/Jira, TestRail, Zephyr, Azure DevOps o mock local).
2. **Objetivo 2 (Evolución Futura):**
   - *Pendiente de definición por el usuario.* Se documentará e implementará en la subcarpeta `openspec/evoluciones/` una vez completada y validada la fase 1.

---

## 2. Alcance y Requisitos Funcionales (Objetivo 1)

### RF-01: Ingesta y Parseo del Manual de Pruebas
- El sistema debe ser capaz de procesar manuales de prueba estructurados (formatos iniciales recomendados: Markdown, JSON o Excel/CSV).
- Cada caso de prueba debe descomponerse en una secuencia ordenada de pasos con:
  - `step_number`: Número/orden del paso.
  - `action`: Acción a ejecutar.
  - `test_data`: Datos de entrada requeridos.
  - `expected_result`: Resultado esperado.

### RF-02: Gestión del Flujo de Ejecución y Registro de Estado
- El agente mantiene el contexto de la ejecución activa:
  - ID de Ejecución / Test Run.
  - Caso de Prueba actual.
  - Paso en curso.
- Para cada paso, el agente evalúa o recibe:
  - `actual_result`: Resultado real obtenido.
  - `status`: Estado del paso (`PASSED`, `FAILED`, `BLOCKED`, `SKIPPED`).
  - `timestamp`: Marca de tiempo de ejecución.

### RF-03: Captura y Almacenamiento de Evidencias
- El agente asociará evidencias directamente a cada paso ejecutado:
  - Capturas de pantalla (PNG/JPEG).
  - Logs de texto / trazas de error.
  - Payloads de peticiones/respuestas (JSON/XML/HTTP).
- Las evidencias se almacenan localmente en un directorio estructurado y se preparan para su sincronización con el gestor de pruebas.

### RF-04: Conector con el Gestor de Pruebas (Patrón Adaptador)
- Arquitectura desacoplada mediante interfaz abstracta (`TestManagerAdapter`).
- Operaciones requeridas del conector:
  1. `authenticate()`: Validación de credenciales/tokens API.
  2. `get_test_case(test_id)`: Consulta de definición de la prueba.
  3. `create_test_execution(test_ids)`: Apertura de una nueva ejecución.
  4. `update_step_result(execution_id, test_id, step_number, status, comment)`: Actualización a nivel de paso.
  5. `upload_step_evidence(execution_id, test_id, step_number, file_path)`: Carga de ficheros de evidencia en el paso.
  6. `close_test_execution(execution_id, overall_status)`: Cierre y resumen de la ejecución.

---

## 3. Arquitectura del Sistema

```
+-------------------------------------------------------------+
|                     Manual de Pruebas                       |
|           (Markdown / Excel / JSON / Documento)             |
+------------------------------+------------------------------+
                               |
                               v
+-------------------------------------------------------------+
|               Módulo de Parseo e Ingesta                    |
|             (TestManualParser / Ingestion)                  |
+------------------------------+------------------------------+
                               |
                               v
+-------------------------------------------------------------+
|                      Agent Core / Runner                    |
|    - Orquestación paso a paso                               |
|    - Evaluación de resultados vs esperados                  |
|    - Manejo de estados (Pass, Fail, Blocked)                |
+---------------+------------------------------+--------------+
                |                              |
                v                              v
+-------------------------------+  +--------------------------+
|      Gestor de Evidencias     |  |   Test Manager Adapter   |
|   - Capturas de pantalla      |  |  (Interfaz Desacoplada)  |
|   - Logs y respuestas HTTP    |  |  - Mock / Local Adapter  |
|   - Metadatos por paso        |  |  - Jira / Xray Adapter   |
+---------------+---------------+  |  - TestRail Adapter      |
                |                  |  - Azure DevOps Adapter  |
                +----------------->|                          |
                                   +------------+-------------+
                                                |
                                                v
                                   +--------------------------+
                                   |  Gestor de Pruebas Ext.  |
                                   |  (API REST / Webhooks)   |
                                   +--------------------------+
```

---

## 4. Modelo de Datos Entidad

```yaml
TestManual:
  id: string
  title: string
  version: string
  test_cases: List[TestCase]

TestCase:
  id: string
  title: string
  description: string
  preconditions: List[string]
  steps: List[TestStep]

TestStep:
  step_number: int
  action: string
  test_data: Optional[string]
  expected_result: string

StepExecutionResult:
  step_number: int
  status: "PASSED" | "FAILED" | "BLOCKED" | "SKIPPED"
  actual_result: string
  evidences: List[Evidence]
  executed_at: datetime

Evidence:
  id: string
  type: "screenshot" | "log" | "json_payload" | "file"
  file_path: string
  description: string
```

---

## 5. Requisitos No Funcionales y Buenas Prácticas
1. **Trazabilidad estricta:** Cada evidencia y resultado debe estar inequívocamente vinculado al `test_case_id` y `step_number`.
2. **Idempotencia y Resiliencia:** Si falla la red durante la subida al gestor de pruebas, los resultados locales deben persistir para permitir reintentos sin perder datos.
3. **Seguridad:** Ninguna credencial (API keys, tokens) debe guardarse en código ni en Git (`.env` en `.gitignore`).
4. **Modularidad:** El cambio de gestor de pruebas (ej. de Xray a TestRail) no debe requerir cambios en el núcleo del agente, solo instanciar un adaptador distinto.
