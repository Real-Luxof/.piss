from sys import argv
from typing import Optional
from math import signbit
from lexer import lex
from lib import Result, Variable, isint
from parser import parse
from tokens import ArrayToken, EquationToken, IfType, LineSeperatorToken, PointerAccessToken, RigorousFunctionToken, RigorousIfToken, RigorousWhileToken, Token, VariableDeclarationToken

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


def do_math_quick(
    op: str,
    righti: int,
    lefti: int = 0
) -> str:
    match op:
        case "+": return str(lefti + righti)
        case "-": return str(lefti - righti)
        case "*": return str(lefti * righti)
        case "/": return str(lefti / righti)
        case "%": return str(lefti % righti)
        case "==": return str(1 if lefti == righti else 0)
        case "!=": return str(1 if lefti != righti else 0)
        case "&": return str(lefti & righti)
        case "|": return str(lefti | righti)
        case "^": return str(lefti ^ righti)
        case "<": return str(1 if lefti < righti else 0)
        case ">": return str(1 if lefti > righti else 0)
        case "<=": return str(1 if lefti <= righti else 0)
        case ">=": return str(1 if lefti >= righti else 0)
        case "&&": return str(1 if bool(lefti) and bool(righti) else 0)
        case "||": return str(1 if bool(lefti) or bool(righti) else 0)
        case "**": return str(lefti**righti)
        case "<<": return str(lefti << righti)
        case ">>": return str(lefti >> righti)
        case "!": return str(1 if not bool(righti) else 0)
        case "~": return str(~righti)
        case _: raise ValueError("Whadafuq")

def equation_to_asm(
    equation: list[str],
    variables: dict[str, Variable],
    functions: dict[str, RigorousFunctionToken]
) -> Result[list[str]]:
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
            asm.append(f"ramo {variables[token].index} {reg[1::]}")
            regs_to_variables[reg] = token

        elif token in EquationToken.OPS:
            right = operands.pop()
            left = operands[-1] if len(operands) > 0 else ""
            left_right = set((right, left)) # to check if i just AND-ed booleans later
            if token in ("&&", "||") and left_right.issubset(booleans):
                token = "&" if token == "&&" else "|"
            
            if isint(right) and token in ("!", "~"):
                operands.append(do_math_quick(token, int(right)))
                continue

            elif isint(left) and isint(right):
                operands.append(do_math_quick(token, int(right), int(operands.pop())))
                continue

            if token in ("+", "-", "*", "/", "%", "==", "!=", "&", "|", "^", "<", ">", "<=", ">="):
                left = operands.pop()
                asm.append(f"{token} {left} {right}")

            elif token == "!":
                asm.append(f"~ {right}" if right in booleans else f"== {right} 0")

            elif token == "~":
                asm.append(f"{token} {right}")

            elif token == "@":
                if not taken["$OUTPUT"]:
                    asm.append(f"ramo {right} OUTPUT")
                else:
                    if right in taken.keys():
                        taken[right] = False
                    free = pick_a_free_reg(regs, taken)
                    asm.append(f"ramo {right} {free}")
                    # hacky but i don't want to stick a continue here
                    taken[free] = False

            elif token == "#":
                if right not in regs_to_variables.keys(): return Result.err(f"The '#' (reference) operator MUST receive a variable for input, to give its address in RAM.")
                operands.append(variables[regs_to_variables[right]].index)

            elif token in ("&&", "||"):
                left = operands.pop()
                # right: (0, 1) | isint(right) | "$OUTPUT"
                # left: (0, 1) | isint(left)
                # but isint(left) and isint(right) has already been handled
                # so logically, by this point:
                # right: "$OUTPUT" | "$REGISTER"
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
            # wait, why did these three lines exist?
            #if reg == "$OUTPUT": continue
            #print("gah")
            #asm.append(f"mov $OUTPUT {reg[1::]}")

            newly_booled = reg if token in ("==", "!=", "<", ">", "<=", ">=") or (token in ("&", "|") and left_right.issubset(booleans)) else ""
            if right in booleans: booleans.remove(right)
            if newly_booled != "": booleans.append(reg)

    if len(operands) == 1 and len(asm) == 0: return Result.ok([f"mov {operands[0]} OUTPUT"])

    return Result.ok(asm)


