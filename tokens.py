from enum import Enum
from typing import Collection, Optional, Protocol, runtime_checkable
from lib import Result, isint

class TokenType(Enum):
    VARIABLE_DECLARATION = 1,
    LINE_SEPARATOR = 2,
    EQUATION = 3,
    FUNCTION = 4,
    IF = 5,
    ELIF = 6,
    ELSE = 7,
    WHILE = 8,
    PTR_ACCESS = 9,
    ARRAY = 10

class Token(Protocol):
    def type(self) -> TokenType:
        ...

@runtime_checkable
class RecursiveToken(Token, Protocol):
    def nested(self) -> list[Token]:
        ...
    def set_nested(self, to: list[Token]) -> None:
        ...
    def is_unclosed(self) -> bool: return False

@runtime_checkable
class UnclosedRecursiveToken(RecursiveToken, Protocol):
    def is_unclosed(self) -> bool: return True

class LineSeperatorToken(Token):
    def type(self) -> TokenType: return TokenType.LINE_SEPARATOR

class VariableDeclarationToken(Token):
    RELAXED_REGEX = r"(?P<name>\S+)\s*(?P<assigner>\S+)\s*(?P<value>.*)"
    STRICT_REGEX = r"(?P<name>\D[a-zA-Z1-9]*)\s*(?P<assigner>(\*\*|[+\-*\/%])?=)\s*(?P<value>.+)"

    def __init__(
        self,
        var: str,
        assignment_op: str,
        equation: EquationToken
    ):
        self.var = var
        self.assignment_op = assignment_op
        self.equation = equation

    def type(self) -> TokenType: return TokenType.VARIABLE_DECLARATION

class EquationToken(Token):
    OPS = ["+", "-", "*", "/", "%", "**", "==", "!=", "<", ">", "<=", ">=", "&", "&&", "|", "||", "^", "<<", ">>", "~", "!", "-", "@", "#"]
    UNARIES = ["-", "~", "!", "@", "#"]
    precedence = {
        "@": 12, # pointer dereference
        "#": 12, # reference
        "~": 11,
        "!": 11,
        #"-": 11, # uhm overlapper unary!!!
        "**": 10,
        "*": 9,
        "/": 9,
        "%": 9,
        "+": 8,
        "-": 8,
        "<<": 7,
        ">>": 7,
        "<": 6,
        "<=": 6,
        ">": 6,
        ">=": 6,
        "==": 5,
        "!=": 5,
        "&": 4,
        "^": 3,
        "|": 2,
        "&&": 1,
        "||": 0
    }
    right_assoc = ["@", "#", "~", "!", "**"]

    @classmethod
    def shunting_yard(cls, equation: list[str]) -> Result[list[str]]:
        processed_eq = []
        for part in equation:
            term = part
            if part[0] in cls.UNARIES:
                processed_eq.append(part[0])
                term = part[1::]

            if "(" in term:
                processed_eq.append(term[:term.index("(") + 1:])
                processed_eq.append("(")
                processed_eq.append(term[term.index("(") + 1::])
                continue

            if term.startswith("0x"):
                if not isint(term, 16):
                    return Result.err(f"{term} is NOT a valid hexadecimal number.")
                term = str(int(term, 16))

            elif term.startswith("0o"):
                if not isint(term, 8):
                    return Result.err(f"{term} is NOT a valid octal number.")
                term = str(int(term, 8))

            elif term.startswith("0b"):
                if not isint(term, 2):
                    return Result.err(f"{term} is NOT a valid binary number.")
                term = str(int(term, 2))

            elif str.isspace(term) or term == "":
                continue

            processed_eq.append(term)

        out_queue = []
        op_stack = []
        next_lp_is_function: int = -1
        is_function_stack: list[int] = []

        previ = ""
        negative = False
        while len(processed_eq) > 0:
            token = processed_eq.pop(0)
            if (previ + token) in cls.OPS:
                token = previ + token
                previ = ""

            if isint(token):
                if negative:
                    out_queue.append(-token)
                    negative = False
                else:
                    out_queue.append(token)

            elif token.endswith("("):
                next_lp_is_function = 0
                op_stack.append(token)

            elif token in cls.OPS:
                prec = cls.precedence[token]
                right_assoc = token in cls.right_assoc
                if (previ in cls.OPS or previ == "(" or previ == "") and token == "-":
                    negative = True
                    continue

                while (
                    len(op_stack) > 0 and
                    op_stack[-1] != "(" and
                    (cls.precedence[op_stack[-1]] > prec or (cls.precedence[op_stack[-1]] == prec and not right_assoc))
                ):
                    out_queue.append(op_stack.pop())
                op_stack.append(token)

            elif token == ",":
                if len(is_function_stack) == 0 or is_function_stack[-1] == -1:
                    return Result.err(f"Comma found outside of function.")
                is_function_stack[-1] += 1
                while op_stack[-1] != "(":
                    out_queue.append(op_stack.pop())
                out_queue.append(token)

            elif token == "(":
                is_function_stack.append(next_lp_is_function)
                next_lp_is_function = -1
                op_stack.append(token)

            elif token == ")":
                if len(is_function_stack) == 0:
                    return Result.err(f"Mismatched parenthesis: right parenthesis missed a corresponding left parenthesis.")
                while op_stack[-1] != "(":
                    out_queue.append(op_stack.pop())
                op_stack.pop()
                if is_function_stack[-1] > -1:
                    out_queue.append(is_function_stack[-1])
                    out_queue.append(op_stack.pop())

            else:
                # assume it's some kind of variable?
                out_queue.append(token)

            previ = token

        while len(op_stack) > 0:
            out_queue.append(op_stack.pop())

        return Result.ok(out_queue)

    @classmethod
    def of_infix(cls, equation_infix: list[str]) -> Result[EquationToken]:
        token = cls.shunting_yard(equation_infix)
        if token.is_err(): return Result.err(token.msg())
        return Result.ok(EquationToken(token.val()))

    def __init__(
        self,
        equation: list[str]
    ):
        self.equation = equation

    def type(self) -> TokenType: return TokenType.EQUATION
    
    def validate(
        self,
        variables: Collection[str],
        functions: Collection[str]
    ) -> tuple[set[str], set[str]]:
        """Returns a list of variables and functions respectively that are present in the equation but do not exist in the given arguments."""
        missing_vars = set()
        missing_funs = set()
        for term in self.equation:
            if term in self.OPS or isint(term): continue
            elif term.endswith("(") and term[:-1:] not in functions: missing_funs.add(term[:-1:])
            elif term not in variables: missing_vars.add(term)

        return (missing_vars, missing_funs)

