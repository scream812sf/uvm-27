"""Интерпретатор учебной виртуальной машины (Вариант №27)."""

import argparse
from pathlib import Path
import sys
import xml.etree.ElementTree as element_tree

from src.assembler import (
    FIELD_LAYOUTS,
    Instruction,
    OP_GT,
    OP_LOAD,
    OP_READ,
    OP_WRITE,
    SIZE_GT,
    SIZE_LOAD,
    SIZE_MEM,
)

EXIT_SUCCESS = 0
EXIT_ERROR = 1
DEFAULT_MEMORY_SIZE = 4096

OPCODE_TO_META: dict[int, tuple[str, int]] = {
    OP_LOAD: ("load", SIZE_LOAD),
    OP_READ: ("read", SIZE_MEM),
    OP_WRITE: ("write", SIZE_MEM),
    OP_GT: ("gt", SIZE_GT),
}


class InterpreterError(Exception):
    """Ошибка декодирования или выполнения программы УВМ."""


def parse_address_range(range_str: str, mem_size: int) -> tuple[int, int]:
    """Разбирает строку диапазона адресов вида 'start:end'."""
    sep = ":" if ":" in range_str else "-"
    parts = range_str.split(sep)
    expected_parts = 2
    if len(parts) != expected_parts:
        raise InterpreterError(f"Некорректный диапазон адресов: '{range_str}'")
    try:
        start, end = int(parts[0].strip()), int(parts[1].strip())
    except ValueError as err:
        raise InterpreterError(
            f"Адреса диапазона должны быть целыми числами: '{range_str}'"
        ) from err
    if start < 0 or end < start or end >= mem_size:
        raise InterpreterError(
            f"Диапазон {start}:{end} выходит за границы "
            f"памяти 0..{mem_size - 1}"
        )
    return start, end


def decode_instruction(memory: list[int], pc: int) -> tuple[Instruction, int]:
    """Декодирует одну команду УВМ из объединённой памяти по адресу pc."""
    opcode = memory[pc]
    if opcode not in OPCODE_TO_META:
        raise InterpreterError(
            f"Неизвестный код операции {opcode} по адресу {pc}"
        )
    mnemonic, size_bytes = OPCODE_TO_META[opcode]
    if pc + size_bytes > len(memory):
        raise InterpreterError("Неожиданный конец памяти при чтении команды")

    raw_bytes = bytes(memory[pc : pc + size_bytes])
    packed = int.from_bytes(raw_bytes, byteorder="little")
    _, layout = FIELD_LAYOUTS[mnemonic]
    fields: dict[str, int] = {}
    for field_name, shift, width in layout:
        mask = (1 << width) - 1
        fields[field_name] = (packed >> shift) & mask
    return Instruction(mnemonic=mnemonic, fields=fields), size_bytes


class UVMInterpreter:
    """Виртуальная машина с объединённой памятью команд и данных."""

    def __init__(self, memory_size: int = DEFAULT_MEMORY_SIZE) -> None:
        """Инициализирует объединённую память УВМ."""
        self.memory: list[int] = [0] * memory_size
        self.code_end: int = 0

    def load_program(self, binary_data: bytes) -> None:
        """Загружает машинный код в начало объединённой памяти."""
        if len(binary_data) > len(self.memory):
            raise InterpreterError("Размер программы превышает объём памяти")
        for idx, byte in enumerate(binary_data):
            self.memory[idx] = byte
        self.code_end = len(binary_data)

    def _check_address(self, addr: int) -> None:
        """Проверяет корректность обращения к ячейке памяти."""
        if addr < 0 or addr >= len(self.memory):
            raise InterpreterError(f"Выход за пределы памяти: адрес {addr}")

    def _exec_gt(self, fields: dict[str, int]) -> None:
        """Выполняет операцию '>' (mem[mem[D]] > mem[B] -> mem[C])."""
        addr_b, addr_c, addr_d = fields["B"], fields["C"], fields["D"]
        self._check_address(addr_b)
        self._check_address(addr_c)
        self._check_address(addr_d)
        indirect_addr = self.memory[addr_d]
        self._check_address(indirect_addr)
        first_op = self.memory[indirect_addr]
        second_op = self.memory[addr_b]
        self.memory[addr_c] = int(first_op > second_op)

    def _exec_instruction(self, inst: Instruction) -> None:
        """Выполняет декодированную команду УВМ."""
        fields = inst.fields
        if inst.mnemonic == "load":
            self._check_address(fields["C"])
            self.memory[fields["C"]] = fields["B"]
        elif inst.mnemonic == "read":
            self._check_address(fields["B"])
            self._check_address(fields["C"])
            self.memory[fields["C"]] = self.memory[fields["B"]]
        elif inst.mnemonic == "write":
            self._check_address(fields["B"])
            self._check_address(fields["C"])
            target_addr = self.memory[fields["C"]]
            self._check_address(target_addr)
            self.memory[target_addr] = self.memory[fields["B"]]
        elif inst.mnemonic == "gt":
            self._exec_gt(fields)

    def run(self) -> None:
        """Выполняет основной цикл интерпретатора от адреса 0 до code_end."""
        pc = 0
        while pc < self.code_end:
            inst, size_bytes = decode_instruction(self.memory, pc)
            self._exec_instruction(inst)
            pc += size_bytes


def save_memory_dump_xml(
    memory: list[int], start: int, end: int, output_path: Path
) -> None:
    """Сохраняет дамп диапазона памяти в XML-файл."""
    root = element_tree.Element("memory")
    for addr in range(start, end + 1):
        cell = element_tree.SubElement(root, "cell", address=str(addr))
        cell.text = str(memory[addr])
    tree = element_tree.ElementTree(root)
    element_tree.indent(tree, space="  ")
    tree.write(output_path, encoding="utf-8", xml_declaration=True)


def parse_cli_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Разбирает аргументы командной строки интерпретатора."""
    parser = argparse.ArgumentParser(
        description="Интерпретатор учебной виртуальной машины (Вариант №27)."
    )
    parser.add_argument(
        "-i", "--input", required=True, help="Путь к бинарному файлу"
    )
    parser.add_argument(
        "-o", "--output", required=True, help="Путь к XML-файлу дампа памяти"
    )
    parser.add_argument(
        "-r", "--range", required=True, help="Диапазон адресов (start:end)"
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Точка входа CLI-приложения интерпретатора."""
    args = parse_cli_args(argv)
    input_path = Path(args.input)
    if not input_path.is_file():
        print(f"Ошибка: файл '{input_path}' не найден.", file=sys.stderr)
        return EXIT_ERROR

    try:
        binary_data = input_path.read_bytes()
        vm = UVMInterpreter()
        start, end = parse_address_range(args.range, len(vm.memory))
        vm.load_program(binary_data)
        vm.run()
        save_memory_dump_xml(vm.memory, start, end, Path(args.output))
    except (OSError, InterpreterError) as err:
        print(f"Ошибка интерпретации: {err}", file=sys.stderr)
        return EXIT_ERROR
    return EXIT_SUCCESS


if __name__ == "__main__":
    sys.exit(main())