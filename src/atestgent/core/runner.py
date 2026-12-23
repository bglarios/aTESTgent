import re
from typing import List, Optional
from atestgent.adapters.base import TestManagerAdapter
from atestgent.core.executor import BaseStepExecutor, DefaultStepExecutor
from atestgent.evidence import EvidenceManager
from atestgent.models import (
    Evidence,
    EvidenceType,
    ExecutionStatus,
    StepExecutionResult,
    TestCase,
    TestExecutionSummary,
    TestManual,
)


class TestAgentRunner:
    """Motor orquestador del agente que ejecuta pruebas, captura evidencias y reporta a Testmo."""

    __test__ = False

    def __init__(
        self,
        adapter: TestManagerAdapter,
        evidence_manager: Optional[EvidenceManager] = None,
        executor: Optional[BaseStepExecutor] = None,
    ):
        self.adapter = adapter
        self.evidence_manager = evidence_manager or EvidenceManager()
        self.executor = executor or DefaultStepExecutor()

    @staticmethod
    def _case_folder_name(test_case: TestCase) -> str:
        """Deriva el nombre de carpeta de evidencias desde el titulo corto del caso.

        Ejemplo: 'TC01_Seleccion de vuelos' -> 'TC01'. Si el primer token no
        parece un codigo de caso (letras+digitos, ej. TC01, TC-001), se usa el ID.
        """
        if test_case.title:
            short = re.split(r"[_\s]", test_case.title.strip(), maxsplit=1)[0]
            if re.match(r"^[A-Za-z]{0,6}-?\d", short):
                return short
        return str(test_case.id)

    def run_test_case(
        self, test_case: TestCase, execution_id: Optional[str] = None
    ) -> TestExecutionSummary:
        """Ejecuta un caso de prueba paso a paso, guardando evidencias y notificando al gestor."""
        run_id = execution_id or self.adapter.create_execution(
            summary=f"Ejecución de {test_case.id}: {test_case.title}",
            test_case_ids=[test_case.id],
        )

        step_results: List[StepExecutionResult] = []
        has_failure = False
        has_blocked = False

        # Las evidencias se agrupan por el titulo corto del caso (ej. TC01)
        evidence_folder = self._case_folder_name(test_case)

        # Aislamiento por caso: si el executor soporta reset(), se invoca antes
        # de empezar (en el executor de navegador crea un contexto nuevo limpio)
        reset = getattr(self.executor, "reset", None)
        if callable(reset):
            reset()

        for step in test_case.steps:
            # 1. Ejecutar el paso mediante el executor
            exec_data = self.executor.execute(step)

            # 2. Guardar evidencias locales y recolectar objetos Evidence
            evidences: List[Evidence] = []

            if exec_data.log_content:
                log_evd = self.evidence_manager.save_text_evidence(
                    execution_id=run_id,
                    test_case_id=evidence_folder,
                    step_number=step.step_number,
                    content=exec_data.log_content,
                    filename=f"step_{step.step_number}_log.txt",
                    description=f"Registro de ejecucion paso {step.step_number}",
                    evidence_type=EvidenceType.LOG,
                )
                evidences.append(log_evd)

            if exec_data.screenshot_bytes:
                img_evd = self.evidence_manager.save_bytes_evidence(
                    execution_id=run_id,
                    test_case_id=evidence_folder,
                    step_number=step.step_number,
                    data=exec_data.screenshot_bytes,
                    filename=f"step_{step.step_number}_screenshot.png",
                    description=f"Captura de pantalla paso {step.step_number}",
                    evidence_type=EvidenceType.SCREENSHOT,
                )
                evidences.append(img_evd)

            # 3. Construir resultado del paso
            step_result = StepExecutionResult(
                step_number=step.step_number,
                status=exec_data.status,
                actual_result=exec_data.actual_result,
                evidences=evidences,
                verifications=exec_data.verifications,
                comment=exec_data.comment,
            )
            step_results.append(step_result)

            # 4. Registrar resultado de paso en el adaptador / Testmo
            self.adapter.record_step_result(run_id, test_case.id, step_result)

            # 5. Cargar evidencias asociadas al paso en el gestor
            for evd in evidences:
                self.adapter.upload_step_evidence(run_id, test_case.id, step.step_number, evd)

            if exec_data.status == ExecutionStatus.FAILED:
                has_failure = True
                # Fail-fast: la ejecucion se detiene en la primera verificacion fallida
                break
            elif exec_data.status == ExecutionStatus.BLOCKED:
                has_blocked = True

        # 6. Calcular estado consolidado
        if has_failure:
            overall_status = ExecutionStatus.FAILED
        elif has_blocked:
            overall_status = ExecutionStatus.BLOCKED
        elif all(s.status == ExecutionStatus.PASSED for s in step_results):
            overall_status = ExecutionStatus.PASSED
        else:
            overall_status = ExecutionStatus.SKIPPED

        # 7. Finalizar ejecucion en el gestor de pruebas
        summary = self.adapter.finish_execution(
            execution_id=run_id,
            test_case_id=test_case.id,
            overall_status=overall_status,
            comment=f"Ejecucion concluida con estado {overall_status.value}. Pasos ejecutados: {len(step_results)}",
        )
        return summary

    def run_testmo_case(
        self, case_id: str | int, execution_id: Optional[str] = None
    ) -> TestExecutionSummary:
        """Flujo Opción B: Obtiene el caso desde Testmo por API y lo ejecuta paso a paso."""
        if not hasattr(self.adapter, "get_test_case"):
            raise NotImplementedError(
                f"El adaptador {type(self.adapter).__name__} no soporta consulta directa de casos get_test_case."
            )

        # Consultar caso en Testmo
        tc = self.adapter.get_test_case(case_id)
        return self.run_test_case(test_case=tc, execution_id=execution_id)

    def run_test_manual(self, manual: TestManual) -> List[TestExecutionSummary]:
        """Ejecuta todos los casos contenidos en un manual de pruebas."""
        tc_ids = [tc.id for tc in manual.test_cases]
        run_id = self.adapter.create_execution(
            summary=f"Ejecución del Manual: {manual.title} (v{manual.version})",
            test_case_ids=tc_ids,
        )

        summaries: List[TestExecutionSummary] = []
        for tc in manual.test_cases:
            summary = self.run_test_case(test_case=tc, execution_id=run_id)
            summaries.append(summary)

        return summaries
