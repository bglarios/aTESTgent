# Especificación Técnica - Fase 5: Motor del Agente Orquestador (`TestAgentRunner`)

## 1. Propósito y Responsabilidades
El `TestAgentRunner` es el núcleo inteligente del agente. Une todos los módulos desarrollados:
1. **Conexión con Testmo (Opción B):** Obtiene el caso de prueba y sus pasos directamente de Testmo usando `TestmoAdapter`.
2. **Ciclo de Ejecución:** Itera secuencialmente por cada paso (`TestStep`).
3. **Generación de Evidencias:** Utiliza `EvidenceManager` para registrar capturas de pantalla, logs y payloads de cada paso.
4. **Sincronización en Tiempo Real:** Actualiza el estado del paso y sube las evidencias directamente a Testmo.
5. **Consolidación:** Cierra el Test Run con el estado global verificado.

---

## 2. Flujo de Ejecución del Agente

```
  [TestAgentRunner.run_testmo_case(case_id="101")]
                       │
                       ▼
         adapter.get_test_case(case_id)
                       │ (Obtiene pasos: Acción + Esperado)
                       ▼
        adapter.create_execution(case_id)
                       │ (Abre Test Run en Testmo)
                       ▼
    ┌───> Bucle: Para cada TestStep en TestCase
    │                  │
    │                  ▼
    │     1. Ejecutar acción del paso
    │     2. Capturar resultado real y evidencias
    │     3. evidence_manager.save_...()
    │     4. adapter.record_step_result(step_res)
    │     5. adapter.upload_step_evidence(evd)
    └─── Siguiente paso (o break si falla crítico)
                       │
                       ▼
        adapter.finish_execution(overall_status)
                       │
                       ▼
           [TestExecutionSummary]
```

---

## 3. Modelo de Ejecutor de Pasos (`StepExecutor`)
Para permitir que el agente evalúe pasos reales (llamadas web/API, comandos del sistema o validaciones):
- `StepExecutor`: Interfaz que recibe un `TestStep` y retorna `actual_result`, `status` y rutas de evidencias generadas.
- `DefaultStepExecutor`: Ejecutor base que procesa el paso y genera automáticamente evidencias de log y captura.

---

## 4. Criterios de Aceptación
1. Integración fluida entre `TestmoAdapter`, `EvidenceManager` y `TestAgentRunner`.
2. Registro paso a paso garantizado: si un paso falla, queda registrado como `FAILED` con su evidencia y comentario exacto.
3. Cobertura completa con pruebas unitarias y de integración en `pytest`.
