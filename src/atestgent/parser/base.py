from abc import ABC, abstractmethod
from atestgent.models import TestManual


class ParserError(Exception):
    """Excepcion base para errores ocurridos durante el parseo del manual."""
    pass


class InvalidManualFormatError(ParserError):
    """Excepcion lanzada cuando el contenido no cumple el formato esperado."""
    pass


class BaseManualParser(ABC):
    @abstractmethod
    def parse(self, content: str) -> TestManual:
        """Parsea el contenido textual y retorna un TestManual."""
        pass
