from atestgent.models import (
    Evidence,
    EvidenceType,
    ExecutionStatus,
    StepExecutionResult,
    TestCase,
    TestExecutionSummary,
    TestManual,
    TestStep,
)


def test_test_step_creation():
    step = TestStep(
        step_number=1,
        action="Abrir la aplicacion e ingresar credenciales",
        test_data="user=admin, pass=secret",
        expected_result="Pantalla principal visible",
    )
    assert step.step_number == 1
    assert step.action == "Abrir la aplicacion e ingresar credenciales"
    assert step.expected_result == "Pantalla principal visible"


def test_test_case_and_manual_hierarchy():
    step1 = TestStep(
        step_number=1,
        action="Navegar al modulo de pagos",
        expected_result="Formulario de pago desplegado",
    )
    step2 = TestStep(
        step_number=2,
        action="Ingresar numero de tarjeta valido y hacer clic en pagar",
        test_data="4111222233334444",
        expected_result="Mensaje de confirmacion de transaccion exitosa",
    )
    tc = TestCase(
        id="TC-PAY-01",
        title="Pago con tarjeta valida",
        preconditions=["Usuario autenticado", "Saldo disponible"],
        steps=[step1, step2],
    )
    manual = TestManual(
        id="MAN-PAY-2026",
        title="Manual de Pruebas de Pagos",
        version="2.1",
        test_cases=[tc],
    )

    assert len(manual.test_cases) == 1
    assert manual.test_cases[0].steps[1].step_number == 2


def test_step_execution_result_with_evidence():
    evidence = Evidence(
        id="EVD-001",
        type=EvidenceType.SCREENSHOT,
        file_path="executions/run_1/tc_01/step_1/screenshot.png",
        description="Captura del formulario con exito",
    )
    result = StepExecutionResult(
        step_number=1,
        status=ExecutionStatus.PASSED,
        actual_result="Formulario procesado correctamente con ID 9981",
        evidences=[evidence],
    )

    assert result.status == ExecutionStatus.PASSED
    assert len(result.evidences) == 1
    assert result.evidences[0].type == EvidenceType.SCREENSHOT


def test_test_execution_summary():
    step_res = StepExecutionResult(
        step_number=1,
        status=ExecutionStatus.PASSED,
        actual_result="Paso 1 verificado",
    )
    summary = TestExecutionSummary(
        execution_id="EXEC-20261221-001",
        test_case_id="TC-01",
        overall_status=ExecutionStatus.PASSED,
        step_results=[step_res],
    )

    assert summary.execution_id == "EXEC-20261221-001"
    assert summary.overall_status == ExecutionStatus.PASSED
    assert len(summary.step_results) == 1
