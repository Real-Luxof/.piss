from typing import Optional
from lib import Result
from tokens import EquationToken, IfType, LazyFunctionToken, LazyIfToken, LazyWhileToken, RigorousWhileToken, Token, TokenType, RigorousFunctionToken, RigorousIfToken, RecursiveToken, UnclosedRecursiveToken, VariableDeclarationToken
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
    variables_so_far: set[str] = set(),
    functions_so_far: dict[str, RigorousFunctionToken] = {},
    mutate_args: bool = False
) -> Result[list[Token]]:
    maybe_tokens = quickly_verify_these_tokens_normal(lexed_tokens)
    if maybe_tokens.is_err(): return Result.err(maybe_tokens.msg())
    tokens = maybe_tokens.val()

    parsed_tokens: list[Token] = []
    errs: list[str] = []

    variables: set[str]
    functions: dict[str, RigorousFunctionToken]
    if mutate_args:
        variables = variables_so_far
        functions = functions_so_far
    else:
        variables = variables_so_far.copy()
        functions = functions_so_far.copy()
    line = 1
    if_chain = False
    for token in tokens:
        match token.type():
            case TokenType.LINE_SEPARATOR:
                parsed_tokens.append(token)
                line += 1

            case TokenType.VARIABLE_DECLARATION:
                # of course it is, whatever do you mean?
                var_token: VariableDeclarationToken = token # type: ignore

                maybe = EquationToken.of_infix(var_token.equation.equation)
                if maybe.is_err(): errs.append(f"Error on line {line}, from the equation provided: {maybe.msg()}")
                equation = maybe.val()

                valid_res = equation.validate(variables, functions.keys())
                if len(valid_res[0]) > 0 or len(valid_res[1]) > 0:
                    errs.append(f"Error on line {line}: this equation makes use of a number of variables and/or functions that have not been declared yet.\nMissing variables: {", ".join(valid_res[0])}\nMissing functions: {", ".join(valid_res[1])}")

                if var_token.assignment_op == "=":
                    variables.add(var_token.var)
                elif var_token.var not in variables:
                    errs.append(f"Error on line {line}: cannot perform {var_token.assignment_op} on {var_token.var} because {var_token.var} does not exist yet!")

                parsed_tokens.append(VariableDeclarationToken(
                    var_token.var,
                    var_token.assignment_op,
                    equation
                ))

            case TokenType.FUNCTION:
                func_token: LazyFunctionToken = token # type: ignore
                parsed_statements = parse(func_token.statements, variables, functions)
                if parsed_statements.is_err(): errs.append(parsed_statements.msg())
                
                functions[func_token.name] = RigorousFunctionToken(
                    func_token.name,
                    func_token.args,
                    parsed_statements.val()
                )

            case TokenType.IF | TokenType.ELIF | TokenType.ELSE:
                if_token: LazyIfToken = token # type: ignore
                kind = if_token.kind_of_if
                if kind in (IfType.ELIF, IfType.ELSE) and not if_chain:
                    errs.append(f"Error on line {line}: {"elif" if kind == IfType.ELIF else "else"}-statement found with no immediately preceding if-statement.")

                equation = EquationToken.of_infix(if_token.equation.equation)
                if equation.is_err(): errs.append(f"Error on line {line}, from the equation provided: {equation.msg()}")

                valid_res = equation.val().validate(variables, functions.keys())
                if len(valid_res[0]) > 0 or len(valid_res[1]) > 0:
                    errs.append(f"Error on line {line}: this equation makes use of a number of variables and/or functions that have not been declared yet.\nMissing variables: {", ".join(valid_res[0])}\nMissing functions: {", ".join(valid_res[1])}")

                parsed_statements = parse(if_token.statements, variables, functions)
                if parsed_statements.is_err(): errs.append(parsed_statements.msg())
                
                parsed_tokens.append(RigorousIfToken(
                    equation.val(),
                    parsed_statements.val(),
                    if_token.kind_of_if
                ))

            case TokenType.WHILE:
                while_token: LazyWhileToken = token # type: ignore
                equation = EquationToken.of_infix(while_token.equation.equation)
                if equation.is_err(): errs.append(f"Error on line {line}, in the equation provided: {equation.msg()}")

                valid_res = equation.val().validate(variables, functions.keys())
                if len(valid_res[0]) > 0 or len(valid_res[1]) > 0:
                    errs.append(f"Error on line {line}: this equation makes use of a number of variables and/or functions that have not been declared yet.\nMissing variables: {", ".join(valid_res[0])}\nMissing functions: {", ".join(valid_res[1])}")

                parsed_statements = parse(while_token.statements, variables, functions)
                if parsed_statements.is_err(): errs.append(parsed_statements.msg())

                parsed_tokens.append(RigorousWhileToken(
                    equation.val(),
                    parsed_statements.val()
                ))

        if token.type() == TokenType.IF:
            if_chain = True
        elif token.type() not in (TokenType.ELIF, TokenType.ELSE, TokenType.LINE_SEPARATOR):
            if_chain = False

    if len(errs) != 0:
        return Result.err("\n".join(errs))

    return Result.ok(parsed_tokens)
