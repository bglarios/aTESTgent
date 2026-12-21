from pathlib import Path
from atestgent.models import TestManual
from atestgent.parser.base import InvalidManualFormatError, ParserError
from atestgent.parser.json_parser import JsonManualParser
from atestgent.parser.md_parser import MarkdownManualParser


class TestManualParser:
    """Fachada unificada para el parseo de manuales de prueba segun extension."""

    @classmethod
    def parse_file(cls, file_path: str | Path) -> TestManual:
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"No se encontro el archivo de manual: {path}")

        content = path.read_text(encoding="utf-8")
        suffix = path.suffix.lower()

        if suffix in [".md", ".markdown"]:
            return MarkdownManualParser().parse(content)
        elif suffix == ".json":
            return JsonManualParser().parse(content)
        else:
            raise InvalidManualFormatError(
                f"Formato no soportado '{suffix}'. Formatos soportados: .md, .json"
            )

    @classmethod
    def parse_content(cls, content: str, format_type: str = "md") -> TestManual:
        fmt = format_type.lower().strip(".")
        if fmt in ["md", "markdown"]:
            return MarkdownManualParser().parse(content)
        elif fmt == "json":
            return JsonManualParser().parse(content)
        else:
            raise InvalidManualFormatError(f"Tipo de formato no soportado: {format_type}")


__all__ = [
    "TestManualParser",
    "ParserError",
    "InvalidManualFormatError",
    "MarkdownManualParser",
    "JsonManualParser",
]
