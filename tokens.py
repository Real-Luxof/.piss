from enum import Enum
from typing import Protocol

class TopTokenType(Enum):
    VARIABLE_DECLARATION = 1,
    LINE_SEPARATOR = 2

class TopLevelToken(Protocol):
    def type(self) -> TopTokenType:
        ...

class VariableDeclarationToken(TopLevelToken):
    RELAXED_REGEX = r"(?<name>\S+)\s*(?<assigner>\S+)\s*(?<value>.*)"
    STRICT_REGEX = r"(?<name>\D[a-zA-Z1-9]*)\s*(?<assigner>(\+|-|\*|\/|\%|\*\*)?=)\s*(?<value>.+)"

    def __init__(
        self,
        var: str,
        assignment_op: str,
        equation: list[str]
    ):
        self.var = var
        self.assignment_op = assignment_op
        self.equation = equation

    def type(self) -> TopTokenType: return TopTokenType.VARIABLE_DECLARATION

class LineSeperatorToken(TopLevelToken):
    def type(self) -> TopTokenType: return TopTokenType.LINE_SEPARATOR
