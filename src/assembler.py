"""Assembler for educational virtual machine UVM, variant 32.

Each instruction is encoded as five little-endian bytes: six low bits
hold the opcode, followed by the unsigned operand field B.
"""

import argparse
import json
from pathlib import Path


INSTRUCTION_BYTES = 5
OPCODE_BITS = 6
MIN_OPERAND = 0
EXPECTED_TOKENS = 2
COMMENT_MARKER = "#"

# B occupies bits 6..35, 6..20 or 6..19, depending on the opcode.
COMMANDS = {
    "LOAD_CONST": {"opcode": 31, "bits": 30},
    "READ_MEM": {"opcode": 55, "bits": 15},
    "WRITE_MEM": {"opcode": 40, "bits": 14},
    "BITWISE_NOT": {"opcode": 18, "bits": 14},
}


def translate(source: str) -> list[dict[str, int | str]]:
    """Parse source text into a JSON-compatible intermediate representation.

    Empty lines and #-comments are ignored. Each instruction consists of
    an opcode mnemonic and one non-negative decimal/hex/binary operand.
    """
    instructions = []
    for line_number, original_line in enumerate(source.splitlines(), start=1):
        line = original_line.split(COMMENT_MARKER, maxsplit=1)[0].strip()
        if not line:
            continue

        tokens = line.split()
        if len(tokens) != EXPECTED_TOKENS:
            raise ValueError(
                f"Строка {line_number}: ожидаются название команды и операнд"
            )

        command, operand_text = tokens
        command = command.upper()
        if command not in COMMANDS:
            raise ValueError(f"Строка {line_number}: неизвестная команда {command}")

        try:
            # Base 0 accepts prefixes 0x/0b/0o; ordinary digits are decimal.
            operand = int(operand_text, 0) if operand_text.lower().startswith(
                ("0x", "0b", "0o")
            ) else int(operand_text, 10)
        except ValueError as exc:
            raise ValueError(
                f"Строка {line_number}: некорректный операнд {operand_text}"
            ) from exc

        field_bits = COMMANDS[command]["bits"]
        maximum = (1 << field_bits) - 1
        if not MIN_OPERAND <= operand <= maximum:
            raise ValueError(
                f"Строка {line_number}: значение B={operand} вне диапазона "
                f"0..{maximum} ({field_bits} бит)"
            )

        instructions.append({
            "command": command,
            "A": COMMANDS[command]["opcode"],
            "B": operand,
        })
    return instructions


def encode_instruction(instruction: dict[str, int | str]) -> bytes:
    """Encode a validated intermediate command into exactly five bytes."""
    name = instruction["command"]
    if name not in COMMANDS:
        raise ValueError(f"Неизвестная команда: {name}")

    opcode = instruction["A"]
    operand = instruction["B"]
    spec = COMMANDS[name]
    maximum = (1 << spec["bits"]) - 1
    if opcode != spec["opcode"] or not MIN_OPERAND <= operand <= maximum:
        raise ValueError(f"Некорректное промежуточное представление: {instruction}")

    word = opcode | (operand << OPCODE_BITS)
    return word.to_bytes(INSTRUCTION_BYTES, byteorder="little", signed=False)


def assemble(instructions: list[dict[str, int | str]]) -> bytes:
    """Concatenate encoded UVM commands into a binary program."""
    return b"".join(encode_instruction(item) for item in instructions)


def main(argv: list[str] | None = None) -> None:
    """Run the assembler CLI and optionally show the intermediate JSON."""
    parser = argparse.ArgumentParser(description="Ассемблер УВМ, вариант 32")
    parser.add_argument("source", help="Путь к исходному файлу .asm")
    parser.add_argument("output", help="Путь к выходному файлу .bin")
    parser.add_argument(
        "--test", action="store_true", help="Показать JSON и машинные байты"
    )
    arguments = parser.parse_args(argv)

    try:
        source = Path(arguments.source).read_text(encoding="utf-8")
        instructions = translate(source)
        binary = assemble(instructions)
        destination = Path(arguments.output)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(binary)
    except (OSError, ValueError, OverflowError) as exc:
        parser.exit(1, f"Ошибка ассемблера: {exc}\n")

    print(f"Двоичный файл: {destination}")
    print(f"Размер двоичного файла: {len(binary)} байт")
    if arguments.test:
        print("Промежуточное представление (JSON):")
        print(json.dumps(instructions, ensure_ascii=False, indent=2))
        print("Машинный код:")
        print(" ".join(f"0x{byte:02X}" for byte in binary))


if __name__ == "__main__":
    main()
