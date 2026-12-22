import html
import os
import re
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

# Mapeo de estados a status_id de Testmo para el proyecto
TESTMO_STATUS_MAP: Dict[ExecutionStatus, int] = {
    ExecutionStatus.PASSED: 2,   # Passed
    ExecutionStatus.FAILED: 3,   # Failed
    ExecutionStatus.BLOCKED: 5,  # Blocked
    ExecutionStatus.SKIPPED: 6,  # Skipped
    ExecutionStatus.PENDING: 1,  # Untested
}


def _strip_html(text: str) -> str:
    """Elimina etiquetas HTML y decodifica entidades para lectura limpia."""
    if not text:
        return ""
    clean = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    clean = re.sub(r"<p>", "", clean, flags=re.IGNORECASE)
    clean = re.sub(r"</p>", "\n", clean, flags=re.IGNORECASE)
    clean = re.sub(r"<[^>]+>", "", clean)
    clean = html.unescape(clean)
    return clean.strip()


class TestmoAdapter(TestManagerAdapter):
    """Adaptador para la integracion nativa con la API REST de Testmo."""

    __test__ = False

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        project_id: Optional[str | int] = None,
        mock_mode: bool = False,
        upload_results: bool = True,
    ):
        self.base_url = (base_url or os.getenv("TESTMO_URL", "")).rstrip("/")
        self.api_key = api_key or os.getenv("TESTMO_API_KEY", "")
        self.project_id = project_id or os.getenv("TESTMO_PROJECT_ID", "1")
        self.mock_mode = mock_mode
        # Si es False, se consultan casos pero no se crean runs ni resultados
        self.upload_results = upload_results

        self.session = requests.Session()
        if self.api_key:
            self.session.headers.update(
                {
                    "Authorization": f"Bearer {self.api_key}",
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                }
            )

        # Buffer local para acumular pasos antes de enviar a Testmo
        self._runs_buffer: Dict[str, Dict[str, Dict[str, Any]]] = {}
        # Mapeo: self._case_to_test[run_id][str(case_id)] = test_id
        self._case_to_test: Dict[str, Dict[str, int]] = {}

    def _request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        if self.mock_mode or not self.base_url or not self.api_key:
            return {}

        url = f"{self.base_url}/api/v1{endpoint}"
        try:
            resp = self.session.request(method, url, timeout=20, **kwargs)
            resp.raise_for_status()
            return resp.json() if resp.content else {}
        except requests.RequestException as exc:
            raise AdapterError(f"Error en peticion a Testmo API ({url}): {exc}") from exc

    def get_test_case(self, case_id: str | int) -> TestCase:
        """Consulta un caso de prueba y sus pasos en el repositorio de Testmo."""
        if self.mock_mode:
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

        # En Testmo la ruta por ID directo es /cases/{case_id}
        try:
            data = self._request("GET", f"/cases/{case_id}")
            case_obj = data.get("result", data) if isinstance(data.get("result"), dict) else data
        except Exception:
            # Fallback a /projects/{project_id}/cases
            cases_resp = self._request("GET", f"/projects/{self.project_id}/cases")
            items = cases_resp.get("result", cases_resp)
            matching = next((c for c in items if str(c.get("id")) == str(case_id) or str(c.get("key")) == str(case_id)), None)
            if not matching:
                raise AdapterError(f"No se encontro el caso con ID {case_id} en Testmo.")
            case_obj = matching

        tc_id = str(case_obj.get("id", case_id))
        title = case_obj.get("name", f"Test Case {case_id}")
        raw_desc = case_obj.get("custom_description") or case_obj.get("description", "")
        description = _strip_html(raw_desc)

        # Parsear precondiciones de la descripcion si existen
        preconditions: List[str] = []
        if "precondicion" in description.lower():
            for line in description.splitlines():
                stripped = line.strip()
                if stripped and not stripped.lower().startswith("precondicion"):
                    preconditions.append(stripped)

        # Parseo de pasos de Testmo
        steps: List[TestStep] = []
        raw_steps = case_obj.get("custom_steps") or case_obj.get("steps") or []

        for idx, s in enumerate(raw_steps, start=1):
            # En Testmo custom_steps usa text1 (accion) y text3 (resultado esperado)
            action_raw = s.get("text1") or s.get("step") or s.get("action") or f"Paso {idx}"
            expected_raw = s.get("text3") or s.get("expected") or s.get("expected_result") or "Resultado verificado"

            action = _strip_html(action_raw)
            expected = _strip_html(expected_raw)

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
            preconditions=preconditions,
            steps=steps,
        )

    def create_execution(self, summary: str, test_case_ids: List[str]) -> str:
        """Crea un Test Run en el proyecto de Testmo."""
        if self.mock_mode or not self.api_key or not self.upload_results:
            run_id = f"TESTMO-RUN-{datetime.now().strftime('%Y%m%d%H%M%S')}"
            self._runs_buffer[run_id] = {tc_id: {"steps": [], "evidences": []} for tc_id in test_case_ids}
            return run_id

        endpoint = f"/projects/{self.project_id}/runs"
        payload = {
            "name": summary,
            "source": "aTESTgent Automation",
        }
        case_ids = [int(tc) for tc in test_case_ids if str(tc).isdigit()]
        if case_ids:
            payload["case_ids"] = case_ids
        res = self._request("POST", endpoint, json=payload)
        run_obj = res.get("result", res)
        run_id = str(run_obj.get("id", f"RUN-{datetime.now().strftime('%Y%m%d%H%M%S')}"))

        self._runs_buffer[run_id] = {tc_id: {"steps": [], "evidences": []} for tc_id in test_case_ids}
        self._case_to_test[run_id] = {}

        # Consultar los tests creados dentro del run para mapear case_id -> test_id
        try:
            tests_data = self._request("GET", f"/runs/{run_id}/tests")
            tests_list = tests_data.get("result", [])
            for t in tests_list:
                c_id = str(t.get("case_id"))
                t_id = t.get("id")
                if c_id and t_id:
                    self._case_to_test[run_id][c_id] = t_id
        except Exception:
            pass

        return run_id

    def record_step_result(
        self, execution_id: str, test_case_id: str, step_result: StepExecutionResult
    ) -> bool:
        """Registra el resultado de un paso en el buffer de la ejecucion."""
        if execution_id not in self._runs_buffer:
            self._runs_buffer[execution_id] = {}

        if test_case_id not in self._runs_buffer[execution_id]:
            self._runs_buffer[execution_id][test_case_id] = {"steps": [], "evidences": []}

        steps_list = self._runs_buffer[execution_id][test_case_id]["steps"]
        existing = next((i for i, s in enumerate(steps_list) if s.step_number == step_result.step_number), None)
        if existing is not None:
            steps_list[existing] = step_result
        else:
            steps_list.append(step_result)

        return True

    def upload_step_evidence(
        self, execution_id: str, test_case_id: str, step_number: int, evidence: Evidence
    ) -> bool:
        """Asocia la evidencia al paso de prueba."""
        if execution_id not in self._runs_buffer or test_case_id not in self._runs_buffer[execution_id]:
            raise AdapterError(f"Ejecucion o caso no encontrado: {execution_id}/{test_case_id}")

        self._runs_buffer[execution_id][test_case_id]["evidences"].append(
            {"step_number": step_number, "evidence": evidence}
        )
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

        testmo_status_id = TESTMO_STATUS_MAP.get(overall_status, 2)

        # Formatear pasos segun el esquema custom_steps de Testmo
        testmo_steps_payload = [
            {
                "status_id": TESTMO_STATUS_MAP.get(s.status, 2),
                "comment": f"Paso {s.step_number}: {s.actual_result}",
            }
            for s in step_results
        ]

        if not self.mock_mode and self.api_key and self.upload_results:
            # Obtener el test_id correspondiente al caso en el run
            test_id = self._case_to_test.get(execution_id, {}).get(str(test_case_id))
            if test_id:
                endpoint = f"/runs/{execution_id}/tests/{test_id}/results"

                # 1) Publicar resultado con las evidencias adjuntas (multipart).
                #    La API de Testmo no admite combinar custom_steps + files en un
                #    mismo request, por lo que se publican dos resultados: primero
                #    el de adjuntos y despues el JSON con el detalle por paso.
                self._post_attachments_result(execution_id, endpoint, tc_data, testmo_status_id)

                # 2) Publicar resultado JSON con estados por paso (queda como el
                #    resultado mas reciente del test en Testmo).
                payload = {
                    "status_id": testmo_status_id,
                    "comment": comment or f"Ejecución automatizada por aTESTgent - Estado: {overall_status.value}",
                    "custom_steps": testmo_steps_payload,
                }
                try:
                    self._request("POST", endpoint, json=payload)
                except Exception as exc:
                    print(f"[!] Aviso al publicar resultado en Testmo: {exc}")

            # Cerrar la ejecucion (Test Run) en Testmo
            try:
                self._request("PATCH", f"/projects/{self.project_id}/runs/{execution_id}", json={"is_closed": True})
            except Exception:
                pass

        return TestExecutionSummary(
            execution_id=execution_id,
            test_case_id=str(test_case_id),
            overall_status=overall_status,
            step_results=step_results,
            completed_at=datetime.now(timezone.utc),
        )

    def _post_attachments_result(
        self,
        execution_id: str,
        endpoint: str,
        tc_data: Dict[str, Any],
        status_id: int,
    ) -> None:
        """Publica un resultado multipart con las evidencias de los pasos adjuntas."""
        evidences = tc_data.get("evidences", [])
        if not evidences:
            return

        files_payload = []
        opened_files = []
        try:
            for item in evidences:
                evidence: Evidence = item["evidence"]
                path = Path(evidence.file_path)
                if not path.is_file():
                    continue
                fh = open(path, "rb")
                opened_files.append(fh)
                mime = "image/png" if path.suffix.lower() == ".png" else "application/octet-stream"
                filename = f"step_{item['step_number']}_{path.name}"
                files_payload.append(("attachment", (filename, fh, mime)))

            if not files_payload:
                return

            # La sesion fuerza Content-Type: application/json; multipart requiere
            # que requests genere la cabecera con boundary, por eso se usa una
            # peticion directa con solo las cabeceras necesarias.
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Accept": "application/json",
            }
            resp = requests.post(
                f"{self.base_url}/api/v1{endpoint}",
                headers=headers,
                files=files_payload,
                data={
                    "status_id": str(status_id),
                    "comment": "Evidencias de ejecucion por paso (aTESTgent)",
                },
                timeout=60,
            )
            if resp.status_code not in (200, 201):
                print(f"[!] Aviso: subida de adjuntos a Testmo devolvio {resp.status_code}: {resp.text[:200]}")
        except Exception as exc:
            print(f"[!] Aviso al subir adjuntos a Testmo: {exc}")
        finally:
            for fh in opened_files:
                fh.close()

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
