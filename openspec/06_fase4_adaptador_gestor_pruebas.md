# Especificación Técnica - Fase 4: Adaptador del Gestor de Pruebas

## 1. Propósito
El módulo de adaptadores implementa el **Patrón Adaptador** para desacoplar el motor del agente de las APIs de los gestores de prueba comerciales (como Jira/Xray, TestRail, Zephyr, Azure DevOps Test Plans). 

Esto permite que el agente opere de forma idéntica sin importar la herramienta de QA de destino.

---

## 2. Interfaz Abstracta `TestManagerAdapter`

```python
class TestManagerAdapter(ABC):
    @abstractmethod
    def create_execution(self, summary: str, test_case_ids: List[str]) -> str:
        """Abre una nueva ejecucion / Test Run y devuelve su ID."""
        pass

    @abstractmethod
    def record_step_result(self, execution_id: str, test_case_id: str, step_result: StepExecutionResult) -> bool:
        """Registra el resultado de un paso individual (Pass, Fail, Blocked, etc.)."""
        pass

    @abstractmethod
    def upload_step_evidence(self, execution_id: str, test_case_id: str, step_number: int, evidence: Evidence) -> bool:
        """Sube o vincula un artefacto de evidencia al paso especificado."""
        pass

    @abstractmethod
    def finish_execution(
        self,
        execution_id: str,
        test_case_id: str,
        overall_status: ExecutionStatus,
        comment: Optional[str] = None,
    ) -> TestExecutionSummary:
        """Consolida y cierra la ejecucion del caso de prueba."""
        pass

    @abstractmethod
    def get_execution_summary(self, execution_id: str, test_case_id: str) -> Optional[TestExecutionSummary]:
        """Obtiene el resumen actual de la ejecucion registrada."""
        pass
```

---

## 3. Implementaciones en Fase 4

### 3.1. `LocalMockTestManager`
- Simula fielmente un gestor de pruebas sin requerir conexión de red ni credenciales externas.
- Guarda el estado en memoria y genera reportes de ejecución en JSON para auditoría.
- Permite validar el flujo completo de registro paso a paso y carga de evidencias en entornos locales y CI/CD.

### 3.2. `GenericHttpTestManager` (Esqueleto Conector REST)
- Proporciona una base extensible para enviar peticiones HTTP POST/PUT con tokens de autenticación (Bearer/API Key) a gestores reales como Jira/Xray o TestRail.

---

## 4. Criterios de Aceptación
1. Registro atómico y secuencial de resultados paso a paso.
2. Asociación de evidencias múltiples a pasos específicos.
3. Consolidación del estado general (`PASSED` si todos pasan, `FAILED` si al menos uno falla).
4. Cobertura de pruebas unitarias al 100% de las operaciones del adaptador.