def compile_tokens(
    AST: list[Token],
    variables: dict[str, Variable],
    functions: dict[str, RigorousFunctionToken],
    if_counter: int = 0,
    while_counter: int = 0
) -> Result[list[str]]:
    assembly: list[str] = []

    current_if_chain_ending_lines = [] # to rewire as i find elifs and elses

    line = 1
    for token in AST:
        if (not isinstance(token, RigorousIfToken) or token.kind_of_if == IfType.IF) and not isinstance(token, LineSeperatorToken):
            current_if_chain_ending_lines = []

        if isinstance(token, LineSeperatorToken):
            line += 1
            continue

        elif isinstance(token, VariableDeclarationToken):
            assembly.append(f"; {token.var} {token.assignment_op} {" ".join(token.equation.equation)}")
            equation = token.equation.equation
            if token.assignment_op != "=":
                equation = [token.var] + equation + [token.assignment_op[:-1:]]

            equation_in_asm = equation_to_asm(equation, variables, functions)
            if equation_in_asm.is_err(): return Result.err(f"{line}: {equation_in_asm.msg()}")
            assembly += equation_in_asm.val()
            assembly.append(f"rami $OUTPUT {variables[token.var].index}")

        elif isinstance(token, RigorousIfToken):
            kind_of_if = ""
            match token.kind_of_if:
                case IfType.IF: kind_of_if = "if"
                case IfType.ELIF: kind_of_if = "elif"
                case IfType.ELSE: kind_of_if = "else"
            assembly.append(f"; {kind_of_if}{" (" + " ".join(token.equation.equation) + ")" if token.kind_of_if != IfType.ELSE else ""} then ... end")

            if token.kind_of_if != IfType.ELSE:
                equation_in_asm = equation_to_asm(token.equation.equation, variables, functions)
                if equation_in_asm.is_err(): return Result.err(f"{line}: {equation_in_asm.msg()}")
                assembly += equation_in_asm.val()

                assembly += [
                    "~ $OUTPUT",
                    f"jmp $OUTPUT :IF-END-{if_counter}"
                ]

            more_assembly = compile_tokens(token.statements, variables, functions, if_counter + 1, while_counter)
            if more_assembly.is_err(): return Result.err(more_assembly.msg())
            assembly += more_assembly.val() + [f":IF-END-{if_counter}"]

            if token.kind_of_if != IfType.IF:
                assembly.insert(current_if_chain_ending_lines[-1], f"jmp 1 :IF-END-{if_counter}")

                for i in range(len(current_if_chain_ending_lines) - 1):
                    line = current_if_chain_ending_lines[i]
                    assembly[i + line] = f"jmp 1 :IF-END-{if_counter}"

            current_if_chain_ending_lines.append(len(assembly) - 1)
            if_counter += 1

        elif isinstance(token, RigorousWhileToken):
            equation = equation_to_asm(token.equation.equation, variables, functions)
            inner_asm = compile_tokens(token.statements, variables, functions, if_counter, while_counter + 1)
            if equation.is_err(): return Result.err(f"{line}: {equation.msg()}")
            elif inner_asm.is_err(): return Result.err(inner_asm.msg())

            assembly += [
                f"; while ({" ".join(token.equation.equation)}) do ... end",
                f":WHILE-{while_counter}"
            ] + equation.val() + [
                "~ $OUTPUT",
                f"jmp $OUTPUT :WHILE-END-{while_counter}"
            ] + inner_asm.val() + [
                f"jmp 1 :WHILE-{while_counter}",
                f":WHILE-END-{while_counter}"
            ]
            while_counter += 1

        elif isinstance(token, PointerAccessToken):
            assembly.append(f"; {token.name}[{token.start}:{token.stop}:{token.step}] {token.assign_op} ")
            variable = variables[token.name]
            ram_idx = variable.index

            if isinstance(token.value, EquationToken):
                assembly[-1] += "".join(token.value.equation)
                equation = equation_to_asm(token.value.equation, variables, functions)
                if equation.is_err(): return Result.err(f"{line}: {equation.msg()}")

                value = "$OUTPUT"
                if len(equation.val()) == 1: value = equation.val()[0].split(" ")[1]
                else: assembly += equation.val()
                assembly += [f"rami {value} {ram_idx + i}" for i in range(token.start, token.stop, token.step)]
                continue

            assembly[-1] += f"[{", ".join(["".join(equation.equation) for equation in token.value.array])}]"
            for element_idx in range(len(token.value.array)):
                element = token.value.array[element_idx]

                asm = equation_to_asm(element.equation, variables, functions)
                if asm.is_err(): return Result.err(f"{line}: {asm.msg()}")
                elif len(asm.val()) == 1:
                    assembly += [f"rami {asm.val()[0].split(" ")[1]} {ram_idx + token.start + element_idx}"]
                else:
                    assembly += asm.val() + [f"rami $OUTPUT {ram_idx + token.start + element_idx}"]


    return Result.ok(assembly)


def compile(file: str) -> Result[list[str]]:
    variables_to_be_mapped = {}
    functions = {}

    AST_maybe = parse(lex(file), variables_to_be_mapped, functions, True)
    if AST_maybe.is_err(): return Result.err(AST_maybe.msg())
    AST = AST_maybe.val()

    variables = {}
    index = 0
    for key in variables_to_be_mapped.keys():
        size = variables_to_be_mapped[key]
        variables[key] = Variable(index, size)
        index += max(1, size) # uhh non-arrays have size 0

    compiled = compile_tokens(AST, variables, functions)
    if compiled.is_err(): return Result.err(compiled.msg())
    return Result.ok(compiled.val())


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
