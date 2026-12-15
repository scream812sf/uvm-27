"""Модульные тесты для интерпретатора УВМ (Вариант №27)."""

from pathlib import Path
import xml.etree.ElementTree as element_tree
import pytest
from src.assembler import assemble_text, encode_program
from src.interpreter import (
    EXIT_ERROR,
    EXIT_SUCCESS,
    InterpreterError,
    UVMInterpreter,
    main,
    parse_address_range,
)

VAL_FIRST = 11
VAL_SECOND = 22
VAL_THIRD = 33
VAL_FOURTH = 44
RESULT_TRUE = 1
RESULT_FALSE = 0
VECTOR_START = 400
VECTOR_END = 407


def _run_asm_and_read_dump(
    asm_file: str, tmp_path: Path, addr_range: str
) -> dict[int, int]:
    """Ассемблирует файл, запускает УВМ и возвращает словарь из XML-дампа."""
    asm_source = Path(asm_file).read_text(encoding="utf-8")
    bin_file = tmp_path / f"{Path(asm_file).stem}.bin"
    dump_file = tmp_path / f"{Path(asm_file).stem}.xml"
    bin_file.write_bytes(encode_program(assemble_text(asm_source)))

    code = main(["-i", str(bin_file), "-o", str(dump_file), "-r", addr_range])
    assert code == EXIT_SUCCESS

    root = element_tree.parse(dump_file).getroot()
    return {
        int(cell.attrib["address"]): int(cell.text or "0")
        for cell in root.findall("cell")
    }


def test_copy_array_program(tmp_path: Path) -> None:
    """Проверяет копирование массива и сохранение XML-дампа памяти."""
    values = _run_asm_and_read_dump("copy_array.asm", tmp_path, "300:303")
    assert values == {
        300: VAL_FIRST,
        301: VAL_SECOND,
        302: VAL_THIRD,
        303: VAL_FOURTH,
    }


def test_alu_gt_operation(tmp_path: Path) -> None:
    """Проверяет работу бинарной операции gt (>) на тестовой программе."""
    values = _run_asm_and_read_dump("alu_gt_test.asm", tmp_path, "300:302")
    assert values == {
        300: RESULT_TRUE,
        301: RESULT_FALSE,
        302: RESULT_FALSE,
    }


@pytest.mark.parametrize(
    ("asm_file", "expected_list"),
    [
        ("task_vector_gt_1.asm", [0, 0, 1, 1, 0, 0, 1, 0]),
        ("task_vector_gt_2.asm", [1, 1, 1, 1, 1, 1, 1, 1]),
        ("task_vector_gt_3.asm", [0, 0, 0, 0, 0, 0, 0, 0]),
    ],
)
def test_vector_gt_tasks(
    asm_file: str, expected_list: list[int], tmp_path: Path
) -> None:
    """Проверяет решение тестовой задачи Этапа 5 на трёх наборах данных."""
    addr_range = f"{VECTOR_START}:{VECTOR_END}"
    values = _run_asm_and_read_dump(asm_file, tmp_path, addr_range)
    expected = dict(zip(range(VECTOR_START, VECTOR_END + 1), expected_list))
    assert values == expected


def test_unified_memory_and_basic_ops() -> None:
    """Проверяет объединённую память команд/данных и базовые инструкции."""
    source = """
    load 77, 150
    read 150, 151
    load 152, 160
    write 151, 160
    """
    binary = encode_program(assemble_text(source))
    vm = UVMInterpreter()
    vm.load_program(binary)
    vm.run()

    expected_val = 77
    assert vm.memory[0] == binary[0]
    assert vm.memory[150] == expected_val
    assert vm.memory[151] == expected_val
    assert vm.memory[152] == expected_val


def test_interpreter_errors(tmp_path: Path) -> None:
    """Проверяет обработку некорректного диапазона и отсутствующего файла."""
    with pytest.raises(InterpreterError):
        parse_address_range("100:50", 1024)
    with pytest.raises(InterpreterError):
        parse_address_range("bad_range", 1024)

    dump_file = tmp_path / "dump.xml"
    code = main(["-i", "no_such.bin", "-o", str(dump_file), "-r", "0:5"])
    assert code == EXIT_ERROR