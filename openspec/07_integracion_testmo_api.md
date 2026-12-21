# Especificación Técnica - Integración Nativa con Testmo API (Opción B)

## 1. Alcance y Flujo de Integración

Con base en la definición del usuario (**Opción B**), el agente opera directamente contra el repositorio de pruebas de **Testmo**:

```
[ Usuario indica Case ID / Project ID ]
                   │
                   ▼
┌────────────────────────────────────────────────────────┐
│ 1. Consulta de Caso en Testmo                          │
│    GET /api/v1/projects/{project_id}/cases/{case_id}   │
└──────────────────┬─────────────────────────────────────┘
                   │
                   ▼
┌────────────────────────────────────────────────────────┐
│ 2. Transformación a Modelo de Dominio                  │
│    TestmoCase -> TestCase -> List[TestStep]            │
└──────────────────┬─────────────────────────────────────┘
                   │
                   ▼
┌────────────────────────────────────────────────────────┐
│ 3. Creación de Test Run                                │
│    POST /api/v1/projects/{project_id}/runs             │
└──────────────────┬─────────────────────────────────────┘
                   │
                   ▼
┌────────────────────────────────────────────────────────┐
│ 4. Motor del Agente / Ejecución Paso a Paso            │
│    - Ejecuta / evalúa cada paso                        │
│    - Captura evidencias (screenshots, logs, payloads)  │
└──────────────────┬─────────────────────────────────────┘
                   │
                   ▼
┌────────────────────────────────────────────────────────┐
│ 5. Publicación de Resultados y Evidencias en Testmo    │
│    - POST /api/v1/projects/{project_id}/runs/...       │
│    - Estados a nivel de paso (Passed, Failed, Blocked) │
│    - Carga de evidencias adjuntas (Attachments)        │
└────────────────────────────────────────────────────────┘
```

---

## 2. Parámetros de Configuración (`.env`)

Para comunicarse con la instancia de Testmo de forma segura sin exponer credenciales en Git:

```ini
TESTMO_URL=https://tu-instancia.testmo.net
TESTMO_API_KEY=testmo_api_xxxxxxxxxxxxxxxxxxxx
TESTMO_PROJECT_ID=1
```

*Nota:* El fichero `.env` está expresamente excluido en `.gitignore`. Se entregará un archivo de plantilla `.env.example`.

---

## 3. Mapeo de Estados (Domain Model <-> Testmo)

| Estado en aTESTgent | Estado en Testmo | `status_id` Testmo | Descripción |
| :------------------ | :--------------- | :----------------- | :---------- |
| `PASSED`            | Passed           | 1                  | Paso exitoso |
| `FAILED`            | Failed           | 2                  | Discrepancia o error |
| `BLOCKED`           | Blocked          | 3                  | Bloqueado por dependencia |
| `SKIPPED`           | Retest / Skipped | 4                  | Omitido |
| `PENDING`           | Untested         | 5                  | Pendiente |

---

## 4. Endpoints Clave de la API de Testmo

1. **Obtención del caso y sus pasos:**
   - `GET /api/v1/projects/{project_id}/cases/{case_id}`
   - Extrae campos personalizados (`custom_steps` o estructura de pasos nativa de Testmo con `step`, `expected`).
2. **Creación de Ejecución de Prueba (Run):**
   - `POST /api/v1/projects/{project_id}/runs`
   - Payload: `{"name": "aTESTgent Execution Run", "source": "automation"}`
3. **Publicación de resultados con pasos y evidencias:**
   - `POST /api/v1/projects/{project_id}/runs/{run_id}/tests/{test_id}/results`
   - Soporta estructura de pasos (`steps: [{"step": 1, "status_id": 1, "notes": "..."}]`).
   - Envío de ficheros adjuntos mediante `multipart/form-data` o endpoint de attachments de Testmo.

---

## 5. Criterios de Aceptación
1. `TestmoAdapter` implementa la interfaz `TestManagerAdapter`.
2. Soporte para modo online (con credenciales reales) y modo mock/simulado (para pruebas unitarias reproducibles).
3. Obtención e interpretación fiel de los pasos de un caso desde la API de Testmo hacia objetos `TestCase` y `TestStep`.
4. Registro de resultados individuales paso a paso y carga de evidencias en Testmo.