class FunctionToken(RecursiveToken, Protocol):
    REGEX: str = r"fn (?P<name>[^\(]+)\((?P<args>([^,\)\s]+(,\s*)?)*)\)"
    ARGUMENTS_REGEX: str = r"(?P<name>[^,\)\s]+)(,\s*)?"

    def type(self) -> TokenType: return TokenType.FUNCTION
    def is_lazy(self) -> bool:
        ...

class RigorousFunctionToken(FunctionToken):
    def __init__(self, name: str, args: list[str], statements: list[Token]):
        self.name = name
        self.args = args
        self.statements = statements

    def is_lazy(self) -> bool: return False
    def nested(self) -> list[Token]: return self.statements
    def set_nested(self, to: list[Token]) -> None: self.statements = to

class LazyFunctionToken(FunctionToken):
    """Useful for the lexer. Does not exist beyond the lexing stage."""
    def __init__(self, name: str, args: list[str], statements: list[Optional[Token]]):
        self.name = name
        self.args = args
        self.statements = statements

    def is_lazy(self) -> bool: return True
    def nested(self) -> list[Token]: return self.statements # type: ignore
    def set_nested(self, to: list[Token]) -> None: self.statements: list[Optional[Token]] = to # type: ignore

class UnclosedFunctionToken(FunctionToken, UnclosedRecursiveToken):
    """Useful for the lexer. Does not exist beyond the lexing stage."""
    def __init__(self, statements: list[Optional[Token]]):
        self.statements = statements

    def is_lazy(self) -> bool: return True
    def nested(self) -> list[Token]: return self.statements # type: ignore
    def set_nested(self, to: list[Token]) -> None: self.statements = to

class IfType(Enum):
    IF = 5
    ELIF = 6
    ELSE = 7

class IfToken(RecursiveToken, Protocol):
    REGEX: str = r"if \((?P<equation>[^\)]+)\) then"

    def is_lazy(self) -> bool:
        ...
    def what_kind(self) -> IfType:
        ...
    def type(self) -> TokenType:
        match self.what_kind():
            case IfType.IF: return TokenType.IF
            case IfType.ELIF: return TokenType.ELIF
            case IfType.ELSE: return TokenType.ELSE

class RigorousIfToken(IfToken):
    def __init__(self, equation: EquationToken, statements: list[Token], kind_of_if: IfType):
        self.equation = equation
        self.statements = statements
        self.kind_of_if = kind_of_if

    def is_lazy(self) -> bool: return False
    def what_kind(self) -> IfType: return self.kind_of_if
    def nested(self) -> list[Token]: return self.statements
    def set_nested(self, to: list[Token]) -> None: self.statements = to

class LazyIfToken(IfToken):
    """Useful for the lexer. Does not exist beyond the lexing stage."""
    def __init__(self, equation: EquationToken, statements: list[Optional[Token]], kind_of_if: IfType):
        self.equation = equation
        self.statements = statements
        self.kind_of_if = kind_of_if

    def is_lazy(self) -> bool: return True
    def what_kind(self) -> IfType: return self.kind_of_if
    def nested(self) -> list[Token]: return self.statements # type: ignore
    def set_nested(self, to: list[Token]) -> None: self.statements: list[Optional[Token]] = to # type: ignore

