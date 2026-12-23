from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field


class ExecutionStatus(str, Enum):
    PASSED = "PASSED"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"
    SKIPPED = "SKIPPED"
    PENDING = "PENDING"


class EvidenceType(str, Enum):
    SCREENSHOT = "screenshot"
    LOG = "log"
    JSON_PAYLOAD = "json_payload"
    FILE = "file"
    TEXT = "text"


class Evidence(BaseModel):
    id: str
    type: EvidenceType
    file_path: str
    description: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class TestStep(BaseModel):
    __test__ = False
    step_number: int = Field(..., ge=1, description="Numero secuencial del paso")
    action: str = Field(..., description="Accion a ejecutar en este paso")
    test_data: Optional[str] = Field(None, description="Datos de prueba necesarios")
    expected_result: str = Field(..., description="Resultado esperado para el paso")


class TestCase(BaseModel):
    __test__ = False
    id: str = Field(..., description="Identificador unico del caso de prueba (ej. TC-001)")
    title: str = Field(..., description="Titulo o resumen del caso de prueba")
    description: str = Field("", description="Descripcion detallada o proposito")
    preconditions: List[str] = Field(default_factory=list, description="Precondiciones requeridas")
    steps: List[TestStep] = Field(default_factory=list, description="Secuencia de pasos de prueba")


class TestManual(BaseModel):
    __test__ = False
    id: str = Field(..., description="Identificador del manual de pruebas")
    title: str = Field(..., description="Titulo del manual")
    version: str = Field("1.0", description="Version del manual")
    test_cases: List[TestCase] = Field(default_factory=list, description="Casos de prueba contenidos")


class StepVerification(BaseModel):
    """Verificacion individual extraida de una linea del resultado esperado de un paso."""

    check: str = Field(..., description="Linea del resultado esperado evaluada")
    status: ExecutionStatus = ExecutionStatus.PENDING
    detail: str = Field("", description="Valor observado o motivo del resultado")


class StepExecutionResult(BaseModel):
    step_number: int = Field(..., ge=1)
    status: ExecutionStatus
    actual_result: str = Field(..., description="Resultado real obtenido en la ejecucion")
    evidences: List[Evidence] = Field(default_factory=list, description="Evidencias asociadas al paso")
    verifications: List[StepVerification] = Field(
        default_factory=list,
        description="Verificaciones individuales evaluadas del resultado esperado",
    )
    executed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    comment: Optional[str] = Field(None, description="Observaciones o notas adicionales")


class TestExecutionSummary(BaseModel):
    __test__ = False
    execution_id: str = Field(..., description="Identificador de la ejecucion en el gestor")
    test_case_id: str = Field(..., description="ID del caso de prueba ejecutado")
    overall_status: ExecutionStatus = Field(..., description="Estado consolidado del caso")
    step_results: List[StepExecutionResult] = Field(default_factory=list)
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None
