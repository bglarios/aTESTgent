# Especificación Técnica - Fase 6: Punto de Entrada CLI y Validación E2E

## 1. Propósito
Proporcionar una interfaz de línea de comandos (CLI) limpia y directa (`run_agent.py`) para que el usuario pueda interactuar con el agente fácilmente, ya sea consultando casos desde Testmo (Opción B) o procesando manuales locales (Opción A).

---

## 2. Comandos de Uso del Agente

### Modo 1: Consulta y Ejecución desde Testmo (Opción B)
```bash
# Modo real (utiliza variables de entorno TESTMO_URL, TESTMO_API_KEY, TESTMO_PROJECT_ID)
python run_agent.py --testmo-case 101

# Modo simulación/mock (para pruebas locales y verificación de arquitectura)
python run_agent.py --testmo-case 101 --mock
```

### Modo 2: Procesamiento de Manual de Pruebas Local (Opción A)
```bash
python run_agent.py --manual examples/manual_login_pagos.md
python run_agent.py --manual examples/manual_login_pagos.json
```

---

## 3. Salida en Terminal
El agente genera una traza visual estructurada en consola:
- Nombre y propósito del caso de prueba.
- Precondiciones verificadas.
- Desglose paso a paso:
  - `[PASSED]` o `[FAILED]`
  - Acción ejecutada.
  - Resultado real obtenido.
  - Evidencias capturadas (capturas de pantalla, logs).
- Resumen final consolidado de la ejecución.

---

## 4. Validación y Cierre de Objetivo 1
- Prueba End-to-End ejecutada satisfactoriamente.
- Subida de evidencias y resultados verificada.
- Registro en Git y sincronización con GitHub.
