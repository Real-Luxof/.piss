from lib import isint, Result

OPS = {
    "add": 1,
    "sub": 2,
    "mult": 3,
    "mov": 4,
    #"ovr": 5,
    #"stp": 6,
    "cmp": 7,
    "jmt": 8,
    "jmp": 9,
    "div": 10,
    "mod": 11,
    "and": 12,
    "or": 13,
    "xor": 14,
    "not": 15,
    "ramo": 16,
    "rami": 17,
    "draw": 18,
    "kbav": 19,
    "kbpl": 20,
    "time": 21,
    "+": 1,
    "-": 2,
    "*": 3,
    "x": 3,
    "/": 10,
    "%": 11,
    "&": 12,
    "|": 13,
    "^": 14,
    "~": 15
}
JUMP_TYPES = {
    "eq": "1",
    "lt": "2",
    "gt": "3",
    "le": "4",
    "ge": "5",
    "always": "6",
    "neq": "7",
    "==": "1",
    "<=": "2",
    ">=": "3",
    "less": "4",
    "<": "4",
    "greater": "5",
    ">": "5",
    "!=": "7"
}
REGS = {
    "output": "1",
    "overflow": "2",
    "free1": "3",
    "free2": "4",
    "free3": "5",
    "free4": "6",
    "free5": "7",
    "free6": "8",
    "free7": "9",
    "free8": "10",
    "logic": "11",
    "reg1": "1",
    "reg2": "2",
    "reg3": "3",
    "reg4": "4",
    "reg5": "5",
    "reg6": "6",
    "reg7": "7",
    "reg8": "8",
    "reg9": "9",
    "reg10": "10",
    "reg11": "11",
    # these aren't registers but you couldn't pay me to care
    # (you probably could but i'm not getting paid)
    "param1": "1",
    "param2": "2"
}


def remove_comments_and_trim_lines(lines: list[str]) -> list[str]:
    new_lines = lines.copy()

    for line_idx in range(len(lines)):
        line = lines[line_idx]
        
        if ";" in line:
            line = line[:line.index(";"):]

        for char_idx in range(len(line)):
            char = line[0]
            
            if char != " ": break
            line = line[1::]

        for char_idx in range(len(line)):
            char = line[-1]
            
            if char != " ": break
            line = line[:-1:]

        new_lines[line_idx] = line

    return lines


def validate_and_preprocess_all_labels(lines: list[str]) -> Result[list[str]]:
    labels = {}
    new_lines = lines.copy()

    for line_idx in range(len(lines)):
        line = lines[line_idx]

        if line.startswith(":"):
            if len(line.split(" ")) > 1:
                return Result.err(f"Label \"{line}\" on line {line_idx + 1} contains whitespace.")
            labels[line] = line_idx + 1
            new_lines[line_idx] = ""

    for line_idx in range(len(lines)):
        line = lines[line_idx]
        sline = line.split(" ")
        
        if sline[0].lower() == "jmp" and sline[1].startswith(":"):
            if sline[1] not in labels.keys():
                return Result.err(f"Non-existent label \"{sline[1]}\" used by jmp instruction on line {line_idx + 1}.")

            new_lines[line_idx] = line.replace(sline[1], str(labels[sline[1]]))

    return Result.ok(new_lines)


def validate_and_preprocess_jmt(line: str) -> Result[str]:
    sline = line.split(" ")

    if not line.startswith("jmt "): return Result.ok(line)
    elif isint(line.removeprefix("jmt ")): return Result.ok(line)
    elif sline[1] not in JUMP_TYPES.keys(): return Result.err(f"\"{line.removeprefix("jmt ")}\" is an invalid argument for op jmt.")

    return Result.ok("jmt " + JUMP_TYPES[line.removeprefix("jmt ")])


def check_and_preprocess_nums_and_regs(line: str) -> Result[str]:
    sline = line.split(" ")
    for word_idx in range(len(sline)):
        word = sline[word_idx]

        if word.startswith("0x"):
            if not isint(word, 16):
                return Result.err(f"{word} is NOT a valid hexadecimal number.")
            sline[word_idx] = str(int(word, 16))

        elif word.startswith("0o"):
            if not isint(word, 8):
                return Result.err(f"{word} is NOT a valid octal number.")
            sline[word_idx] = str(int(word, 8))

        elif word.startswith("0b"):
            if not isint(word, 2):
                return Result.err(f"{word} is NOT a valid binary number.")
            sline[word_idx] = str(int(word, 2))

        elif word in REGS.keys():
            sline[word_idx] = REGS[word]

        elif word.removeprefix("$") in REGS.keys():
            sline[word_idx] = "$" + REGS[word.removeprefix("$")]

    return Result.ok(" ".join(sline))


def pad_left_to_16(string: str) -> str:
    if 16 - len(string) <= 0: return string
    new_string = string
    for i in range(16 - len(string)):
        new_string = "0" + new_string
    return new_string


def to_binary(line: str) -> Result[str]:
    sline = line.split(" ")
    op = ""
    a = ""

    if sline[0] not in OPS.keys():
        return Result.err(f"{sline[0]} is not an existing opcode.")

    op = "0b" + pad_left_to_16(bin(int(OPS[sline[0]]))[2::])

    if len(sline) < 2: return Result.ok(op + "0" * 32)
    a = sline[1]
    if a.startswith("$"):
        op = "0b1" + op[3::]
        a = a[1::]
    a = pad_left_to_16(bin(int(a))[2::])

    if len(sline) < 3: return Result.ok(op + "0" * 16 + a)
    b = sline[2]
    if b.startswith("$"):
        op = "0b" + op[2] + "1" + op[4::]
        b = b[1::]
    b = pad_left_to_16(bin(int(b))[2::])

    return Result.ok(op + b + a)


def ass(file: str) -> Result[str]:
    lines = remove_comments_and_trim_lines(file.lower().splitlines())
    hex_lines = []

    maybe_labels_processed = validate_and_preprocess_all_labels(lines)
    if maybe_labels_processed.is_ok(): lines = maybe_labels_processed.val()
    else: return Result.err(maybe_labels_processed.msg())

    for line_idx in range(len(lines)):
        line = lines[line_idx]

        if line == "":
            hex_lines.append("0")
            continue

        maybe_nums_and_regs_processed = check_and_preprocess_nums_and_regs(line)
        if maybe_nums_and_regs_processed.is_ok(): line = maybe_nums_and_regs_processed.val()
        else: return Result.err(f"Error at line {line_idx + 1}: {maybe_nums_and_regs_processed.msg()}")
        
        maybe_jmt = validate_and_preprocess_jmt(line)
        if maybe_jmt.is_ok(): line = maybe_jmt.val()
        else: return Result.err(f"Error at line {line_idx + 1}: {maybe_jmt.msg()}")

        maybe_binary = to_binary(line)
        if maybe_binary.is_ok(): line = maybe_binary.val()
        else: return Result.err(f"Error at line {line_idx + 1}: {maybe_binary.msg()}")

        hex_lines.append(hex(int(line, 2))[2::])

    return Result.ok("\n".join(hex_lines))

if __name__ == "__main__":
    from sys import argv

    if len(argv) != 2:
        print("Usage: py ass.py [file]")
        quit()

    with open(argv[1], "r") as f:
        maybe_assembly = ass(f.read())

    if maybe_assembly.is_err():
        print("Error!")
        print(maybe_assembly.msg())
        quit()

    with open(argv[1][:argv[1].index("."):] + ".hex" if "." in argv[1] else argv[1] + ".hex", "w") as f:
        f.write("v2.0 raw\n" + maybe_assembly.val())
