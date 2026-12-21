import json
from pydantic import ValidationError
from atestgent.models import TestManual
from atestgent.parser.base import BaseManualParser, InvalidManualFormatError


class JsonManualParser(BaseManualParser):
    def parse(self, content: str) -> TestManual:
        try:
            data = json.loads(content)
        except json.JSONDecodeError as exc:
            raise InvalidManualFormatError(f"JSON invalido: {exc}") from exc

        try:
            return TestManual.model_validate(data)
        except ValidationError as exc:
            raise InvalidManualFormatError(f"Error en el esquema del manual: {exc}") from exc
