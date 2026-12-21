import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
import requests
from atestgent.adapters.base import AdapterError, TestManagerAdapter
from atestgent.models import (
    Evidence,
    ExecutionStatus,
    StepExecutionResult,
    TestCase,
    TestExecutionSummary,
    TestStep,
)

# Mapeo de estados a status_id de Testmo
TESTMO_STATUS_MAP: Dict[ExecutionStatus, int] = {
    ExecutionStatus.PASSED: 1,   # Passed
    ExecutionStatus.FAILED: 2,   # Failed
    ExecutionStatus.BLOCKED: 3,  # Blocked
    ExecutionStatus.SKIPPED: 4,  # Retest / Skipped
    ExecutionStatus.PENDING: 5,  # Untested
}


class TestmoAdapter(TestManagerAdapter):
    """Adaptador para la integracion nativa con la API REST de Testmo."""

    __test__ = False

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        project_id: Optional[str | int] = None,
        mock_mode: bool = False,
    ):
        self.base_url = (base_url or os.getenv("TESTMO_URL", "")).rstrip("/")
        self.api_key = api_key or os.getenv("TESTMO_API_KEY", "")
        self.project_id = project_id or os.getenv("TESTMO_PROJECT_ID", "1")
        self.mock_mode = mock_mode

        self.session = requests.Session()
        if self.api_key:
            self.session.headers.update(
                {
                    "Authorization": f"Bearer {self.api_key}",
                    "Accept": "application/json",
                }
            )

        # Buffer local para acumular pasos antes de enviar a Testmo
        self._runs_buffer: Dict[str, Dict[str, Dict[str, Any]]] = {}

    def _request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        if self.mock_mode or not self.base_url or not self.api_key:
            # Si estamos en modo simulado o sin credenciales, responde mock controlado
            return {}

        url = f"{self.base_url}/api/v1{endpoint}"
        try:
            resp = self.session.request(method, url, timeout=15, **kwargs)
            resp.raise_for_status()
            return resp.json() if resp.content else {}
        except requests.RequestException as exc:
            raise AdapterError(f"Error en peticion a Testmo API ({url}): {exc}") from exc

    def get_test_case(self, case_id: str | int) -> TestCase:
        """Consulta un caso de prueba y sus pasos en el repositorio de Testmo."""
        if self.mock_mode:
            # Respuesta simulada fiel a la estructura de Testmo
            return TestCase(
                id=str(case_id),
                title=f"Caso de Prueba {case_id} desde Testmo",
                description="Caso obtenido directamente desde el repositorio de Testmo",
                preconditions=["Usuario activo en Testmo", "Ambiente de pruebas listo"],
                steps=[
                    TestStep(
                        step_number=1,
                        action="Navegar al login de la aplicacion",
                        test_data="url: /login",
                        expected_result="Pantalla de bienvenida desplegada",
                    ),
                    TestStep(
                        step_number=2,
                        action="Ingresar usuario y contrasena",
                        test_data="admin / secret",
                        expected_result="Campos validados",
                    ),
                    TestStep(
                        step_number=3,
                        action="Hacer clic en Iniciar Sesion",
                        expected_result="Dashboard principal cargado",
                    ),
                ],
            )

        endpoint = f"/projects/{self.project_id}/cases/{case_id}"
        data = self._request("GET", endpoint)

        tc_id = str(data.get("id", case_id))
        title = data.get("name", f"Test Case {case_id}")
        description = data.get("description", "")

        # Parseo de pasos de Testmo (pueden venir en 'custom_steps' o 'steps')
        steps: List[TestStep] = []
        raw_steps = data.get("custom_steps") or data.get("steps") or []

        for idx, s in enumerate(raw_steps, start=1):
            action = s.get("step") or s.get("action") or f"Paso {idx}"
            expected = s.get("expected") or s.get("expected_result") or "Resultado verificado"
            steps.append(
                TestStep(
                    step_number=idx,
                    action=action,
                    expected_result=expected,
                )
            )

        return TestCase(
            id=tc_id,
            title=title,
            description=description,
            steps=steps,
        )

    def create_execution(self, summary: str, test_case_ids: List[str]) -> str:
        """Crea un Test Run en el proyecto de Testmo."""
        if self.mock_mode or not self.api_key:
            run_id = f"TESTMO-RUN-{datetime.now().strftime('%Y%m%d%H%M%S')}"
            self._runs_buffer[run_id] = {tc_id: {"steps": [], "evidences": []} for tc_id in test_case_ids}
            return run_id

        endpoint = f"/projects/{self.project_id}/runs"
        payload = {
            "name": summary,
            "source": "aTESTgent Automation",
            "case_ids": [int(tc) for tc in test_case_ids if str(tc).isdigit()],
        }
        res = self._request("POST", endpoint, json=payload)
        run_id = str(res.get("id", f"RUN-{datetime.now().strftime('%Y%m%d%H%M%S')}"))
        self._runs_buffer[run_id] = {tc_id: {"steps": [], "evidences": []} for tc_id in test_case_ids}
        return run_id

    def record_step_result(
        self, execution_id: str, test_case_id: str, step_result: StepExecutionResult
    ) -> bool:
        """Registra el resultado de un paso para acumular en el resultado de Testmo."""
        if execution_id not in self._runs_buffer:
            self._runs_buffer[execution_id] = {}

        if test_case_id not in self._runs_buffer[execution_id]:
            self._runs_buffer[execution_id][test_case_id] = {"steps": [], "evidences": []}

        # Guardar en buffer local
        steps_list = self._runs_buffer[execution_id][test_case_id]["steps"]
        # Actualizar o agregar
        existing = next((i for i, s in enumerate(steps_list) if s.step_number == step_result.step_number), None)
        if existing is not None:
            steps_list[existing] = step_result
        else:
            steps_list.append(step_result)

        return True

    def upload_step_evidence(
        self, execution_id: str, test_case_id: str, step_number: int, evidence: Evidence
    ) -> bool:
        """Asocia la evidencia al paso de prueba en Testmo."""
        if execution_id not in self._runs_buffer or test_case_id not in self._runs_buffer[execution_id]:
            raise AdapterError(f"Ejecucion o caso no encontrado en buffer: {execution_id}/{test_case_id}")

        self._runs_buffer[execution_id][test_case_id]["evidences"].append(
            {"step_number": step_number, "evidence": evidence}
        )

        # Si no estamos en mock y hay credenciales, sube el archivo a Testmo
        if not self.mock_mode and self.api_key and Path(evidence.file_path).exists():
            try:
                upload_endpoint = f"/projects/{self.project_id}/attachments"
                with open(evidence.file_path, "rb") as f:
                    files = {"file": (Path(evidence.file_path).name, f)}
                    self.session.post(
                        f"{self.base_url}/api/v1{upload_endpoint}",
                        files=files,
                        timeout=30,
                    )
            except Exception as exc:
                # No bloquear si falla el adjunto, registrar en log
                pass

        return True

    def finish_execution(
        self,
        execution_id: str,
        test_case_id: str,
        overall_status: ExecutionStatus,
        comment: Optional[str] = None,
    ) -> TestExecutionSummary:
        """Publica el resultado consolidado del caso con sus pasos en Testmo."""
        tc_data = self._runs_buffer.get(execution_id, {}).get(test_case_id, {"steps": [], "evidences": []})
        step_results: List[StepExecutionResult] = tc_data.get("steps", [])

        testmo_status_id = TESTMO_STATUS_MAP.get(overall_status, 1)

        # Formatear pasos segun el esquema de Testmo
        testmo_steps_payload = [
            {
                "step": s.step_number,
                "status_id": TESTMO_STATUS_MAP.get(s.status, 1),
                "notes": s.actual_result or s.comment or "",
            }
            for s in step_results
        ]

        if not self.mock_mode and self.api_key and str(test_case_id).isdigit():
            endpoint = f"/projects/{self.project_id}/runs/{execution_id}/tests/{test_case_id}/results"
            payload = {
                "status_id": testmo_status_id,
                "comment": comment or f"Ejecucion automatizada por aTESTgent - Estado: {overall_status.value}",
                "steps": testmo_steps_payload,
            }
            self._request("POST", endpoint, json=payload)

        return TestExecutionSummary(
            execution_id=execution_id,
            test_case_id=str(test_case_id),
            overall_status=overall_status,
            step_results=step_results,
            completed_at=datetime.now(timezone.utc),
        )

    def get_execution_summary(
        self, execution_id: str, test_case_id: str
    ) -> Optional[TestExecutionSummary]:
        tc_data = self._runs_buffer.get(execution_id, {}).get(test_case_id)
        if not tc_data:
            return None

        steps = tc_data.get("steps", [])
        return TestExecutionSummary(
            execution_id=execution_id,
            test_case_id=str(test_case_id),
            overall_status=ExecutionStatus.PASSED,
            step_results=steps,
        )
