from atestgent.adapters import LocalMockTestManager, TestmoAdapter
from atestgent.core import DefaultStepExecutor, TestAgentRunner
from atestgent.evidence import EvidenceManager
from atestgent.models import ExecutionStatus, TestCase, TestManual, TestStep


def test_runner_executes_test_case_success(tmp_path):
    adapter = LocalMockTestManager(export_dir=tmp_path / "reports")
    evidence_mgr = EvidenceManager(base_dir=tmp_path / "executions")
    runner = TestAgentRunner(adapter=adapter, evidence_manager=evidence_mgr)

    step1 = TestStep(step_number=1, action="Abrir web", expected_result="Web abierta")
    step2 = TestStep(step_number=2, action="Login", expected_result="Dashboard visible")
    tc = TestCase(id="TC-01", title="Caso Exitoso", steps=[step1, step2])

    summary = runner.run_test_case(tc)

    assert summary.overall_status == ExecutionStatus.PASSED
    assert len(summary.step_results) == 2
    assert summary.step_results[0].status == ExecutionStatus.PASSED
    assert len(summary.step_results[0].evidences) == 2  # log + screenshot


def test_runner_executes_test_case_failure(tmp_path):
    adapter = LocalMockTestManager(export_dir=tmp_path / "reports")
    evidence_mgr = EvidenceManager(base_dir=tmp_path / "executions")
    # Simular fallo en el paso 2
    executor = DefaultStepExecutor(simulate_failure_at_step=2)
    runner = TestAgentRunner(adapter=adapter, evidence_manager=evidence_mgr, executor=executor)

    step1 = TestStep(step_number=1, action="Paso 1", expected_result="OK")
    step2 = TestStep(step_number=2, action="Paso 2 con error", expected_result="Debe fallar")
    tc = TestCase(id="TC-FAIL", title="Caso con Fallo", steps=[step1, step2])

    summary = runner.run_test_case(tc)

    assert summary.overall_status == ExecutionStatus.FAILED
    assert summary.step_results[0].status == ExecutionStatus.PASSED
    assert summary.step_results[1].status == ExecutionStatus.FAILED
    assert "Discrepancia detectada" in summary.step_results[1].actual_result


def test_runner_executes_testmo_case_option_b(tmp_path):
    # Testmo Adapter en mock_mode (Opción B)
    testmo_adapter = TestmoAdapter(
        base_url="https://empresa.testmo.net",
        api_key="testmo_fake_key",
        project_id="1",
        mock_mode=True,
    )
    evidence_mgr = EvidenceManager(base_dir=tmp_path / "executions")
    runner = TestAgentRunner(adapter=testmo_adapter, evidence_manager=evidence_mgr)

    # Consulta el caso directamente a Testmo y lo ejecuta
    summary = runner.run_testmo_case(case_id="101")

    assert summary.test_case_id == "101"
    assert summary.overall_status == ExecutionStatus.PASSED
    assert len(summary.step_results) == 3
    assert summary.step_results[0].step_number == 1
    assert summary.step_results[2].step_number == 3


def test_runner_executes_full_manual(tmp_path):
    adapter = LocalMockTestManager(export_dir=tmp_path / "reports")
    evidence_mgr = EvidenceManager(base_dir=tmp_path / "executions")
    runner = TestAgentRunner(adapter=adapter, evidence_manager=evidence_mgr)

    step = TestStep(step_number=1, action="Accion", expected_result="Resultado")
    tc1 = TestCase(id="TC-M1", title="Caso 1", steps=[step])
    tc2 = TestCase(id="TC-M2", title="Caso 2", steps=[step])
    manual = TestManual(id="MAN-01", title="Manual Completo", test_cases=[tc1, tc2])

    summaries = runner.run_test_manual(manual)

    assert len(summaries) == 2
    assert summaries[0].test_case_id == "TC-M1"
    assert summaries[1].test_case_id == "TC-M2"
    assert summaries[0].overall_status == ExecutionStatus.PASSED
