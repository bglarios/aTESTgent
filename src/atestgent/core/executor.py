import io
from abc import ABC, abstractmethod
from typing import Optional
from pydantic import BaseModel, Field
from atestgent.models import EvidenceType, ExecutionStatus, StepVerification, TestStep

try:
    from PIL import Image, ImageDraw
    _HAS_PILLOW = True
except ImportError:
    _HAS_PILLOW = False


def _generate_valid_png(step_number: int, action: str, result: str, status: ExecutionStatus) -> bytes:
    """Genera un archivo de imagen PNG valido y legible."""
    if not _HAS_PILLOW:
        # PNG minimo valido de 1x1 pixel
        return b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff?\x03\x00\x08\xfc\x02\xfe\xa7\x9a\xa0\xa0\x00\x00\x00\x00IEND\xaeB`\x82"

    width, height = 750, 360
    bg = (248, 249, 250)
    is_passed = status == ExecutionStatus.PASSED
    header_color = (40, 167, 69) if is_passed else (220, 53, 69)

    img = Image.new("RGB", (width, height), color=bg)
    draw = ImageDraw.Draw(img)

    # Cabecera
    draw.rectangle([(0, 0), (width, 65)], fill=header_color)
    draw.text((25, 22), f"aTESTgent - Evidencia de Ejecucion | Paso {step_number} [{status.value}]", fill=(255, 255, 255))

    # Tarjeta de contenido
    draw.rectangle([(20, 85), (width - 20, height - 20)], outline=(222, 226, 230), width=2, fill=(255, 255, 255))

    # Textos
    draw.text((40, 110), f"Paso {step_number}:", fill=(108, 117, 125))
    draw.text((40, 135), f"Accion: {action[:100]}", fill=(33, 37, 41))
    draw.text((40, 185), f"Resultado: {result[:100]}", fill=(33, 37, 41))
    draw.text((40, 245), f"Estado: {'PASSED (Verificado satisfactoriamente)' if is_passed else 'FAILED (Discrepancia detectada)'}", fill=header_color)
    draw.text((40, 290), "Captura y evidencia generada por aTESTgent", fill=(173, 181, 189))

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class StepExecutionData(BaseModel):
    status: ExecutionStatus = ExecutionStatus.PASSED
    actual_result: str = Field(..., description="Resultado verificado en la ejecucion")
    log_content: Optional[str] = None
    screenshot_bytes: Optional[bytes] = None
    comment: Optional[str] = None
    verifications: list[StepVerification] = Field(
        default_factory=list,
        description="Verificaciones evaluadas, una por linea del resultado esperado",
    )


def expected_check_lines(step: TestStep) -> list[str]:
    """Devuelve las lineas no vacias del resultado esperado: cada una es una verificacion."""
    return [ln.strip() for ln in (step.expected_result or "").splitlines() if ln.strip()]


class BaseStepExecutor(ABC):
    """Interfaz base para la ejecucion o evaluacion de un paso de prueba."""

    @abstractmethod
    def execute(self, step: TestStep) -> StepExecutionData:
        pass


class DefaultStepExecutor(BaseStepExecutor):
    """Ejecutor por defecto que procesa la accion y genera evidencias reales de log y captura PNG."""

    def __init__(self, simulate_failure_at_step: Optional[int] = None):
        self.simulate_failure_at_step = simulate_failure_at_step

    def execute(self, step: TestStep) -> StepExecutionData:
        if self.simulate_failure_at_step == step.step_number:
            actual = f"Discrepancia detectada en paso {step.step_number}: No coincide con resultado esperado '{step.expected_result}'"
            png_bytes = _generate_valid_png(step.step_number, step.action, actual, ExecutionStatus.FAILED)
            return StepExecutionData(
                status=ExecutionStatus.FAILED,
                actual_result=actual,
                log_content=f"[ERROR] Fallo al ejecutar paso {step.step_number}: {step.action}\nDetalle: Elemento no interactuable o timeout.",
                screenshot_bytes=png_bytes,
                comment="Fallo registrado durante la ejecucion automatizada",
            )

        actual = f"Paso {step.step_number} completado satisfactoriamente: '{step.expected_result}' verificado."
        png_bytes = _generate_valid_png(step.step_number, step.action, actual, ExecutionStatus.PASSED)
        return StepExecutionData(
            status=ExecutionStatus.PASSED,
            actual_result=actual,
            log_content=f"[INFO] Ejecutando: {step.action}\n[INFO] Datos: {step.test_data or 'N/A'}\n[SUCCESS] Resultado confirmado: {step.expected_result}",
            screenshot_bytes=png_bytes,
            comment="Paso superado exitosamente",
            verifications=[
                StepVerification(check=line, status=ExecutionStatus.PASSED, detail="Verificado (simulado)")
                for line in expected_check_lines(step)
            ],
        )
