import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional
from atestgent.adapters.base import AdapterError, TestManagerAdapter
from atestgent.models import (
    Evidence,
    ExecutionStatus,
    StepExecutionResult,
    TestExecutionSummary,
)


class LocalMockTestManager(TestManagerAdapter):
    """Gestor de pruebas simulado local en memoria y persistible en JSON para pruebas y CI/CD."""

    def __init__(self, export_dir: Optional[str | Path] = None):
        self.export_dir = Path(export_dir) if export_dir else None
        # Estructura: self._runs[execution_id][test_case_id] = TestExecutionSummary
        self._runs: Dict[str, Dict[str, TestExecutionSummary]] = {}
        self._summaries: Dict[str, str] = {}

    def create_execution(self, summary: str, test_case_ids: List[str]) -> str:
        exec_id = f"EXEC-MOCK-{uuid.uuid4().hex[:8].upper()}"
        self._summaries[exec_id] = summary
        self._runs[exec_id] = {}

        for tc_id in test_case_ids:
            self._runs[exec_id][tc_id] = TestExecutionSummary(
                execution_id=exec_id,
                test_case_id=tc_id,
                overall_status=ExecutionStatus.PENDING,
                step_results=[],
                started_at=datetime.now(timezone.utc),
            )

        self._export_state(exec_id)
        return exec_id

    def record_step_result(
        self, execution_id: str, test_case_id: str, step_result: StepExecutionResult
    ) -> bool:
        if execution_id not in self._runs:
            raise AdapterError(f"Ejecucion no encontrada: {execution_id}")

        if test_case_id not in self._runs[execution_id]:
            self._runs[execution_id][test_case_id] = TestExecutionSummary(
                execution_id=execution_id,
                test_case_id=test_case_id,
                overall_status=ExecutionStatus.PENDING,
                step_results=[],
            )

        exec_summary = self._runs[execution_id][test_case_id]

        # Reemplazar paso si ya existia o agregarlo
        existing_idx = next(
            (i for i, r in enumerate(exec_summary.step_results) if r.step_number == step_result.step_number),
            None,
        )
        if existing_idx is not None:
            exec_summary.step_results[existing_idx] = step_result
        else:
            exec_summary.step_results.append(step_result)

        # Ordenar pasos por numero
        exec_summary.step_results.sort(key=lambda s: s.step_number)

        self._export_state(execution_id)
        return True

    def upload_step_evidence(
        self, execution_id: str, test_case_id: str, step_number: int, evidence: Evidence
    ) -> bool:
        if execution_id not in self._runs or test_case_id not in self._runs[execution_id]:
            raise AdapterError(f"Caso {test_case_id} no encontrado en ejecucion {execution_id}")

        exec_summary = self._runs[execution_id][test_case_id]
        step = next((s for s in exec_summary.step_results if s.step_number == step_number), None)

        if not step:
            raise AdapterError(f"El paso {step_number} aun no ha sido registrado para asociar evidencia.")

        if evidence.id not in {e.id for e in step.evidences}:
            step.evidences.append(evidence)
        self._export_state(execution_id)
        return True

    def finish_execution(
        self,
        execution_id: str,
        test_case_id: str,
        overall_status: ExecutionStatus,
        comment: Optional[str] = None,
    ) -> TestExecutionSummary:
        if execution_id not in self._runs or test_case_id not in self._runs[execution_id]:
            raise AdapterError(f"Caso {test_case_id} no encontrado en ejecucion {execution_id}")

        exec_summary = self._runs[execution_id][test_case_id]
        exec_summary.overall_status = overall_status
        exec_summary.completed_at = datetime.now(timezone.utc)

        self._export_state(execution_id)
        return exec_summary

    def get_execution_summary(
        self, execution_id: str, test_case_id: str
    ) -> Optional[TestExecutionSummary]:
        return self._runs.get(execution_id, {}).get(test_case_id)

    def _export_state(self, execution_id: str) -> None:
        if not self.export_dir:
            return

        self.export_dir.mkdir(parents=True, exist_ok=True)
        report_path = self.export_dir / f"{execution_id}.json"

        data = {
            "execution_id": execution_id,
            "summary": self._summaries.get(execution_id, ""),
            "test_cases": {
                tc_id: summary.model_dump(mode="json")
                for tc_id, summary in self._runs[execution_id].items()
            },
        }
        report_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
