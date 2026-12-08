"""UVM interpreter tests for shared memory, addressing and bitwise NOT."""

import json
import tempfile
import unittest
from pathlib import Path

from src.assembler import assemble, translate
from src.interpreter import Interpreter, WORD_MASK, decode_instruction, main


def source_json(source: str) -> str:
    """Convert compact test fixtures into JSON source."""
    if source.lstrip().startswith("["):
        return source
    items = [line.split() for line in source.splitlines() if line.strip()]
    return json.dumps([{"command": name, "B": int(b)} for name, b in items])


def run_program(source: str) -> Interpreter:
    """Assemble text and execute it in a fresh virtual machine."""
    vm = Interpreter()
    vm.execute(assemble(translate(source_json(source))))
    return vm


class TestInterpreter(unittest.TestCase):
    """Test every instruction and all five assignment stages."""

    def test_load_constant(self):
        """LOAD_CONST writes its operand into the accumulator."""
        self.assertEqual(run_program("LOAD_CONST 956").accumulator, 956)

    def test_write_memory(self):
        """WRITE_MEM uses field B as its destination address."""
        vm = run_program("LOAD_CONST 40\nWRITE_MEM 36")
        self.assertEqual(vm.memory[36], 40)

    def test_read_memory_with_offset(self):
        """READ_MEM addresses the sum of ACC and its displacement B."""
        source = "LOAD_CONST 123\nWRITE_MEM 330\nLOAD_CONST 300\nREAD_MEM 30\n"
        self.assertEqual(run_program(source).accumulator, 123)

    def test_shared_code_and_data_memory(self):
        """The program itself occupies the first memory cells."""
        binary = assemble(translate(source_json("LOAD_CONST 956")))
        vm = Interpreter()
        vm.execute(binary)
        self.assertEqual(vm.memory[:5], list(binary))

    def test_bitwise_not_reads_acc_and_writes_field_b(self):
        """NOT changes memory[B], leaving both ACC and the source unchanged."""
        source = "LOAD_CONST 18\nWRITE_MEM 100\nLOAD_CONST 100\nBITWISE_NOT 200"
        vm = run_program(source)
        self.assertEqual(vm.accumulator, 100)
        self.assertEqual(vm.memory[100], 18)
        self.assertEqual(vm.memory[200], WORD_MASK ^ 18)

    def test_bitwise_not_in_place(self):
        """Source and destination addresses may be identical."""
        source = "LOAD_CONST 0\nWRITE_MEM 300\nLOAD_CONST 300\nBITWISE_NOT 300"
        self.assertEqual(run_program(source).memory[300], WORD_MASK)

    def test_invalid_binary_size_and_opcode(self):
        """Bad binary length and unknown opcodes must be rejected."""
        with self.assertRaises(ValueError):
            Interpreter().execute(b"\x1f\x00")
        with self.assertRaises(ValueError):
            decode_instruction(b"\x00" * 5)

    def test_reserved_operand_bits(self):
        """READ_MEM cannot use bit positions beyond the specified field B."""
        invalid = (55 | ((1 << 15) << 6)).to_bytes(5, "little")
        with self.assertRaises(ValueError):
            decode_instruction(invalid)

    def test_address_out_of_range(self):
        """Bad destinations and effective addresses fail clearly."""
        with self.assertRaises(ValueError):
            run_program("LOAD_CONST 65535\nREAD_MEM 1")
        with self.assertRaises(ValueError):
            run_program("LOAD_CONST 65536\nBITWISE_NOT 50")
        with self.assertRaises(ValueError):
            binary = assemble(translate(source_json("WRITE_MEM 100")))
            Interpreter(memory_size=100).execute(binary)

    def test_invalid_program_and_dump_range(self):
        """Check program capacity and half-open JSON dump ranges."""
        with self.assertRaises(ValueError):
            Interpreter(memory_size=2).load_program(b"\x00" * 5)
        with self.assertRaises(ValueError):
            Interpreter().save_dump("unused.json", -1, 10)
        with self.assertRaises(ValueError):
            Interpreter().save_dump("unused.json", 10, 5)

    def test_json_memory_dump(self):
        """Dump contains only the requested addresses as JSON string keys."""
        vm = run_program("LOAD_CONST 777\nWRITE_MEM 500")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "dump.json"
            vm.save_dump(path, 499, 502)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")),
                             {"499": 0, "500": 777, "501": 0})

    def test_cli_end_to_end(self):
        """Interpreter CLI reads a real binary file and writes valid JSON."""
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / "program.bin"
            dump = Path(directory) / "dump.json"
            source = source_json("LOAD_CONST 60\nWRITE_MEM 200")
            binary.write_bytes(assemble(translate(source)))
            main([str(binary), str(dump), "--range", "200", "201"])
            self.assertEqual(json.loads(dump.read_text(encoding="utf-8")),
                             {"200": 60})

    def test_stage3_copy(self):
        """Copy an entire array to another address."""
        path = Path(__file__).resolve().parents[1] / "examples/stage3.asm"
        vm = run_program(path.read_text(encoding="utf-8"))
        self.assertEqual(vm.memory[300:303], [90, 91, 92])
        self.assertEqual(vm.memory[400:403], [90, 91, 92])

    def test_stage5_three_vectors(self):
        """Each of the three six-element source arrays is inverted correctly."""
        examples = (
            (1, [15, 25, 26, 50, 51, 52]),
            (2, [0, 1, 2, 3, 4, 5]),
            (3, [255, 1024, 65535, 7, 42, 999]),
        )
        directory = Path(__file__).resolve().parents[1] / "examples"
        for number, values in examples:
            with self.subTest(example=number):
                path = directory / f"stage5_{number}.asm"
                program = path.read_text(encoding="utf-8")
                vm = run_program(program)
                self.assertEqual(vm.memory[300:306], values)
                expected = [WORD_MASK ^ value for value in values]
                self.assertEqual(vm.memory[400:406], expected)
                self.assertEqual(vm.accumulator, 305)


if __name__ == "__main__":
    unittest.main()