class UnclosedIfToken(IfToken, UnclosedRecursiveToken):
    """Useful for the lexer. Does not exist beyond the lexing stage."""
    def __init__(self, statements: list[Optional[Token]], kind_of_if: IfType):
        self.statements = statements
        self.kind_of_if = kind_of_if

    def is_lazy(self) -> bool: return True
    def what_kind(self) -> IfType: return self.kind_of_if
    def nested(self) -> list[Token]: return self.statements # type: ignore
    def set_nested(self, to: list[Token]) -> None: self.statements = to

class WhileToken(RecursiveToken, Protocol):
    REGEX: str = r"while \((?P<equation>[^\)]+)\) do"

    def type(self) -> TokenType:
        return TokenType.WHILE
    def is_lazy(self) -> bool:
        ...

class RigorousWhileToken(WhileToken):
    def __init__(self, equation: EquationToken, statements: list[Token]):
        self.equation = equation
        self.statements = statements

    def is_lazy(self) -> bool: return False
    def nested(self) -> list[Token]: return self.statements
    def set_nested(self, to: list[Token]) -> None: self.statements = to

class LazyWhileToken(WhileToken):
    """Useful for the lexer. Does not exist beyond the lexing stage."""
    def __init__(self, equation: EquationToken, statements: list[Optional[Token]]):
        self.equation = equation
        self.statements = statements

    def is_lazy(self) -> bool: return True
    def nested(self) -> list[Token]: return self.statements # type: ignore
    def set_nested(self, to: list[Token]) -> None: self.statements: list[Optional[Token]] = to # type: ignore

class UnclosedWhileToken(WhileToken, UnclosedRecursiveToken):
    """Useful for the lexer. Does not exist beyond the lexing stage."""
    def __init__(self, statements: list[Optional[Token]]):
        self.statements = statements

    def is_lazy(self) -> bool: return True
    def nested(self) -> list[Token]: return self.statements # type: ignore
    def set_nested(self, to: list[Token]) -> None: self.statements = to

class PointerAccessToken(Token):
    NAME_REGEX = r"(?P<name>\D[a-zA-Z1-9]*)\[(((?P<start>\d+):((?P<end>\d+):)(?P<step>\d+))?)?\]"
    REGEX = r"(?P<name>\D[a-zA-Z1-9]*)\[(((?P<start>\d+):((?P<end>\d+):)(?P<step>\d+))?)?\]\s*((?P<assigner1>(\*\*|[+\-*\/%])=)\s*(?P<equation>[^\"\[\]]+)|((?P<assigner2>=\s*)(?P<array>(\"[^\"]*\")|(\[((\d+,\s*)*(\d+))?\]))))$"

    def __init__(
        self,
        name: str,
        start: int,
        stop: int,
        step: int,
        assign_op: str,
        value: EquationToken | ArrayToken
    ):
        self.name = name
        self.start = start
        self.stop = stop
        self.step = step
        self.assign_op = assign_op
        self.value = value

    @classmethod
    def of(
        cls,
        name: str,
        index: int,
        assign_op: str,
        value: EquationToken
    ) -> PointerAccessToken:
        return PointerAccessToken(
            name,
            index,
            index + 1,
            1,
            assign_op,
            value
        )

    def is_array_assignment(self) -> bool: return isinstance(self.value, ArrayToken)

    def type(self) -> TokenType: return TokenType.PTR_ACCESS

class LazyPointerAccessToken(Token):
    """Only for the lexer."""

    def __init__(
        self,
        name: str,
        start: Optional[int],
        stop: Optional[int],
        step: Optional[int],
        is_single_index: bool,
        assign_op: str,
        value: EquationToken | ArrayToken,
        is_string_assignment: bool
    ):
        self.name = name
        self.start = start
        self.stop = stop
        self.step = step
        self.is_single_index = is_single_index
        self.assign_op = assign_op
        self.value = value
        self.is_string_assignment = is_string_assignment

    def is_array_assignment(self) -> bool: return isinstance(self.value, ArrayToken)

    def type(self) -> TokenType: return TokenType.PTR_ACCESS

class ArrayToken(Token):
    REGEX = r"(\d+(?=,\s*))*\d+"
    def __init__(self, array: list[EquationToken]):
        self.array = array

    def type(self) -> TokenType: return TokenType.ARRAY

    @classmethod
    def of_string(cls, string: str) -> ArrayToken:
        return ArrayToken(
            [EquationToken([str(int.from_bytes(char.encode("utf-16")))]) for char in string]
        )

    @classmethod
    def of_array(cls, _: str) -> Optional[ArrayToken]:
        """Returns lazy equation tokens!"""
        elements = _.replace(" ", "")

        array: list[EquationToken] = []
        buffer = []
        paren_nest = 0
        for letter in elements:
            if letter == "(": paren_nest += 1
            # hey your too-many-rights isn't MY issue, it's the parser's
            elif letter == ")": paren_nest = max(0, paren_nest - 1)
            elif letter == "," and paren_nest == 0:
                array.append(EquationToken(buffer))
                buffer = []
                continue
            buffer.append(letter)

        array.append(EquationToken(buffer))
        return ArrayToken(array)
