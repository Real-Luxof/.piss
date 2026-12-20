from sys import argv
from typing import Optional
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


def pick_a_free_reg(
    regs: list[str],
    taken: dict[str, bool]
) -> str:
    """Does, indeed, mutate the inputs."""
    for reg in regs:
        if taken[reg]: continue
        taken[reg] = True
        return reg
    raise MemoryError("Uhm no more free regs yahoo")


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
    
    # i have the list for order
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
                if isint(left) and isint(right):
                    lefti = int(left)
                    righti = int(right)
                    new = 0
                    match token:
                        case "+": new = lefti + righti
                        case "-": new = lefti - righti
                        case "*": new = lefti * righti
                        case "/": new = lefti / righti
                        case "%": new = lefti % righti
                        case "==": new = 1 if lefti == righti else 0
                        case "!=": new = 1 if lefti != righti else 0
                        case "&": new = lefti & righti
                        case "|": new = lefti | righti
                        case "^": new = lefti ^ righti
                        case "<": new = 1 if lefti < righti else 0
                        case ">": new = 1 if lefti > righti else 0
                        case "<=": new = 1 if lefti <= righti else 0
                        case ">=": new = 1 if lefti >= righti else 0
                    operands.append(str(new))
                else:
                    asm.append(f"{token} {left} {right}")

            elif token == "~":
                asm.append(f"{token} {right}")

            elif token in ("&&", "||"):
                left = operands.pop()
                if isint(left) and isint(right):
                    new = 0
                    leftb = int(left) != 0
                    rightb = int(right) != 0
                    if token == "&&": new = 1 if leftb and rightb else 0
                    else: new = 1 if leftb or rightb else 0
                    operands.append(str(new))
                else:
                    free1 = pick_a_free_reg(regs, taken)
                    free2 = ""
                    leftb = ""
                    rightb = ""

                    if free1 != "$OUTPUT":
                        asm.append(f"mov $OUTPUT {free1[1::]}")

                    if left not in base_bools:
                        leftb = "$OUTPUT"
                        asm.append(f"!= {left} 0")
                        if right not in base_bools:
                            if right == "$OUTPUT":
                                rightb = free1
                            else:
                                free2 = pick_a_free_reg(regs, taken)
                                leftb = free2
                                rightb = "$OUTPUT"
                                asm.append(f"mov $OUTPUT {free2[1::]}")
                                asm.append(f"!= {left} 0")

                    elif right not in base_bools:
                        leftb = left
                        rightb = "$OUTPUT"
                        asm.append(f"!= {right} 0")

                    else:
                        leftb = left
                        rightb = right

                    asm.append(f"{"&" if token == "&&" else "|"} {leftb} {rightb}")

            if right in taken.keys():
                taken[right] = False

            reg = pick_a_free_reg(regs, taken)
            operands.append(reg)
            if reg == "OUTPUT": continue
            asm.append(f"mov $OUTPUT {reg[1::]}")

            newly_booled = reg if token in ("==", "!=", "<", ">", "<=", ">=") or (token in ("&", "|") and left_right.issubset(booleans)) else ""
            booleans.remove(right)
            if newly_booled != "": booleans.append(reg)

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
