"""This thing does NOT just lex but I can't care"""

from string import punctuation
from typing import Optional
from tokens import ArrayToken, EquationToken, FunctionToken, IfType, LazyFunctionToken, LazyIfToken, LazyWhileToken, PointerAccessToken, RecursiveToken, Token, UnclosedFunctionToken, UnclosedIfToken, UnclosedWhileToken, VariableDeclarationToken, LineSeperatorToken
from lib import isint
import re


def trim_lines_and_remove_comments(
    lines: list[str]
) -> list[str]:
    new_lines = []

    for line in lines:
        new_line = line

        if "//" in new_line:
            new_line = new_line[:new_line.index("//"):]

        while new_line.startswith(" "):
            new_line = new_line[1::]
        while new_line.endswith(" "):
            new_line = new_line[:-1:]

        new_lines.append(new_line)

    return new_lines


def turn_all_chars_to_nums(file_str: str) -> str:
    match = re.match("'.'", file_str)
    while match != None:
        file_str = file_str.replace(match.group(), str(int.from_bytes(match.group()[1].encode('utf-16-le'))))
        match = re.match("'.'", file_str)
    return file_str


def try_match_variable_declare(
    line: str
) -> Optional[VariableDeclarationToken]:
    tokens = line.split(" ")
    while "" in tokens: tokens.remove("")
    if len(tokens) < 3: return None

    for special_char in punctuation:
        if special_char in tokens[0]:
            #return f"Variable names may not contain any special characters, yet \"{tokens[0]}\" in \"{line}\" at line number {line_no} was found."
            return None

    if isint(tokens[0][:1:]):
            #return f"Variable names may not start with numbers, yet \"{tokens[0]}\" in \"{line}\" at line number {line_no} was found."
            return None

    elif tokens[1] not in ("+=", "-=", "*=", "/=", "%=", "**=" "^=", "&=", "|=", "="):
        #return f"Invalid variable assignment operator found: \"{tokens[1]}\" in \"{line}\" at line number {line_no}."
        return None

    return VariableDeclarationToken(
        tokens[0],
        tokens[1],
        # i shouldn't be doing this
        # but i'll just throw errors in the parser later
        EquationToken(tokens[2::])
    )


# Fortran-like array ptr access :)
def try_match_ptr_access(
    line: str
) -> Optional[PointerAccessToken]:
    tokens = line.split(" ")
    while "" in tokens: tokens.remove("")
    if len(tokens) < 3: return None

    name_and_access = tokens[0]
    if "[" not in name_and_access or not name_and_access.endswith("]"): return None

    name = name_and_access[:name_and_access.index("["):]
    access = name_and_access[name_and_access.index("[") + 1:-1:]
    access_pieces = access.split(":")
    if len(access_pieces) > 3 or not all([isint(ele) or ele == "" for ele in access_pieces]): return None
    access_pieces = [None if not isint(ele) else int(ele) for ele in access_pieces]
    while len(access_pieces) < 3: access_pieces.append(None)

    assigner = tokens[1]
    value = line[line.index(tokens[2])::]

    if assigner in ("+=", "-=", "*=", "/=", "%=", "**=") or (assigner == "=" and not (value.startswith("\"") or value.startswith("["))):
        if (value.startswith("\"") and value.endswith("\"")) or (value.startswith("[") and value.endswith("]")): return None
        return PointerAccessToken(
            name,
            access_pieces[0],
            access_pieces[1],
            access_pieces[2],
            assigner,
            EquationToken(list(value))
        )
    else:
        pass_in: ArrayToken

        if value.startswith("\"") and value.endswith("\""):
            pass_in = ArrayToken.of_string(value[1:-1:])
        elif value.startswith("[") and value.endswith("]"):
            pass_in = ArrayToken.of_array(re.findall(ArrayToken.REGEX, value[1:-1:]))
        else:
            return None

        return PointerAccessToken(
            name,
            access_pieces[0],
            access_pieces[1],
            access_pieces[2],
            assigner,
            pass_in
        )


def try_match_function(
    line: str
) -> Optional[LazyFunctionToken]:
    match = re.match(FunctionToken.REGEX, line)
    if match == None: return None
    args = []
    arguments_match = re.finditer(FunctionToken.ARGUMENTS_REGEX, match.group("args"))
    for match in arguments_match:
        args.append(match.group("name"))

    return LazyFunctionToken(
        match.group("name"),
        args,
        []
    )


def try_match_if(
    line_str: str
) -> Optional[LazyIfToken]:
    kind_of_if = IfType.IF
    if not line_str.startswith("if "):
        if not line_str.startswith("elif "):
            if not line_str.startswith("else "): return None
            kind_of_if = IfType.ELSE
        else: kind_of_if = IfType.ELIF
    elif not line_str.endswith(" then"): return None

    return LazyIfToken(
        EquationToken(" ".join(line_str.split(" ")[1:-1:])[1:-1:].split(" ")), # also take out when parsing, like vars!
        [],
        kind_of_if
    )


def try_match_while(
    line_str: str
) -> Optional[LazyWhileToken]:
    if not line_str.startswith("while ") or not line_str.endswith(" do"): return None
    return LazyWhileToken(
        EquationToken(" ".join(line_str.split(" ")[1:-1:])[1:-1:].split(" ")), # once again, parse later.
        []
    )


def lex_lines(
    lines: list[str],
    at_idx: list[int] = [-1]
) -> tuple[list[Optional[Token]], bool]:
    """Returns the tokens, and whether or not this scope was closed properly (with an `end`) for parsing."""
    tokens: list[Optional[Token]] = []

    while at_idx[0] < len(lines) - 1:
        at_idx[0] += 1
        line = lines[at_idx[0]]

        if line == "":
            tokens.append(LineSeperatorToken())
            continue
        elif line == "end":
            return (tokens, True)

        variable = try_match_variable_declare(line)
        function = try_match_function(line)
        if_t = try_match_if(line)
        while_t = try_match_while(line)

        if variable != None:
            tokens.append(variable)

        elif function != None:
            nested_tokens = lex_lines(lines, at_idx)
            if nested_tokens[1]:
                function.statements = nested_tokens[0]
                tokens.append(function)
            else:
                tokens.append(UnclosedFunctionToken(nested_tokens[0]))

        elif if_t != None:
            nested_tokens = lex_lines(lines, at_idx)
            if nested_tokens[1]:
                if_t.statements = nested_tokens[0]
                tokens.append(if_t)
            else:
                tokens.append(UnclosedIfToken(nested_tokens[0], if_t.kind_of_if))

        elif while_t != None:
            nested_tokens = lex_lines(lines, at_idx)
            if nested_tokens[1]:
                while_t.statements = nested_tokens[0]
                tokens.append(while_t)
            else:
                tokens.append(UnclosedWhileToken(nested_tokens[0]))

        else:
            tokens.append(None)
        tokens.append(LineSeperatorToken())

    return (tokens, False)


def lex(
    file_str: str
) -> list[Optional[Token]]:
    """Returns a list of tokens | None, where None = lexing failed."""

    return lex_lines(
        trim_lines_and_remove_comments(turn_all_chars_to_nums(file_str).split("\n"))
    )[0]
