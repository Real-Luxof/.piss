from typing import Optional
from lib import Result
from math import signbit
from tokens import ArrayToken, EquationToken, IfType, LazyFunctionToken, LazyIfToken, LazyPointerAccessToken, LazyWhileToken, LineSeperatorToken, PointerAccessToken, RigorousWhileToken, Token, TokenType, RigorousFunctionToken, RigorousIfToken, RecursiveToken, UnclosedRecursiveToken, VariableDeclarationToken
from lexer import lex


def get_all_nones(
    lexed_tokens: list[Optional[Token]],
    line: list[int] = [1] # this argument is [1] for an AMAZING reason
) -> list[int]:
    nones: list[int] = []
    for lexed_token in lexed_tokens:
        if lexed_token == None:
            nones.append(line[0])
            continue
        if lexed_token.type() == TokenType.LINE_SEPARATOR:
            line[0] += 1
        elif isinstance(lexed_token, RecursiveToken):
            nones += get_all_nones(lexed_token.nested(), line) # type: ignore

    return nones


def get_all_uncloseds(
    lexed_tokens: list[Optional[Token]],
    line: list[int] = [1] # this comment is green for an AMAZING reason
) -> list[int]:
    uncloseds: list[int] = []
    for lexed_token in lexed_tokens:
        if isinstance(lexed_token, RecursiveToken) and lexed_token.is_unclosed():
            uncloseds.append(line[0])

        if lexed_token == None: continue
        elif lexed_token.type() == TokenType.LINE_SEPARATOR:
            line[0] += 1
        elif isinstance(lexed_token, RecursiveToken):
            uncloseds += get_all_uncloseds(lexed_token.nested(), line) # type: ignore

    return uncloseds


def quickly_verify_these_tokens_normal(
    lexed_tokens: list[Optional[Token]]
) -> Result[list[Token]]:
    nones = get_all_nones(lexed_tokens)
    uncloseds = get_all_uncloseds(lexed_tokens)
    if len(nones) == 0 and len(uncloseds) == 0:
        return Result.ok(lexed_tokens)

    return Result.err("\n".join([f"Nonsensical line (could not tokenize): {l}" for l in nones] + [f"Unclosed nested statement at line (no corresponding \"end\" for this \"then\") {l}" for l in uncloseds]))


