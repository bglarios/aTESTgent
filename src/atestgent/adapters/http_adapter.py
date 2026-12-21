from typing import Any, Dict, List, Optional
from atestgent.adapters.base import AdapterError, TestManagerAdapter
from atestgent.models import (
    Evidence,
    ExecutionStatus,
    StepExecutionResult,
    TestExecutionSummary,
)


class GenericHttpTestManager(TestManagerAdapter):
    """Conector base para gestores de prueba con API REST (Jira/Xray, TestRail, etc.)."""

    def __init__(self, base_url: str, api_token: str, headers: Optional[Dict[str, str]] = None):
        self.base_url = base_url.rstrip("/")
        self.api_token = api_token
        self.headers = headers or {
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json",
        }

    def create_execution(self, summary: str, test_case_ids: List[str]) -> str:
        # Template para integracion REST real
        return f"EXEC-REMOTE-{summary[:10].replace(' ', '_')}"

    def record_step_result(
        self, execution_id: str, test_case_id: str, step_result: StepExecutionResult
    ) -> bool:
        return True

    def upload_step_evidence(
        self, execution_id: str, test_case_id: str, step_number: int, evidence: Evidence
    ) -> bool:
        return True

    def finish_execution(
        self,
        execution_id: str,
        test_case_id: str,
        overall_status: ExecutionStatus,
        comment: Optional[str] = None,
    ) -> TestExecutionSummary:
        return TestExecutionSummary(
            execution_id=execution_id,
            test_case_id=test_case_id,
            overall_status=overall_status,
        )

    def get_execution_summary(
        self, execution_id: str, test_case_id: str
    ) -> Optional[TestExecutionSummary]:
        return None
