"""Ассемблер для учебной виртуальной машины (Вариант №27)."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys

EXIT_SUCCESS = 0
EXIT_ERROR = 1

OP_LOAD = 16
OP_READ = 181
OP_WRITE = 127
OP_GT = 147

TWO_ARGS_COUNT = 2
THREE_ARGS_COUNT = 3

BITS_8 = 8
BITS_11 = 11
BITS_24 = 24
SHIFT_B = 8
SHIFT_C_LOAD = 19
SHIFT_C_MEM = 32
SHIFT_D_GT = 56

SIZE_LOAD = 6
SIZE_MEM = 7
SIZE_GT = 10

COMMANDS_SPEC: dict[str, tuple[int, int]] = {
    "load": (OP_LOAD, TWO_ARGS_COUNT),
    "read": (OP_READ, TWO_ARGS_COUNT),
    "write": (OP_WRITE, TWO_ARGS_COUNT),
    "gt": (OP_GT, THREE_ARGS_COUNT),
}

FIELD_LAYOUTS: dict[str, tuple[int, tuple[tuple[str, int, int], ...]]] = {
    "load": (
        SIZE_LOAD,
        (
            ("A", 0, BITS_8),
            ("B", SHIFT_B, BITS_11),
            ("C", SHIFT_C_LOAD, BITS_24),
        ),
    ),
    "read": (
        SIZE_MEM,
        (
            ("A", 0, BITS_8),
            ("B", SHIFT_B, BITS_24),
            ("C", SHIFT_C_MEM, BITS_24),
        ),
    ),
    "write": (
        SIZE_MEM,
        (
            ("A", 0, BITS_8),
            ("B", SHIFT_B, BITS_24),
            ("C", SHIFT_C_MEM, BITS_24),
        ),
    ),
    "gt": (
        SIZE_GT,
        (
            ("A", 0, BITS_8),
            ("B", SHIFT_B, BITS_24),
            ("C", SHIFT_C_MEM, BITS_24),
            ("D", SHIFT_D_GT, BITS_24),
        ),
    ),
}


@dataclass(frozen=True)
class Instruction:
    """Промежуточное представление команды УВМ."""

    mnemonic: str
    fields: dict[str, int]


class AssemblerError(Exception):
    """Ошибка разбора или кодирования программы ассемблера."""


def _parse_int(token: str, line_num: int) -> int:
    """Преобразует строковый токен аргумента в целое число."""
    try:
        return int(token, 0)
    except ValueError as err:
        raise AssemblerError(
            f"Строка {line_num}: некорректное число '{token}'"
        ) from err


def _build_instruction(
    mnemonic: str, args: list[int], line_num: int
) -> Instruction:
    """Формирует объект Instruction по мнемонике и списку аргументов."""
    opcode, expected_count = COMMANDS_SPEC[mnemonic]
    if len(args) != expected_count:
        raise AssemblerError(
            f"Строка {line_num}: команда '{mnemonic}' требует "
            f"{expected_count} аргументов, получено {len(args)}"
        )
    fields: dict[str, int] = {"A": opcode, "B": args[0], "C": args[1]}
    if expected_count == THREE_ARGS_COUNT:
        fields["D"] = args[2]
    return Instruction(mnemonic=mnemonic, fields=fields)


def parse_line(line: str, line_num: int) -> Instruction | None:
    """Разбирает одну строку исходного кода ассемблера."""
    clean = line.split(";", maxsplit=1)[0].strip()
    if not clean:
        return None
    parts = clean.split(maxsplit=1)
    mnemonic = parts[0].lower()
    if mnemonic not in COMMANDS_SPEC:
        raise AssemblerError(
            f"Строка {line_num}: неизвестная команда '{mnemonic}'"
        )
    if len(parts) < TWO_ARGS_COUNT:
        raise AssemblerError(
            f"Строка {line_num}: отсутствуют аргументы у '{mnemonic}'"
        )
    raw_args = [item.strip() for item in parts[1].split(",")]
    if any(not item for item in raw_args):
        raise AssemblerError(
            f"Строка {line_num}: пустой аргумент в списке операндов"
        )
    int_args = [_parse_int(item, line_num) for item in raw_args]
    return _build_instruction(mnemonic, int_args, line_num)


def assemble_text(source: str) -> list[Instruction]:
    """Транслирует текст программы в промежуточное представление."""
    instructions: list[Instruction] = []
    for line_num, line in enumerate(source.splitlines(), start=1):
        inst = parse_line(line, line_num)
        if inst is not None:
            instructions.append(inst)
    return instructions


def encode_instruction(inst: Instruction) -> bytes:
    """Кодирует одну команду УВМ в последовательность байтов."""
    size_bytes, layout = FIELD_LAYOUTS[inst.mnemonic]
    packed = 0
    for field_name, shift, width in layout:
        value = inst.fields[field_name]
        max_val = (1 << width) - 1
        if value < 0 or value > max_val:
            raise AssemblerError(
                f"Поле {field_name}={value} выходит за пределы {width} бит"
            )
        packed |= value << shift
    return packed.to_bytes(size_bytes, byteorder="little")


def encode_program(program: list[Instruction]) -> bytes:
    """Транслирует промежуточное представление программы в машинный код."""
    chunks = [encode_instruction(inst) for inst in program]
    return b"".join(chunks)


def format_bytes_hex(raw: bytes) -> str:
    """Форматирует байтовую последовательность в шестнадцатеричный вид."""
    return ", ".join(f"0x{byte:02X}" for byte in raw)


def parse_cli_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Разбирает аргументы командной строки ассемблера."""
    parser = argparse.ArgumentParser(
        description="Ассемблер учебной виртуальной машины (Вариант №27)."
    )
    parser.add_argument(
        "-i", "--input", required=True, help="Путь к исходному файлу"
    )
    parser.add_argument(
        "-o", "--output", required=True, help="Путь к бинарному файлу"
    )
    parser.add_argument(
        "-t", "--test", action="store_true", help="Режим тестирования"
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Точка входа CLI-приложения ассемблера."""
    args = parse_cli_args(argv)
    input_path = Path(args.input)
    if not input_path.is_file():
        print(f"Ошибка: файл '{input_path}' не найден.", file=sys.stderr)
        return EXIT_ERROR

    try:
        source = input_path.read_text(encoding="utf-8")
        program = assemble_text(source)
        encoded_items = [encode_instruction(inst) for inst in program]
        binary_data = b"".join(encoded_items)
        Path(args.output).write_bytes(binary_data)
    except (OSError, AssemblerError) as err:
        print(f"Ошибка ассемблирования: {err}", file=sys.stderr)
        return EXIT_ERROR

    print(f"Размер двоичного файла: {len(binary_data)} байт")
    if args.test:
        for chunk in encoded_items:
            print(format_bytes_hex(chunk))
    return EXIT_SUCCESS


if __name__ == "__main__":
    sys.exit(main())