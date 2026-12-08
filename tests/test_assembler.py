"""Модульные тесты для Этапа 1 ассемблера УВМ (Вариант №27)."""

from pathlib import Path
import pytest
from src.assembler import (
    AssemblerError,
    EXIT_ERROR,
    EXIT_SUCCESS,
    assemble_text,
    main,
)


def test_specification_instructions() -> None:
    """Проверяет трансляцию всех тестовых команд из спецификации УВМ."""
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


def test_test_mode_output(tmp_path: Path, capsys) -> None:
    """Проверяет вывод внутреннего представления в режиме тестирования."""
    src_file = tmp_path / "prog.asm"
    out_file = tmp_path / "prog.bin"
    src_file.write_text("load 164, 804\ngt 715, 674, 330\n", encoding="utf-8")

    code = main(["-i", str(src_file), "-o", str(out_file), "-t"])
    captured = capsys.readouterr()

    assert code == EXIT_SUCCESS
    expected_out = (
        "(A=16, B=164, C=804)\n"
        "(A=147, B=715, C=674, D=330)\n"
    )
    assert captured.out == expected_out


def test_syntax_errors() -> None:
    """Проверяет обработку некорректных команд и аргументов."""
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