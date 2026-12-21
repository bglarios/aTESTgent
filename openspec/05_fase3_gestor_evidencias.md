# Especificación Técnica - Fase 3: Gestor de Evidencias de Ejecución

## 1. Propósito
El módulo `EvidenceManager` gestiona el ciclo de vida, almacenamiento e integridad de los artefactos de prueba (capturas de pantalla, trazas de logs, respuestas HTTP y ficheros adjuntos) generados en cada paso individual de una prueba.

---

## 2. Estructura de Almacenamiento y Rutas

Para garantizar orden y reproducibilidad, las evidencias se organizan jerárquicamente:

```
executions/
└── {execution_id}/
    └── {test_case_id}/
        └── step_{step_number}/
            ├── evd_{id}_screenshot.png
            ├── evd_{id}_response.json
            ├── evd_{id}_console.log
            └── step_manifest.json
```

---

## 3. Funcionalidades de `EvidenceManager`

### 3.1. Métodos Principales
- `save_text_evidence(execution_id, test_case_id, step_number, content, filename, description, evidence_type)`: Guarda cadenas de texto, logs o trazas.
- `save_file_evidence(execution_id, test_case_id, step_number, source_path, description, evidence_type)`: Copia un fichero existente a la carpeta del paso calculando su checksum.
- `save_bytes_evidence(execution_id, test_case_id, step_number, data: bytes, filename, description, evidence_type)`: Guarda bytes crudos (ej. capturas de pantalla tomadas en memoria).
- `get_step_evidences(execution_id, test_case_id, step_number) -> List[Evidence]`: Lista todas las evidencias registradas para un paso.

### 3.2. Metadatos de Evidencia
Cada evidencia produce un objeto `Evidence` (del modelo de Pydantic):
- `id`: Identificador único (`evd_<hash_corto>`).
- `type`: `EvidenceType` (`screenshot`, `log`, `json_payload`, `file`, `text`).
- `file_path`: Ruta del fichero almacenado.
- `description`: Contexto explicativo.
- `created_at`: Fecha y hora UTC.

---

## 4. Criterios de Aceptación
1. Creación automática y segura de directorios anidados.
2. Soporte para evidencias de texto, bytes y ficheros existentes.
3. Retorno de objetos `Evidence` validados y trazables al paso correspondiente.
4. Pruebas unitarias completas con aislamiento en carpetas temporales (`tmp_path`).
