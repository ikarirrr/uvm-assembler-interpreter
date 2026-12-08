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

COMMANDS = {
    "LOAD_CONST": {"opcode": 31, "bits": 30},
    "READ_MEM": {"opcode": 55, "bits": 15},
    "WRITE_MEM": {"opcode": 40, "bits": 14},
    "BITWISE_NOT": {"opcode": 18, "bits": 14},
}


def parse_item(item: dict) -> dict:
    """Validate a JSON instruction and produce fields A and B."""
    if not isinstance(item, dict) or set(item) != {"command", "B"}:
        raise ValueError("Ожидаются поля command и B")
    name, operand = item["command"], item["B"]
    if not isinstance(name, str) or name not in COMMANDS:
        raise ValueError("Неизвестная команда")
    spec = COMMANDS[name]
    maximum = (1 << spec["bits"]) - 1
    if type(operand) is not int or not MIN_OPERAND <= operand <= maximum:
        raise ValueError("Некорректный операнд B")
    return {"command": name, "A": spec["opcode"], "B": operand}


def translate(source: str) -> list[dict[str, int | str]]:
    """Parse a JSON array of instructions into intermediate fields."""
    items = json.loads(source)
    if not isinstance(items, list):
        raise ValueError("Ожидается массив JSON")
    return [parse_item(item) for item in items]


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
        raise ValueError("Некорректное промежуточное представление")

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
