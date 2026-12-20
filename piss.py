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
    # unintended
    raise MemoryError("Uhm no more free regs yahoo")


def equation_to_asm(
    equation: list[str],
    variables: list[str],
    functions: dict[str, RigorousFunctionToken]
) -> Result[list[str]]:
    if len(equation) == 1: return Result.ok([f"mov {equation[0]} OUTPUT"])
    asm = []

    operands = []
    base_bools = ("1", "0")
    booleans = ["1", "0"]

    # we NOT using OVERFLOW
    # (i have the list for order of iteration)
    regs = ["$OUTPUT", "$FREE1", "$FREE2", "$FREE3", "$FREE4", "$FREE5", "$FREE6", "$FREE7", "$FREE8"]
    taken = {"$OUTPUT": False, "$FREE1": False, "$FREE2": False, "$FREE3": False, "$FREE4": False, "$FREE5": False, "$FREE6": False, "$FREE7": False, "$FREE8": False}
    regs_to_variables = {}

    for token in equation:
        if isint(token):
            operands.append(token)

        elif token in variables:
            reg = pick_a_free_reg(regs, taken)
            operands.append(reg)
            asm.append(f"ramo {reg[1::]} {65535 - variables.index(token)}")
            regs_to_variables[reg] = token

        elif token in EquationToken.OPS:
            right = operands.pop()
            left = "" # to check if i just AND-ed booleans later
            left_right = set((right, operands[-1]))
            if token in ("&&", "||") and left_right.issubset(booleans):
                token = "&" if token == "&&" else "|"
            
            if isint(right) and token == "~":
                operands.append(~int(right))
                continue

            elif isint(operands[-1]) and isint(right):
                lefti = int(operands.pop())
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
                    case "&&": new = 1 if bool(lefti) and bool(righti) else 0
                    case "||": new = 1 if bool(lefti) or bool(righti) else 0
                    case "**": new = lefti**righti
                    case "<<": new = lefti << righti
                    case ">>": new = lefti >> righti
                operands.append(str(new))
                continue

            if token in ("+", "-", "*", "/", "%", "==", "!=", "&", "|", "^", "<", ">", "<=", ">="):
                left = operands.pop()
                asm.append(f"{token} {left} {right}")

            elif token == "~":
                asm.append(f"{token} {right}")

            elif token in ("&&", "||"):
                left = operands.pop()
                # right: (0, 1) | isint(right) | "$OUTPUT"
                # left: (0, 1) | isint(left)
                # but isint(left) and isint(right) has already been handled
                # so logically, by this point:
                # right: "$OUTPUT"
                # left: (0, 1) | isint(left) | "$REGISTER"

                if left not in base_bools:
                    free = pick_a_free_reg(regs, taken)
                    asm += [
                        f"mov $OUTPUT {free[1::]}"
                        f"!= {left} 0"
                        f"& $OUTPUT {free[1::]}"
                    ]
                    taken[free] = False
                else:
                    asm.append(f"& $OUTPUT {left}")

            elif token == "**":
                # TODO: impl pow in stdlib
                if not isint(right): return Result.err("The '**' (exponentation) operator MUST have a static right-hand-side operand. For dynamic exponents, look into the 'pow' function in the standard library.")

                left = operands.pop()

                multiplications = []
                righti = int(right)
                while righti % 1 == 0:
                    righti /= 2
                    multiplications.append(f"mul $OUTPUT $OUTPUT")
                for i in range(round(righti * 2) - 1):
                    multiplications.insert(0, f"mul $OUTPUT {right}")
                multiplications.insert(0, f"mul {left} {right}")
                asm += multiplications

            elif token in ("<<", ">>"):
                # TODO: impl shiftleft & shiftright in stdlib
                if not isint(right): return Result.err(f"The '{token}' (bitshift) operator MUST have a static right-hand-side operand. For dynamic bitshifting, look into the 'shift{"left" if token == "<<" else "right"}' function in the standard library.")

                left = operands.pop()
                asm.append(f"{"mul" if token == "<<" else "div"} {left} {2 ** int(right)}")

            elif token == "@":
                asm.append(f"ramo {right} OUTPUT")

            elif token == "#":
                if right not in regs_to_variables.keys(): return Result.err(f"The '#' (reference) operator MUST receive a variable for input, to give its address in RAM.")
                operands.append(variables.index(65535 - regs_to_variables[right]))

            if right in taken.keys():
                taken[right] = False
                if right in regs_to_variables.keys():
                    del regs_to_variables[right]
            if left in taken.keys():
                taken[left] = False
                if left in regs_to_variables.keys():
                    del regs_to_variables[left]

            reg = pick_a_free_reg(regs, taken)
            operands.append(reg)
            if reg == "OUTPUT": continue
            asm.append(f"mov $OUTPUT {reg[1::]}")

            newly_booled = reg if token in ("==", "!=", "<", ">", "<=", ">=") or (token in ("&", "|") and left_right.issubset(booleans)) else ""
            booleans.remove(right)
            if newly_booled != "": booleans.append(reg)

    return Result.ok(asm)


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

            equation_in_asm = equation_to_asm(equation, variables, functions)
            if equation_in_asm.is_err(): return Result.err(equation_in_asm.msg())
            asm += equation_in_asm.val()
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
