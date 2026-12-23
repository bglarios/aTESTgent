# OpenSpec - Documentación de Especificación y Diseño (SDD)

Este directorio contiene la documentación viva del proyecto basada en la metodología **Spec-Driven Development (SDD)**.

## Estructura de Documentos

- `01_especificacion_agente_pruebas.md`: Especificación funcional, técnica y arquitectura del Agente para el Objetivo 1 (Manual de Pruebas y Registro en Gestor de Pruebas).
- `02_plan_implementacion.md`: Planificación por fases, hitos, tareas y puntos de control/confirmación.
- `03` a `10`: Especificaciones técnicas por fase (modelos/entorno, parser, evidencias, adaptador, integración Testmo, motor runner, CLI/E2E, evidencias reales y adjuntos).
- `11_verificaciones_exhaustivas_y_fix_pasajeros.md`: Evolución — corrección del selector de pasajeros en Volotea, verificaciones por línea de resultado esperado, tabla de verificaciones en CLI y fail-fast.
- `12_seleccion_vuelos_endurecida.md`: Evolución — selección de vuelos endurecida: element handles, desempate por orden visual, marcador `v7-is-selected` como aserción post-click, evidencia auditable (horario del vuelo) y preselección automática de Volotea documentada.
- `13_aislamiento_contexto_por_caso.md`: Evolución — aislamiento total del navegador por caso de prueba: nuevo `BrowserContext` por TC (sesión/cookies/estado limpios), contrato `reset()` invocado por el runner antes de cada caso.
- `14_paso6_desglose_precio_y_emparejamiento_verificaciones.md`: Evolución — paso 6 de TC03 (botón TOTAL → desglose `v7-summary` con verificación de aritmética de precio y características cruzadas) y emparejamiento de verificaciones por keywords; pasos sin lógica fallan explícitamente.
- `15_evidencias_anotadas.md`: Evolución — evidencias anotadas: recuadro rojo + etiqueta `V{n}` sobre el/los elemento(s) del DOM que demuestran cada verificación; una imagen por paso; capturas intermedias empalmadas para elementos que salen del DOM al navegar.
- `evoluciones/`: Subcarpeta reservada para especificaciones de evoluciones futuras (incluyendo el **Segundo Objetivo** que se definirá más adelante).
