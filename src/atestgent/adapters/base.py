from abc import ABC, abstractmethod
from typing import List, Optional
from atestgent.models import (
    Evidence,
    ExecutionStatus,
    StepExecutionResult,
    TestExecutionSummary,
)


class AdapterError(Exception):
    """Excepcion base para errores en los adaptadores del gestor de pruebas."""
    pass


class TestManagerAdapter(ABC):
    """Interfaz abstracta que desacopla al agente del gestor de pruebas subyacente."""

    __test__ = False

    @abstractmethod
    def create_execution(self, summary: str, test_case_ids: List[str]) -> str:
        """Crea una nueva ejecucion (Test Run) y retorna su identificador unico."""
        pass

    @abstractmethod
    def record_step_result(
        self, execution_id: str, test_case_id: str, step_result: StepExecutionResult
    ) -> bool:
        """Registra el resultado de un paso individual en el gestor de pruebas."""
        pass

    @abstractmethod
    def upload_step_evidence(
        self, execution_id: str, test_case_id: str, step_number: int, evidence: Evidence
    ) -> bool:
        """Sube o adjunta una evidencia al paso especificado."""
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
    def get_execution_summary(
        self, execution_id: str, test_case_id: str
    ) -> Optional[TestExecutionSummary]:
        """Recupera el estado consolidado de la ejecucion."""
        pass
