from abc import ABC, abstractmethod
from typing import List, Optional
from pydantic import BaseModel, Field
from atestgent.models import EvidenceType, ExecutionStatus, TestStep


class StepExecutionData(BaseModel):
    status: ExecutionStatus = ExecutionStatus.PASSED
    actual_result: str = Field(..., description="Resultado verificado en la ejecucion")
    log_content: Optional[str] = None
    screenshot_bytes: Optional[bytes] = None
    comment: Optional[str] = None


class BaseStepExecutor(ABC):
    """Interfaz base para la ejecucion o evaluacion de un paso de prueba."""

    @abstractmethod
    def execute(self, step: TestStep) -> StepExecutionData:
        pass


class DefaultStepExecutor(BaseStepExecutor):
    """Ejecutor por defecto que procesa la accion y genera evidencias simuladas de log y captura."""

    def __init__(self, simulate_failure_at_step: Optional[int] = None):
        self.simulate_failure_at_step = simulate_failure_at_step

    def execute(self, step: TestStep) -> StepExecutionData:
        if self.simulate_failure_at_step == step.step_number:
            return StepExecutionData(
                status=ExecutionStatus.FAILED,
                actual_result=f"Discrepancia detectada en paso {step.step_number}: No coincide con resultado esperado '{step.expected_result}'",
                log_content=f"[ERROR] Fallo al ejecutar: {step.action}\nDetalle: Elemento no interactuable o timeout.",
                screenshot_bytes=b"\x89PNG\r\n\x1a\nFALTA_ELEMENTO_SCREENSHOT",
                comment="Fallo registrado durante la ejecucion automatizada",
            )

        return StepExecutionData(
            status=ExecutionStatus.PASSED,
            actual_result=f"Paso {step.step_number} completado satisfactoriamente: '{step.expected_result}' verificado.",
            log_content=f"[INFO] Ejecutando: {step.action}\n[INFO] Datos: {step.test_data or 'N/A'}\n[SUCCESS] Resultado confirmado.",
            screenshot_bytes=b"\x89PNG\r\n\x1a\nSUCCESS_EVIDENCE_IMAGE",
            comment="Paso superado exitosamente",
        )
