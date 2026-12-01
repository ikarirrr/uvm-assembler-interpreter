"""Assembler unit tests, including all four byte sequences from variant 32."""

import json
import tempfile
import unittest
from pathlib import Path

from src.assembler import COMMANDS, INSTRUCTION_BYTES, assemble, encode_instruction, main, translate
from src.interpreter import decode_instruction


class TestAssembler(unittest.TestCase):
    """Check CLI translation, operand limits and instruction encoding."""

    def test_intermediate_representation(self):
        """All four commands translate into named fields A and B."""
        source = "LOAD_CONST 956\nREAD_MEM 330\nWRITE_MEM 36\nBITWISE_NOT 76\n"
        items = translate(source)
        self.assertEqual(len(items), 4)
        for item, name, value in zip(items, COMMANDS, (956, 330, 36, 76)):
            with self.subTest(command=name):
                self.assertEqual(item, {
                    "command": name,
                    "A": COMMANDS[name]["opcode"],
                    "B": value,
                })
        json.dumps(items)

    def test_specification_bytes(self):
        """Compare against the exact published five-byte examples."""
        examples = (
            ("LOAD_CONST 956", "1fef000000"),
            ("READ_MEM 330", "b752000000"),
            ("WRITE_MEM 36", "2809000000"),
            ("BITWISE_NOT 76", "1213000000"),
        )
        for source, expected_hex in examples:
            with self.subTest(command=source):
                encoded = encode_instruction(translate(source)[0])
                self.assertEqual(encoded.hex(), expected_hex)
                self.assertEqual(len(encoded), INSTRUCTION_BYTES)

    def test_roundtrip(self):
        """Every opcode and operand must survive an encode/decode cycle."""
        for name, spec in COMMANDS.items():
            for operand in (0, 1, (1 << spec["bits"]) - 1):
                with self.subTest(command=name, operand=operand):
                    encoded = encode_instruction(translate(f"{name} {operand}")[0])
                    self.assertEqual(decode_instruction(encoded), (spec["opcode"], operand))

    def test_total_binary_length(self):
        """Assembler uses five bytes per instruction."""
        self.assertEqual(len(assemble(translate("LOAD_CONST 10\nWRITE_MEM 100"))), 10)

    def test_comment_blank_lines_hex_and_lowercase(self):
        """Parser accepts the documented textual conveniences."""
        items = translate("# heading\n\nload_const 0x10 # value\nwrite_mem 100\n")
        self.assertEqual([item["B"] for item in items], [16, 100])

    def test_invalid_source(self):
        """Reject unknown commands and malformed, negative or extra operands."""
        for line in ("UNKNOWN 10", "LOAD_CONST abc", "LOAD_CONST -1",
                     "LOAD_CONST", "LOAD_CONST 1 extra", "WRITE_MEM -9"):
            with self.subTest(line=line), self.assertRaises(ValueError):
                translate(line)

    def test_operand_overflow_for_all_commands(self):
        """Each field B uses its own exact bit width, not 34 bits."""
        for name, spec in COMMANDS.items():
            with self.subTest(command=name), self.assertRaises(ValueError):
                translate(f"{name} {1 << spec['bits']}")

    def test_malformed_intermediate(self):
        """Encoding cannot silently accept an invalid opcode or B value."""
        instruction = translate("LOAD_CONST 8")[0]
        instruction["A"] = 18
        with self.assertRaises(ValueError):
            encode_instruction(instruction)

    def test_cli_writes_binary(self):
        """Assembler writes a byte-for-byte identical output file."""
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "test.asm"
            target = Path(directory) / "generated" / "test.bin"
            source.write_text("LOAD_CONST 956\n", encoding="utf-8")
            main([str(source), str(target), "--test"])
            self.assertEqual(target.read_bytes().hex(), "1fef000000")


if __name__ == "__main__":
    unittest.main()
