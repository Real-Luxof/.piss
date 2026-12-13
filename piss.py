from sys import argv
from lexer import lex

if len(argv) != 2:
    print("Usage: py piss.py [file]")
    quit()

file = []
with open(argv[1], "r") as f:
    file = lex(f.read())