# more like validate, to be honest
def parse(
    lexed_tokens: list[Optional[Token]],
    variables_so_far: dict[str, int] = dict(),
    functions_so_far: dict[str, RigorousFunctionToken] = {},
    mutate_args: bool = False
) -> Result[list[Token]]:
    maybe_tokens = quickly_verify_these_tokens_normal(lexed_tokens)
    if maybe_tokens.is_err(): return Result.err(maybe_tokens.msg())
    tokens = maybe_tokens.val()

    parsed_tokens: list[Token] = []
    errs: list[str] = []

    variables: dict[str, int] = variables_so_far if mutate_args else variables_so_far.copy()
    functions: dict[str, RigorousFunctionToken] = functions_so_far if mutate_args else functions_so_far.copy()

    line = 1
    if_chain = False
    for token in tokens:
        if isinstance(token, LineSeperatorToken):
            parsed_tokens.append(token)
            line += 1

        elif isinstance(token, VariableDeclarationToken):
            maybe = EquationToken.of_infix("".join(token.equation.equation))
            if maybe.is_err(): errs.append(f"Error on line {line}, from the equation provided: {maybe.msg()}")
            equation = maybe.val()

            valid_res = equation.validate(variables, functions)
            if len(valid_res[0]) > 0 or len(valid_res[1]) > 0:
                errs.append(f"Error on line {line}: this equation makes use of a number of variables and/or functions that have not been declared yet.\nMissing variables: {", ".join(valid_res[0])}\nMissing functions: {", ".join(valid_res[1])}")

            if token.assignment_op == "=":
                variables[token.var] = 0
            elif token.var not in variables:
                errs.append(f"Error on line {line}: cannot perform {token.assignment_op} on {token.var} because {token.var} does not exist yet!")

            parsed_tokens.append(VariableDeclarationToken(
                token.var,
                token.assignment_op,
                equation
            ))

        elif isinstance(token, LazyPointerAccessToken):
            existing_array = token.name in variables
            if token.assign_op != "=":
                if not existing_array:
                    errs.append(f"Error on line {line}: Cannot perform {token.assign_op} on variable {token.name} when it doesn't exist yet.")
                elif not variables[token.name]:
                    errs.append(f"Error on line {line}: Cannot perform {token.assign_op} on variable {token.name} when it already exists as a non-array.")

            token.start = 0 if token.start == None else token.start
            token.step = 1 if token.step == None else token.step
            array_length: int

            if token.is_array_assignment():
                if token.assign_op != "=":
                    errs.append(f"Error on line {line}: cannot perform {token.assign_op} on arrays.")
                elif token.is_single_index:
                    errs.append(f"Error on line {line}: cannot perform {token.assign_op} on a single index, using arrays.")

                array = []
                for idx in range(len(token.value.array)): # type: ignore # ug
                    ele = token.value.array[idx] # type: ignore # mane i did is_array_assignment()
                    maybe = EquationToken.of_infix("".join(ele.equation))
                    equation: EquationToken
                    if maybe.is_err():
                        errs.append(f"Error on line {line}: the equation in this array, at index {idx}, has a mistake in it: {maybe.msg()}")
                        equation = ele
                    else:
                        equation = maybe.val()
                    is_valid = equation.validate(variables, functions)

                    if len(is_valid[0]) > 0 or len(is_valid[1]) > 0:
                        errs.append(f"Error on line {line}: the equation in this array, at index {idx} makes use of a number of variables and/or functions that have not been declared yet.\nMissing variables: {", ".join(is_valid[0])}\nMissing functions: {", ".join(is_valid[1])}")

                    array.append(equation)

                array_length = len(array)
                token.stop = token.stop if token.stop != None else array_length
                selected_area_len = token.stop - token.start

                if token.name in variables:
                    if array_length > selected_area_len:
                        errs.append(f"Error on line {line}: Array of size {array_length} too big to fit into an area of {selected_area_len}.")
                    elif selected_area_len < array_length:
                        if token.is_string_assignment:
                            array += [EquationToken([str(int.from_bytes(" ".encode("utf-16")))]) for i in range(array_length - selected_area_len)]
                        else:
                            array += [EquationToken(["0"]) for i in range(array_length - selected_area_len)]

                reverse_range = not signbit(token.stop - token.start)
                reverse_step = not signbit(token.step)
                if reverse_range != reverse_step:
                    errs.append(f"Error on line {line}: {"Reverse" if reverse_range else "Normal"} range may not be paired up with {"negative" if reverse_step else "positive"} step in array access.")

                parsed_tokens.append(PointerAccessToken(
                    token.name,
                    token.start,
                    token.stop,
                    token.step,
                    token.assign_op,
                    ArrayToken(array)
                ))
            else:
                maybe = EquationToken.of_infix("".join(token.value.equation)) # type: ignore # come now man
                equation: EquationToken
                if maybe.is_err():
                    errs.append(f"Error on line {line}: {maybe.msg()}")
                    equation = token.value # type: ignore # seriously?
                else:
                    equation = maybe.val()
                is_valid = equation.validate(variables, functions)
                if len(is_valid[0]) > 0 or len(is_valid[1]) > 0:
                    errs.append(f"Error on line {line}: this equation makes use of a number of variables and/or functions that have not been declared yet.\nMissing variables: {", ".join(is_valid[0])}\nMissing functions: {", ".join(is_valid[1])}")

                if token.stop == None:
                    if token.name in variables:
                        token.stop = variables[token.name]
                    else:
                        errs.append(f"Error on line {line}: First-time declaration of an array that does not have an array as the value must specify the end!")

                if token.is_single_index:
                    parsed_tokens.append(PointerAccessToken.of(
                        token.name,
                        token.start,
                        token.assign_op,
                        token.value # type: ignore
                    ))
                elif token.stop != None:
                    parsed_tokens.append(PointerAccessToken(
                        token.name,
                        token.start,
                        token.stop,
                        token.step,
                        token.assign_op,
                        token.value
                    ))

                array_length = abs((token.stop if token.stop != None else 0) - token.start)

            if not existing_array:
                variables[token.name] = array_length

        elif isinstance(token, LazyFunctionToken):
            parsed_statements = parse(token.statements, variables, functions)
            if parsed_statements.is_err(): errs.append(parsed_statements.msg())
            
            functions[token.name] = RigorousFunctionToken(
                token.name,
                token.args,
                parsed_statements.val()
            )

        elif isinstance(token, LazyIfToken):
            kind = token.kind_of_if
            if kind in (IfType.ELIF, IfType.ELSE) and not if_chain:
                errs.append(f"Error on line {line}: {"elif" if kind == IfType.ELIF else "else"}-statement found with no immediately preceding if-statement.")

            maybe = EquationToken.of_infix("".join(token.equation.equation))
            if maybe.is_err(): errs.append(f"Error on line {line}, from the equation provided: {maybe.msg()}")

            equation = maybe.val()
            valid_res = equation.validate(variables, functions)
            if len(valid_res[0]) > 0 or len(valid_res[1]) > 0:
                errs.append(f"Error on line {line}: this equation makes use of a number of variables and/or functions that have not been declared yet.\nMissing variables: {", ".join(valid_res[0])}\nMissing functions: {", ".join(valid_res[1])}")

            parsed_statements = parse(token.statements, variables, functions)
            if parsed_statements.is_err(): errs.append(parsed_statements.msg())
            
            parsed_tokens.append(RigorousIfToken(
                equation,
                parsed_statements.val(),
                token.kind_of_if
            ))

        elif isinstance(token, LazyWhileToken):
            maybe = EquationToken.of_infix("".join(token.equation.equation))
            if maybe.is_err(): errs.append(f"Error on line {line}, in the equation provided: {maybe.msg()}")
            equation = maybe.val()

            valid_res = equation.validate(variables, functions)
            if len(valid_res[0]) > 0 or len(valid_res[1]) > 0:
                errs.append(f"Error on line {line}: this equation makes use of a number of variables and/or functions that have not been declared yet.\nMissing variables: {", ".join(valid_res[0])}\nMissing functions: {", ".join(valid_res[1])}")

            parsed_statements = parse(token.statements, variables, functions)
            if parsed_statements.is_err(): errs.append(parsed_statements.msg())

            parsed_tokens.append(RigorousWhileToken(
                equation,
                parsed_statements.val()
            ))
            

        if token.type() == TokenType.IF:
            if_chain = True
        elif token.type() not in (TokenType.ELIF, TokenType.ELSE, TokenType.LINE_SEPARATOR):
            if_chain = False

    if len(errs) != 0:
        return Result.err("\n".join(errs))

    return Result.ok(parsed_tokens)
