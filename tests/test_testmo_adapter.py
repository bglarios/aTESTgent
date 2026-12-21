from atestgent.adapters.testmo_adapter import TESTMO_STATUS_MAP, TestmoAdapter
from atestgent.models import Evidence, EvidenceType, ExecutionStatus, StepExecutionResult


def test_testmo_status_mapping():
    assert TESTMO_STATUS_MAP[ExecutionStatus.PASSED] == 2
    assert TESTMO_STATUS_MAP[ExecutionStatus.FAILED] == 3
    assert TESTMO_STATUS_MAP[ExecutionStatus.BLOCKED] == 5


def test_testmo_adapter_mock_mode(tmp_path):
    adapter = TestmoAdapter(
        base_url="https://ejemplo.testmo.net",
        api_key="testmo_fake_key",
        project_id="1",
        mock_mode=True,
    )

    # 1. Obtener caso desde Testmo (Opción B)
    tc = adapter.get_test_case(case_id="101")
    assert tc.id == "101"
    assert len(tc.steps) == 3
    assert tc.steps[0].step_number == 1
    assert "login" in tc.steps[0].action.lower()

    # 2. Crear ejecucion
    run_id = adapter.create_execution(summary="Ejecución Automatizada Testmo", test_case_ids=["101"])
    assert run_id.startswith("TESTMO-RUN-")

    # 3. Registrar pasos
    res1 = StepExecutionResult(
        step_number=1,
        status=ExecutionStatus.PASSED,
        actual_result="Pantalla de bienvenida visible con status 200",
    )
    res2 = StepExecutionResult(
        step_number=2,
        status=ExecutionStatus.PASSED,
        actual_result="Credenciales introducidas correctamente",
    )
    assert adapter.record_step_result(run_id, "101", res1) is True
    assert adapter.record_step_result(run_id, "101", res2) is True

    # 4. Adjuntar evidencia
    dummy_file = tmp_path / "screenshot.png"
    dummy_file.write_bytes(b"dummy image")
    evidence = Evidence(
        id="evd_testmo_01",
        type=EvidenceType.SCREENSHOT,
        file_path=str(dummy_file),
        description="Captura de login",
    )
    assert adapter.upload_step_evidence(run_id, "101", 1, evidence) is True

    # 5. Finalizar ejecucion
    summary = adapter.finish_execution(run_id, "101", ExecutionStatus.PASSED)
    assert summary.overall_status == ExecutionStatus.PASSED
    assert len(summary.step_results) == 2
    assert summary.step_results[0].step_number == 1
