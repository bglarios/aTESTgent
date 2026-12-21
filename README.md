# aTESTgent: Agente de Ejecución de Pruebas y Gestión de Evidencias

**aTESTgent** es un agente inteligente para la gestión de pruebas de software. Recibe o consulta casos de prueba desde un gestor (como **Testmo**), ejecuta/evalúa cada paso de forma secuencial, captura evidencias trazables (logs y capturas de pantalla) y registra los resultados a nivel de paso directamente en la herramienta de QA.

El proyecto está desarrollado bajo la metodología **Spec-Driven Development (SDD)**, con todas sus especificaciones y documentación de diseño en la carpeta `openspec/`.

---

## Estructura del Repositorio

```
D:\1. Cellst\20261221_aTESTgent\
├── openspec/                     # Especificaciones SDD (Arquitectura y Fases)
│   ├── README.md
│   ├── 01_especificacion_agente_pruebas.md
│   ├── 02_plan_implementacion.md
│   ├── 03_fase1_modelos_y_entorno.md
│   ├── 04_fase2_parser_manuales.md
│   ├── 05_fase3_gestor_evidencias.md
│   ├── 06_fase4_adaptador_gestor_pruebas.md
│   ├── 07_integracion_testmo_api.md
│   ├── 08_fase5_motor_agente_runner.md
│   ├── 09_fase6_validacion_e2e_y_cli.md
│   └── evoluciones/              # Reservado para el Segundo Objetivo y futuras evoluciones
├── src/
│   └── atestgent/
│       ├── models.py             # Modelos de dominio Pydantic
│       ├── parser/               # Módulo de parseo (Markdown y JSON)
│       ├── evidence/             # Gestor de evidencias en disco
│       ├── adapters/             # Adaptadores de QA (TestmoAdapter, MockAdapter)
│       └── core/                 # Motor del agente orquestador (TestAgentRunner)
├── examples/                     # Manuales de prueba de ejemplo
├── tests/                        # Batería de pruebas automatizadas con pytest
├── run_agent.py                  # CLI ejecutable del agente
├── .env.example                  # Plantilla de credenciales para Testmo
├── pyproject.toml
└── .gitignore
```

---

## Puesta en Marcha

### 1. Instalación de dependencias
```bash
pip install -e .
# O instalar directamente:
pip install pydantic requests pytest
```

### 2. Configurar credenciales de Testmo (Opcional para modo online)
Crea un archivo `.env` a partir de `.env.example`:
```ini
TESTMO_URL=https://tu-organizacion.testmo.net
TESTMO_API_KEY=testmo_api_tu_token_aqui
TESTMO_PROJECT_ID=1
```

---

## Uso del Agente

### Modo 1: Consulta y Ejecución Directa desde Testmo (Opción B)
```bash
# Modo real con API de Testmo
python run_agent.py --testmo-case 101

# Modo simulación (Mock) para pruebas locales sin credenciales
python run_agent.py --testmo-case 101 --mock
```

### Modo 2: Ejecución de Manual Local (Markdown o JSON)
```bash
python run_agent.py --manual examples/manual_login_pagos.md
python run_agent.py --manual examples/manual_login_pagos.json
```

---

## Pruebas Automatizadas
Para ejecutar la suite completa de pruebas:
```bash
pytest
```
