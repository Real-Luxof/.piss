"""This thing does NOT just lex but I can't care"""

from string import punctuation
from typing import Optional
from tokens import EquationToken, FunctionToken, GotoToken, IfType, LabelToken, LazyFunctionToken, LazyIfToken, Token, VariableDeclarationToken, LineSeperatorToken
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


def try_match_variable_declare(
    line: str
) -> Optional[VariableDeclarationToken]:
    tokens = line.split(" ")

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
            if not line_str.startswith("else"): return None
            kind_of_if = IfType.ELSE
        else: kind_of_if = IfType.ELIF
    elif not line_str.endswith(" then"): return None

    return LazyIfToken(
        EquationToken(line_str.split(" ")[1:-1:]), # also take out when parsing, like vars!
        [],
        kind_of_if
    )


def try_match_label(
    line_str: str
) -> Optional[LabelToken]:
    return LabelToken(line_str[5::]) if line_str.startswith("LABEL ") else None


def try_match_goto(
    line_str: str
) -> Optional[GotoToken]:
    return GotoToken(line_str[4::]) if line_str.startswith("GOTO ") else None


def lex(
    file_str: str
) -> list[Optional[Token]]:
    """Returns a list of tokens | None, where None = lexing failed."""
    ret = []
    file = trim_lines_and_remove_comments(file_str.split("\n"))
    lines = len(file)
    line_idx = -1

    while line_idx < lines:
        line_idx += 1
        line = file[line_idx]

        if line == "":
            ret.append(LineSeperatorToken())
            continue

        variable = try_match_variable_declare(line)
        function = try_match_function(line)
        if_t = try_match_if(line)
        label = try_match_label(line)
        goto = try_match_goto(line)

        if variable != None:
            ret.append(variable)
        elif function != None:
            if f"end fn {function.name}" not in file[line_idx::]:
                ret.append(None)

            up_to = line_idx
            while file[up_to] != f"end fn {function.name}": up_to += 1
            line_idx = up_to + 1

            function.statements = lex("\n".join(file[line_idx:up_to:]))
            ret.append(function)
        elif if_t != None:
            if "end if" not in file[line_idx::]:
                ret.append(None)

            up_to = line_idx
            while file[up_to] != f"end if": up_to += 1
            line_idx = up_to + 1

            if_t.statements = lex("\n".join(file[line_idx:up_to:]))
            ret.append(if_t)
        elif label != None:
            ret.append(label)
        elif goto != None:
            ret.append(goto)
        else:
            ret.append(None)
        ret.append(LineSeperatorToken())

    return ret
