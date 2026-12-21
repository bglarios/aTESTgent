from pathlib import Path
import pytest
from atestgent.parser import (
    InvalidManualFormatError,
    JsonManualParser,
    MarkdownManualParser,
    TestManualParser,
)


def test_parse_markdown_example_file():
    md_path = Path("examples/manual_login_pagos.md")
    manual = TestManualParser.parse_file(md_path)

    assert manual.id == "MAN-001"
    assert "Autenticacion y Pagos" in manual.title
    assert manual.version == "1.0"
    assert len(manual.test_cases) == 2

    # Verificar primer caso de prueba
    tc1 = manual.test_cases[0]
    assert tc1.id == "TC-AUTH-01"
    assert len(tc1.preconditions) == 2
    assert len(tc1.steps) == 3
    assert tc1.steps[0].step_number == 1
    assert tc1.steps[0].test_data == "url: /login"
    assert "Formulario de inicio de sesión desplegado" in tc1.steps[0].expected_result

    # Verificar segundo caso de prueba
    tc2 = manual.test_cases[1]
    assert tc2.id == "TC-PAY-02"
    assert len(tc2.steps) == 4
    assert tc2.steps[2].step_number == 3
    assert "4111222233334444" in (tc2.steps[2].test_data or "")


def test_parse_json_example_file():
    json_path = Path("examples/manual_login_pagos.json")
    manual = TestManualParser.parse_file(json_path)

    assert manual.id == "MAN-001-JSON"
    assert len(manual.test_cases) == 1
    tc = manual.test_cases[0]
    assert tc.id == "TC-AUTH-01"
    assert len(tc.steps) == 3
    assert tc.steps[1].step_number == 2
    assert tc.steps[1].expected_result == "Campos rellenados correctamente"


def test_parse_content_markdown_inline():
    content = """# MAN-TEST: Suite Rapida
Versión: 2.0

## TC-001: Ping Servidor
| Paso | Acción | Datos | Resultado Esperado |
| :--- | :----- | :---- | :----------------- |
| 1 | Ejecutar ping | host: 127.0.0.1 | Respuesta 200 OK |
"""
    manual = TestManualParser.parse_content(content, format_type="md")
    assert manual.id == "MAN-TEST"
    assert manual.version == "2.0"
    assert len(manual.test_cases) == 1
    assert manual.test_cases[0].steps[0].action == "Ejecutar ping"


def test_parser_unsupported_extension(tmp_path):
    dummy_file = tmp_path / "documento.docx"
    dummy_file.write_text("dummy", encoding="utf-8")
    with pytest.raises(InvalidManualFormatError, match="Formato no soportado"):
        TestManualParser.parse_file(dummy_file)


def test_parser_file_not_found():
    with pytest.raises(FileNotFoundError):
        TestManualParser.parse_file("inexistente.md")


def test_parser_invalid_json():
    with pytest.raises(InvalidManualFormatError, match="JSON invalido"):
        JsonManualParser().parse("{ esto no es json valido")


def test_parser_empty_markdown():
    with pytest.raises(InvalidManualFormatError, match="vacio"):
        MarkdownManualParser().parse("")
