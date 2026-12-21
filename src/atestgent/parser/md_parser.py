import re
from typing import List, Optional
from atestgent.models import TestCase, TestManual, TestStep
from atestgent.parser.base import BaseManualParser, InvalidManualFormatError


class MarkdownManualParser(BaseManualParser):
    def parse(self, content: str) -> TestManual:
        lines = content.splitlines()
        if not any(lines):
            raise InvalidManualFormatError("El manual Markdown esta vacio.")

        manual_id = "MAN-DEFAULT"
        manual_title = "Manual de Pruebas"
        manual_version = "1.0"

        # 1. Buscar H1 para Titulo y posible ID
        for line in lines:
            line_str = line.strip()
            if line_str.startswith("# "):
                h1_text = line_str[2:].strip()
                if ":" in h1_text:
                    parts = h1_text.split(":", 1)
                    manual_id = parts[0].strip()
                    manual_title = parts[1].strip()
                else:
                    manual_title = h1_text
                break

        # 2. Buscar Version
        version_match = re.search(r"(?:Versi[oó]n|Version):\s*([0-9\.]+)", content, re.IGNORECASE)
        if version_match:
            manual_version = version_match.group(1).strip()

        # 3. Extraer Secciones de Casos de Prueba (H2)
        tc_blocks = re.split(r"\n(?=##\s+)", content)
        test_cases: List[TestCase] = []

        for block in tc_blocks:
            block_lines = block.strip().splitlines()
            if not block_lines or not block_lines[0].startswith("## "):
                continue

            tc_header = block_lines[0][3:].strip()
            tc_id = f"TC-{len(test_cases) + 1:03d}"
            tc_title = tc_header

            if ":" in tc_header:
                id_part, title_part = tc_header.split(":", 1)
                tc_id = id_part.strip()
                tc_title = title_part.strip()
            elif " - " in tc_header:
                id_part, title_part = tc_header.split(" - ", 1)
                tc_id = id_part.strip()
                tc_title = title_part.strip()

            # Extraer precondiciones
            preconditions: List[str] = []
            precond_section = False
            for line in block_lines[1:]:
                stripped = line.strip()
                if "precondicion" in stripped.lower():
                    precond_section = True
                    continue
                if precond_section:
                    if stripped.startswith("- ") or stripped.startswith("* "):
                        preconditions.append(stripped[2:].strip())
                    elif stripped.startswith("|") or stripped.startswith("#"):
                        precond_section = False

            # Extraer pasos de la tabla markdown
            steps = self._extract_steps_from_table(block_lines)
            if not steps:
                continue

            # Descripcion (lineas antes de la tabla o precondiciones)
            desc_lines: List[str] = []
            for line in block_lines[1:]:
                stripped = line.strip()
                if stripped.startswith("|") or "precondicion" in stripped.lower() or stripped.startswith("- "):
                    continue
                if stripped:
                    desc_lines.append(stripped)
            tc_description = " ".join(desc_lines).strip()

            test_cases.append(
                TestCase(
                    id=tc_id,
                    title=tc_title,
                    description=tc_description,
                    preconditions=preconditions,
                    steps=steps,
                )
            )

        if not test_cases:
            raise InvalidManualFormatError("No se encontraron casos de prueba validos con tablas de pasos en el Markdown.")

        return TestManual(
            id=manual_id,
            title=manual_title,
            version=manual_version,
            test_cases=test_cases,
        )

    def _extract_steps_from_table(self, lines: List[str]) -> List[TestStep]:
        steps: List[TestStep] = []
        table_rows = [line.strip() for line in lines if line.strip().startswith("|") and line.strip().endswith("|")]

        if len(table_rows) < 3:
            return steps

        # Header y separador
        # Fila de datos: | Paso | Accion | Datos | Resultado Esperado |
        for row in table_rows[2:]:
            cells = [cell.strip() for cell in row.split("|")[1:-1]]
            if len(cells) < 3:
                continue

            step_str = cells[0]
            if not step_str.isdigit():
                continue

            step_num = int(step_str)
            action = cells[1]
            test_data: Optional[str] = None
            expected = ""

            if len(cells) >= 4:
                data_candidate = cells[2]
                test_data = data_candidate if data_candidate and data_candidate.upper() != "N/A" else None
                expected = cells[3]
            else:
                expected = cells[2]

            if action and expected:
                steps.append(
                    TestStep(
                        step_number=step_num,
                        action=action,
                        test_data=test_data,
                        expected_result=expected,
                    )
                )

        return steps
