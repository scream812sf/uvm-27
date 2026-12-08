"""Модульные тесты для ассемблера УВМ (Вариант №27)."""

from pathlib import Path
import pytest
from src.assembler import (
    AssemblerError,
    EXIT_ERROR,
    EXIT_SUCCESS,
    assemble_text,
    encode_program,
    format_bytes_hex,
    main,
)

EXPECTED_SPEC_BYTES = bytes(
    [
        0x10, 0xA4, 0x20, 0x19, 0x00, 0x00,
        0xB5, 0x03, 0x00, 0x00, 0xDA, 0x00, 0x00,
        0x7F, 0xBF, 0x00, 0x00, 0x4A, 0x00, 0x00,
        0x93, 0xCB, 0x02, 0x00, 0xA2, 0x02, 0x00, 0x4A, 0x01, 0x00,
    ]
)


def test_specification_instructions() -> None:
    """Проверяет разбор всех тестовых команд из спецификации УВМ."""
    source = """
    ; Тесты из спецификации Варианта №27
    load 164, 804
    read 3, 218
    write 191, 74
    gt 715, 674, 330
    """
    program = assemble_text(source)
    expected = [
        {"A": 16, "B": 164, "C": 804},
        {"A": 181, "B": 3, "C": 218},
        {"A": 127, "B": 191, "C": 74},
        {"A": 147, "B": 715, "C": 674, "D": 330},
    ]
    assert [inst.fields for inst in program] == expected


def test_specification_machine_code() -> None:
    """Проверяет бинарное кодирование всех команд из спецификации УВМ."""
    source = """
    load 164, 804
    read 3, 218
    write 191, 74
    gt 715, 674, 330
    """
    binary = encode_program(assemble_text(source))
    assert binary == EXPECTED_SPEC_BYTES


def test_cli_binary_and_test_mode(tmp_path: Path, capsys) -> None:
    """Проверяет запись бинарного файла, размер и байтовый вывод в -t."""
    src_file = tmp_path / "spec.asm"
    out_file = tmp_path / "spec.bin"
    src_file.write_text(
        "load 164, 804\n"
        "read 3, 218\n"
        "write 191, 74\n"
        "gt 715, 674, 330\n",
        encoding="utf-8",
    )

    code = main(["-i", str(src_file), "-o", str(out_file), "-t"])
    captured = capsys.readouterr()

    assert code == EXIT_SUCCESS
    assert out_file.read_bytes() == EXPECTED_SPEC_BYTES
    expected_stdout = (
        "Размер двоичного файла: 30 байт\n"
        "0x10, 0xA4, 0x20, 0x19, 0x00, 0x00\n"
        "0xB5, 0x03, 0x00, 0x00, 0xDA, 0x00, 0x00\n"
        "0x7F, 0xBF, 0x00, 0x00, 0x4A, 0x00, 0x00\n"
        "0x93, 0xCB, 0x02, 0x00, 0xA2, 0x02, 0x00, 0x4A, 0x01, 0x00\n"
    )
    assert captured.out == expected_stdout
    assert format_bytes_hex(bytes([0x10, 0xA4])) == "0x10, 0xA4"


def test_overflow_and_syntax_errors() -> None:
    """Проверяет ошибки переполнения полей и некорректного синтаксиса."""
    with pytest.raises(AssemblerError):
        encode_program(assemble_text("load 3000, 10"))
    with pytest.raises(AssemblerError):
        assemble_text("unknown 1, 2")
    with pytest.raises(AssemblerError):
        assemble_text("load 164")
    with pytest.raises(AssemblerError):
        assemble_text("read abc, 10")


def test_missing_input_file(tmp_path: Path) -> None:
    """Проверяет возврат кода ошибки при отсутствии входного файла."""
    out_file = tmp_path / "out.bin"
    code = main(["-i", "missing.asm", "-o", str(out_file)])
    assert code == EXIT_ERROR