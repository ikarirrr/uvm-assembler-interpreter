"""Interpreter for the five-byte UVM instruction set, variant 32.

Program bytes and integer data cells share one addressable memory array.
NOT results are represented as unsigned 32-bit values; the assignment does
not specify a word width, so this choice is documented and tested explicitly.
"""

import argparse
import json
from pathlib import Path

try:
    from .assembler import COMMANDS, INSTRUCTION_BYTES, OPCODE_BITS
except ImportError:
    from assembler import COMMANDS, INSTRUCTION_BYTES, OPCODE_BITS


DEFAULT_MEMORY_SIZE = 65_536
DEFAULT_DUMP_END = 100
MIN_ADDRESS = 0
EMPTY_REMAINDER = 0
WORD_BITS = 32
WORD_MASK = (1 << WORD_BITS) - 1
OPCODE_MASK = (1 << OPCODE_BITS) - 1
OPCODES = {
    spec["opcode"]: (name, spec["bits"]) for name, spec in COMMANDS.items()
}


def decode_instruction(data: bytes) -> tuple[int, int]:
    """Decode and validate the opcode and B operand from five bytes."""
    if len(data) != INSTRUCTION_BYTES:
        raise ValueError(f"Длина команды должна быть {INSTRUCTION_BYTES} байт")

    word = int.from_bytes(data, byteorder="little", signed=False)
    opcode = word & OPCODE_MASK
    if opcode not in OPCODES:
        raise ValueError(f"Неизвестный код операции: {opcode}")

    name, width = OPCODES[opcode]
    operand = word >> OPCODE_BITS
    maximum = (1 << width) - 1
    if operand > maximum:
        raise ValueError(f"Операнд команды {name} не помещается в {width} бит")
    return opcode, operand


class Interpreter:
    """Execute sequential UVM instructions and retain the memory contents."""

    def __init__(self, memory_size: int = DEFAULT_MEMORY_SIZE) -> None:
        """Create zero-initialized memory and the accumulator register."""
        if memory_size <= MIN_ADDRESS:
            raise ValueError("Объём памяти должен быть положительным")
        self.memory = [0] * memory_size
        self.accumulator = 0

    def check_address(self, address: int) -> None:
        """Reject addresses outside the common program/data memory."""
        if not MIN_ADDRESS <= address < len(self.memory):
            raise ValueError(f"Адрес {address} выходит за границы памяти")

    def load_program(self, binary_data: bytes) -> int:
        """Load five-byte instructions into the low addresses of VM memory."""
        if len(binary_data) % INSTRUCTION_BYTES != EMPTY_REMAINDER:
            raise ValueError("Размер программы не кратен пяти байтам")
        if len(binary_data) > len(self.memory):
            raise ValueError("Программа не помещается в память")

        for address, byte in enumerate(binary_data):
            self.memory[address] = byte
        return len(binary_data) // INSTRUCTION_BYTES

    def execute(self, binary_data: bytes) -> list[int]:
        """Fetch, decode and execute the instructions in sequential order.

        LOAD_CONST B: ACC <- B.
        READ_MEM B: ACC <- MEMORY[ACC + B].
        WRITE_MEM B: MEMORY[B] <- ACC.
        BITWISE_NOT B: MEMORY[B] <- (~MEMORY[ACC]) & WORD_MASK.
        """
        command_count = self.load_program(binary_data)
        for index in range(command_count):
            position = index * INSTRUCTION_BYTES
            end = position + INSTRUCTION_BYTES
            instruction = bytes(self.memory[position:end])
            opcode, operand = decode_instruction(instruction)

            if opcode == COMMANDS["LOAD_CONST"]["opcode"]:
                self.accumulator = operand
            elif opcode == COMMANDS["READ_MEM"]["opcode"]:
                address = self.accumulator + operand
                self.check_address(address)
                self.accumulator = self.memory[address]
            elif opcode == COMMANDS["WRITE_MEM"]["opcode"]:
                self.check_address(operand)
                self.memory[operand] = self.accumulator
            elif opcode == COMMANDS["BITWISE_NOT"]["opcode"]:
                self.check_address(self.accumulator)
                self.check_address(operand)
                value = self.memory[self.accumulator]
                self.memory[operand] = (~value) & WORD_MASK

        return self.memory

    def save_dump(self, path: str | Path, start: int, end: int) -> None:
        """Write addresses and values in the half-open range as JSON."""
        if not MIN_ADDRESS <= start <= end <= len(self.memory):
            raise ValueError("Некорректный диапазон дампа памяти")
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            json.dumps(
                {str(index): self.memory[index] for index in range(start, end)},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )


def main(argv: list[str] | None = None) -> None:
    """Run a binary UVM program and save an address-range JSON dump."""
    parser = argparse.ArgumentParser(
        description="Интерпретатор УВМ, вариант 32"
    )
    parser.add_argument("binary", help="Входной двоичный файл .bin")
    parser.add_argument("dump", help="Выходной файл дампа .json")
    parser.add_argument(
        "--range", nargs=2, type=int, metavar=("START", "END"),
        default=[MIN_ADDRESS, DEFAULT_DUMP_END], help="Диапазон [START, END)"
    )
    arguments = parser.parse_args(argv)

    try:
        binary = Path(arguments.binary).read_bytes()
        vm = Interpreter()
        vm.execute(binary)
        vm.save_dump(arguments.dump, *arguments.range)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Ошибка интерпретатора: {exc}\n")

    print("Программа выполнена успешно")
    print(f"Аккумулятор: {vm.accumulator}")
    print(f"Дамп памяти: {arguments.dump}")


if __name__ == "__main__":
    main()
