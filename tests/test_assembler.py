"""Verify JSON assembly and the published variant 32 byte sequences."""
import json
import tempfile
import unittest
from pathlib import Path

from src.assembler import COMMANDS, assemble, translate, main
from src.interpreter import decode_instruction


class TestAssembler(unittest.TestCase):
    """Check all opcodes, operand boundaries and JSON input."""

    def test_specification(self):
        """Verify fields and exact bytes from the assignment."""
        cases = [
            ("LOAD_CONST", 956, 31, "1fef000000"),
            ("READ_MEM", 330, 55, "b752000000"),
            ("WRITE_MEM", 36, 40, "2809000000"),
            ("BITWISE_NOT", 76, 18, "1213000000"),
        ]
        for name, value, opcode, expected in cases:
            source = json.dumps([{"command": name, "B": value}])
            items = translate(source)
            self.assertEqual(items[0]["A"], opcode)
            self.assertEqual(items[0]["B"], value)
            self.assertEqual(assemble(items).hex(), expected)

    def test_roundtrip(self):
        """Check all operand boundaries."""
        for name, spec in COMMANDS.items():
            for value in (0, 1, (1 << spec["bits"]) - 1):
                source = json.dumps([{"command": name, "B": value}])
                binary = assemble(translate(source))
                self.assertEqual(decode_instruction(binary),
                                 (spec["opcode"], value))

    def test_invalid(self):
        """Reject invalid JSON, types, commands and operands."""
        for source in ('LOAD_CONST 1', '{}', '[1]',
                       '[{"command":"LOAD_CONST","B":true}]',
                       '[{"command":"LOAD_CONST","B":-1}]',
                       '[{"command":"UNKNOWN","B":1}]',
                       '[{"command":"WRITE_MEM","B":16384}]'):
            with self.subTest(source=source), self.assertRaises(ValueError):
                translate(source)

    def test_cli(self):
        """Check binary output from the actual specification example."""
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "test.bin"
            main([str(root / "examples/stage1.asm"), str(target), "--test"])
            self.assertEqual(target.read_bytes().hex(),
                             "1fef000000b75200000028090000001213000000")
