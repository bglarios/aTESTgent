import hashlib
import json
import shutil
import uuid
from pathlib import Path
from typing import List, Optional
from atestgent.models import Evidence, EvidenceType


class EvidenceManager:
    """Gestiona el almacenamiento local y catalogo de evidencias por paso de prueba."""

    def __init__(self, base_dir: str | Path = "executions"):
        self.base_dir = Path(base_dir)

    def _get_step_dir(self, execution_id: str, test_case_id: str, step_number: int) -> Path:
        clean_exec = "".join(c for c in execution_id if c.isalnum() or c in "-_")
        clean_tc = "".join(c for c in test_case_id if c.isalnum() or c in "-_")
        step_dir = self.base_dir / clean_exec / clean_tc / f"step_{step_number}"
        step_dir.mkdir(parents=True, exist_ok=True)
        return step_dir

    def _generate_id(self) -> str:
        return f"evd_{uuid.uuid4().hex[:8]}"

    def _update_manifest(self, step_dir: Path, evidence: Evidence) -> None:
        manifest_path = step_dir / "step_manifest.json"
        items = []
        if manifest_path.exists():
            try:
                data = json.loads(manifest_path.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    items = data
            except Exception:
                items = []

        items.append(evidence.model_dump(mode="json"))
        manifest_path.write_text(json.dumps(items, indent=2), encoding="utf-8")

    def save_text_evidence(
        self,
        execution_id: str,
        test_case_id: str,
        step_number: int,
        content: str,
        filename: str = "log.txt",
        description: str = "",
        evidence_type: EvidenceType = EvidenceType.LOG,
    ) -> Evidence:
        step_dir = self._get_step_dir(execution_id, test_case_id, step_number)
        evd_id = self._generate_id()
        target_name = f"{evd_id}_{filename}"
        target_path = step_dir / target_name

        target_path.write_text(content, encoding="utf-8")

        evidence = Evidence(
            id=evd_id,
            type=evidence_type,
            file_path=str(target_path.resolve()),
            description=description or f"Evidencia textual en {filename}",
        )
        self._update_manifest(step_dir, evidence)
        return evidence

    def save_bytes_evidence(
        self,
        execution_id: str,
        test_case_id: str,
        step_number: int,
        data: bytes,
        filename: str = "screenshot.png",
        description: str = "",
        evidence_type: EvidenceType = EvidenceType.SCREENSHOT,
    ) -> Evidence:
        step_dir = self._get_step_dir(execution_id, test_case_id, step_number)
        evd_id = self._generate_id()
        target_name = f"{evd_id}_{filename}"
        target_path = step_dir / target_name

        target_path.write_bytes(data)

        evidence = Evidence(
            id=evd_id,
            type=evidence_type,
            file_path=str(target_path.resolve()),
            description=description or f"Evidencia binaria en {filename}",
        )
        self._update_manifest(step_dir, evidence)
        return evidence

    def save_file_evidence(
        self,
        execution_id: str,
        test_case_id: str,
        step_number: int,
        source_path: str | Path,
        description: str = "",
        evidence_type: Optional[EvidenceType] = None,
    ) -> Evidence:
        src = Path(source_path)
        if not src.exists():
            raise FileNotFoundError(f"No existe el archivo de origen: {src}")

        step_dir = self._get_step_dir(execution_id, test_case_id, step_number)
        evd_id = self._generate_id()
        target_name = f"{evd_id}_{src.name}"
        target_path = step_dir / target_name

        shutil.copy2(src, target_path)

        if evidence_type is None:
            ext = src.suffix.lower()
            if ext in [".png", ".jpg", ".jpeg", ".bmp"]:
                inferred_type = EvidenceType.SCREENSHOT
            elif ext in [".json"]:
                inferred_type = EvidenceType.JSON_PAYLOAD
            elif ext in [".log", ".txt"]:
                inferred_type = EvidenceType.LOG
            else:
                inferred_type = EvidenceType.FILE
        else:
            inferred_type = evidence_type

        evidence = Evidence(
            id=evd_id,
            type=inferred_type,
            file_path=str(target_path.resolve()),
            description=description or f"Archivo copiado desde {src.name}",
        )
        self._update_manifest(step_dir, evidence)
        return evidence

    def get_step_evidences(
        self, execution_id: str, test_case_id: str, step_number: int
    ) -> List[Evidence]:
        step_dir = self._get_step_dir(execution_id, test_case_id, step_number)
        manifest_path = step_dir / "step_manifest.json"
        if not manifest_path.exists():
            return []

        try:
            items = json.loads(manifest_path.read_text(encoding="utf-8"))
            return [Evidence.model_validate(item) for item in items]
        except Exception:
            return []
