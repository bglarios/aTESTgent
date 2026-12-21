from pathlib import Path
import pytest
from atestgent.evidence import EvidenceManager
from atestgent.models import EvidenceType


def test_save_text_evidence(tmp_path):
    mgr = EvidenceManager(base_dir=tmp_path)
    evd = mgr.save_text_evidence(
        execution_id="RUN-100",
        test_case_id="TC-01",
        step_number=1,
        content="Respuesta HTTP 200 OK con payload: {'id': 1}",
        filename="response.log",
        description="Log del servicio REST",
        evidence_type=EvidenceType.LOG,
    )

    assert evd.id.startswith("evd_")
    assert evd.type == EvidenceType.LOG
    assert Path(evd.file_path).exists()
    assert "Respuesta HTTP 200 OK" in Path(evd.file_path).read_text(encoding="utf-8")


def test_save_bytes_evidence(tmp_path):
    mgr = EvidenceManager(base_dir=tmp_path)
    dummy_image_data = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
    evd = mgr.save_bytes_evidence(
        execution_id="RUN-100",
        test_case_id="TC-01",
        step_number=2,
        data=dummy_image_data,
        filename="screenshot.png",
        description="Captura de boton activo",
        evidence_type=EvidenceType.SCREENSHOT,
    )

    assert evd.type == EvidenceType.SCREENSHOT
    assert Path(evd.file_path).exists()
    assert Path(evd.file_path).read_bytes() == dummy_image_data


def test_save_file_evidence_and_inference(tmp_path):
    mgr = EvidenceManager(base_dir=tmp_path)
    src_file = tmp_path / "datos.json"
    src_file.write_text('{"token": "xyz123"}', encoding="utf-8")

    evd = mgr.save_file_evidence(
        execution_id="RUN-100",
        test_case_id="TC-01",
        step_number=3,
        source_path=src_file,
    )

    assert evd.type == EvidenceType.JSON_PAYLOAD
    assert Path(evd.file_path).exists()
    assert '{"token": "xyz123"}' in Path(evd.file_path).read_text(encoding="utf-8")


def test_save_file_evidence_not_found(tmp_path):
    mgr = EvidenceManager(base_dir=tmp_path)
    with pytest.raises(FileNotFoundError):
        mgr.save_file_evidence(
            execution_id="RUN-100",
            test_case_id="TC-01",
            step_number=1,
            source_path=tmp_path / "no_existe.png",
        )


def test_get_step_evidences_manifest(tmp_path):
    mgr = EvidenceManager(base_dir=tmp_path)
    mgr.save_text_evidence(
        execution_id="RUN-200",
        test_case_id="TC-AUTH-01",
        step_number=1,
        content="Log 1",
        filename="log1.txt",
    )
    mgr.save_text_evidence(
        execution_id="RUN-200",
        test_case_id="TC-AUTH-01",
        step_number=1,
        content="Log 2",
        filename="log2.txt",
    )

    evidences = mgr.get_step_evidences(
        execution_id="RUN-200",
        test_case_id="TC-AUTH-01",
        step_number=1,
    )

    assert len(evidences) == 2
    assert evidences[0].type == EvidenceType.LOG
    assert evidences[1].type == EvidenceType.LOG
