# Especificación Técnica - Fase 2: Ingesta y Parseo de Manuales de Prueba

## 1. Propósito
El módulo de parseo es responsable de leer e interpretar manuales de pruebas escritos en formatos legibles por humanos o por sistemas, y convertirlos de manera determinista en objetos de dominio validados (`TestManual`, `TestCase`, `TestStep`).

---

## 2. Formatos Soportados en Fase 2

### Formato A: Markdown (`.md`)
El formato Markdown es el más habitual en documentación viva de testing. El parser identificará:
- `# Titulo del Manual`: Metadatos del manual (ID y Título).
- `## TC-XXX: Titulo del Caso`: Casos de prueba individuales.
- `**Precondiciones:**`: Lista con viñetas de precondiciones.
- **Tabla de Pasos**:
  ```markdown
  | Paso | Acción | Datos | Resultado Esperado |
  | :--- | :----- | :---- | :----------------- |
  | 1    | Iniciar sesión con usuario admin | user: admin | Acceso concedido al dashboard |
  ```

### Formato B: JSON (`.json`)
Estructura directa conforme al esquema de `TestManual`, ideal para integraciones automatizadas o exportaciones de herramientas de QA.

---

## 3. Arquitectura del Módulo `atestgent.parser`

```
src/atestgent/parser/
├── __init__.py
├── base.py       # Interfaz abstracta BaseManualParser
├── json_parser.py # Parser para ficheros JSON
└── md_parser.py   # Parser para ficheros Markdown con tablas y cabeceras
```

### Clase Fachada / Helper
`TestManualParser.parse_file(file_path: str) -> TestManual`:
- Detecta automáticamente la extensión (`.md` o `.json`).
- Delega en el parser correspondiente.
- Retorna un objeto `TestManual` validado por Pydantic.
- Lanza excepciones descriptivas (`InvalidManualFormatError`, `FileNotFoundError`) ante inconsistencias.

---

## 4. Criterios de Aceptación
1. Parsear correctamente un fichero `.md` con uno o más casos de prueba y múltiples pasos.
2. Parsear correctamente un fichero `.json`.
3. Validar que cada paso cuente con `step_number` válido, `action` no vacía y `expected_result` no vacío.
4. Cobertura de pruebas unitarias con `pytest` al 100% de los parsers implementados.
