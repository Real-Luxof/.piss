from sys import argv
from lexer import lex
from lib import Result, isint
from parser import parse
from tokens import EquationToken, RigorousFunctionToken, VariableDeclarationToken

# callstack shenanigans
how2gtfoutofafn = """; Evil
ramo LOGICAL <LAST_INSTR_ADDRESS_ADDRESS>
sub $LOGICAL 1
rami $OUTPUT <LAST_INSTR_ADDRESS_ADDRESS>
ramo OUTPUT $LOGICAL
jmp ALWAYS $OUTPUT"""
how2gtfinafn = """; Yet another evil
ramo LOGICAL <LAST_INSTR_ADDRESS_ADDRESS>
add $LOGICAL 1
rami $OUTPUT <LAST_INSTR_ADDRESS_ADDRESS>
ramo OUTPUT $LOGICAL
jmp ALWAYS $OUTPUT"""


def equation_to_asm(
    equation: list[str],
    variables: list[str],
    functions: dict[str, RigorousFunctionToken]
) -> list[str]:
    if len(equation) == 1: return [f"mov {equation[0]} OUTPUT"]
    asm = []

    operands = []
    base_bools = ("1", "0")
    booleans = ["1", "0"]
    # we NOT using OVERFLOW
    regs = ["$OUTPUT", "$FREE1", "$FREE2", "$FREE3", "$FREE4", "$FREE5", "$FREE6", "$FREE7", "$FREE8"]
    taken = {"$OUTPUT": False, "$FREE1": False, "$FREE2": False, "$FREE3": False, "$FREE4": False, "$FREE5": False, "$FREE6": False, "$FREE7": False, "$FREE8": False}

    for token in equation:
        if isint(token):
            operands.append(token)

        elif token in variables:
            for reg in regs:
                if not taken[reg]:
                    taken[reg] = True
                    operands.append(reg)
                    asm.append(f"ramo {reg[1::]} {variables.index(token) + 1}")
                    break

        elif token in EquationToken.OPS:
            right = operands.pop()
            left = "" # to check if we just AND-ed booleans later
            left_right = set((right, operands[-1]))
            if token in ("&&", "||") and left_right.issubset(booleans):
                token = "&" if token == "&&" else "|"

            if token in ("+", "-", "*", "/", "%", "==", "!=", "&", "|", "^", "<", ">", "<=", ">="):
                left = operands.pop()
                asm.append(f"{token} {left} {right}")
                taken[left] = not left.startswith("$")
                taken[right] = not right.startswith("$")

            elif token in ("~"):
                asm.append(f"{token} {right}")
                taken[right] = not right.startswith("$")

            for reg in regs:
                if taken[reg]: continue
                taken[reg] = True
                operands.append(reg)
                if reg == "OUTPUT": break
                asm.append(f"mov $OUTPUT {reg[1::]}")

                if token in ("==", "!=", "<", ">", "<=", ">="):
                    booleans.append(reg)
                elif token in ("&", "|") and left_right.issubset(booleans):
                    booleans.append(reg)
                if right in booleans and right not in base_bools: booleans.remove(right)

    return asm


def compile(file: str) -> Result[list[str]]:
    variable_names = set()
    functions = {}

    AST_maybe = parse(lex(file), variable_names, functions, True)
    if AST_maybe.is_err(): return Result.err(AST_maybe.msg())
    AST = AST_maybe.val()

    variables = list(variable_names)

    assembly: list[str] = []
    
    for token in AST:
        if isinstance(token, VariableDeclarationToken):
            assembly.append(f"; {token.var} {token.assignment_op} {" ".join(token.equation.equation)}")
            equation = token.equation.equation
            if token.assignment_op != "=":
                equation = [token.var] + equation + [token.assignment_op[:-1:]]

            assembly += equation_to_asm(equation, variables, functions)
            assembly.append(f"rami $OUTPUT {variables.index(token.var) + 1}")

    return Result.ok(assembly)

if __name__ == "__main__":
    if len(argv) != 2:
        print("Usage: py piss.py [file]")
        quit()

    file = []
    with open(argv[1], "r") as f:
        file = f.read()
    asm = compile(file)
    if asm.is_err():
        print(asm.msg())
        quit()
    with open((argv[1][:argv[1].index("."):] if "." in argv[1] else argv[1]) + ".casm", "w") as f:
        f.write("\n".join(asm.val()))
