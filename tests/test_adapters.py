from pathlib import Path
import pytest
from atestgent.adapters import AdapterError, LocalMockTestManager
from atestgent.models import (
    Evidence,
    EvidenceType,
    ExecutionStatus,
    StepExecutionResult,
)


def test_mock_adapter_lifecycle(tmp_path):
    adapter = LocalMockTestManager(export_dir=tmp_path)

    # 1. Crear ejecucion
    exec_id = adapter.create_execution(
        summary="Test Run de Validación de Login",
        test_case_ids=["TC-01", "TC-02"],
    )
    assert exec_id.startswith("EXEC-MOCK-")

    # 2. Registrar paso 1
    step1_res = StepExecutionResult(
        step_number=1,
        status=ExecutionStatus.PASSED,
        actual_result="Pantalla de login visible",
    )
    assert adapter.record_step_result(exec_id, "TC-01", step1_res) is True

    # 3. Adjuntar evidencia al paso 1
    evidence = Evidence(
        id="evd_test_01",
        type=EvidenceType.SCREENSHOT,
        file_path="executions/screenshot.png",
        description="Pantalla inicial",
    )
    assert adapter.upload_step_evidence(exec_id, "TC-01", 1, evidence) is True

    # 4. Registrar paso 2
    step2_res = StepExecutionResult(
        step_number=2,
        status=ExecutionStatus.PASSED,
        actual_result="Sesion iniciada",
    )
    adapter.record_step_result(exec_id, "TC-01", step2_res)

    # 5. Finalizar ejecucion
    summary = adapter.finish_execution(exec_id, "TC-01", ExecutionStatus.PASSED)
    assert summary.overall_status == ExecutionStatus.PASSED
    assert len(summary.step_results) == 2
    assert len(summary.step_results[0].evidences) == 1

    # 6. Verificar persistencia en archivo JSON exportado
    export_file = tmp_path / f"{exec_id}.json"
    assert export_file.exists()
    content = export_file.read_text(encoding="utf-8")
    assert "TC-01" in content
    assert "evd_test_01" in content


def test_mock_adapter_unknown_execution():
    adapter = LocalMockTestManager()
    with pytest.raises(AdapterError, match="Ejecucion no encontrada"):
        adapter.record_step_result(
            "EXEC-INVALID",
            "TC-01",
            StepExecutionResult(
                step_number=1,
                status=ExecutionStatus.PASSED,
                actual_result="ok",
            ),
        )


def test_mock_adapter_evidence_for_unrecorded_step():
    adapter = LocalMockTestManager()
    exec_id = adapter.create_execution("Run", ["TC-01"])
    evidence = Evidence(
        id="evd_02",
        type=EvidenceType.LOG,
        file_path="log.txt",
    )
    with pytest.raises(AdapterError, match="aun no ha sido registrado"):
        adapter.upload_step_evidence(exec_id, "TC-01", step_number=99, evidence=evidence)
