from string import punctuation
from typing import Optional
from tokens import TopLevelToken, VariableDeclarationToken, LineSeperatorToken
from lib import isint
import re

def try_match_variable_declare(
    line: str,
    line_no: int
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
        "".join(tokens[2::]).split("")
    )


def lex(
    file_str: str
) -> Optional[list[TopLevelToken]]:
    ret = []
    file = file_str.split("\n")

    for line_idx in range(len(file)):
        line = file[line_idx]

        variable = try_match_variable_declare(line, line_idx + 1)
        ret.append(LineSeperatorToken())

    return ret

if __name__ == "__main__":
    from sys import argv

    if len(argv) != 2:
        print("Usage: py lexer.py [file]")
        quit()

    with open(argv[1], "r") as f:
        print(lex(f.read()))
