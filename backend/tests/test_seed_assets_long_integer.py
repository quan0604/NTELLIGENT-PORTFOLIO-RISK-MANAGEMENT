"""QA-T06-05: seed-assets với số nguyên quá dài phải thoát mã 1, thông báo gọn, không traceback."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from app import cli
from app.services.assets import SeedError, load_seed_file

DIGIT_LIMIT = sys.get_int_max_str_digits()
TOO_LONG = "9" * (DIGIT_LIMIT + 1)


def _write(tmp_path: Path, symbol_literal: str) -> Path:
    path = tmp_path / "danh-muc.json"
    path.write_text(
        '{"assets":[{"symbol":'
        + symbol_literal
        + ',"name":"N","asset_type":"stock","sector":null,"currency":"USD","exchange":"NASDAQ"}]}',
        encoding="utf-8",
    )
    return path


def test_load_seed_file_reports_long_integer_without_raw_value_error(tmp_path: Path) -> None:
    path = _write(tmp_path, TOO_LONG)
    try:
        load_seed_file(path)
    except SeedError as error:
        message = str(error)
    else:  # pragma: no cover - hành vi sai sẽ làm test đỏ
        raise AssertionError("Phải ném SeedError")
    assert "số nguyên quá dài" in message
    assert TOO_LONG not in message


def test_cli_seed_assets_long_integer_exits_1_without_traceback(
    tmp_path: Path, capsys
) -> None:
    path = _write(tmp_path, TOO_LONG)
    code = cli.main(["seed-assets", "--file", str(path)])
    captured = capsys.readouterr()
    assert code == 1
    assert "Traceback" not in captured.err
    assert "số nguyên quá dài" in captured.err
    assert TOO_LONG not in captured.err


def test_cli_seed_assets_malformed_json_message_is_concise(tmp_path: Path, capsys) -> None:
    path = tmp_path / "hong.json"
    path.write_text("{ khong-phai-json", encoding="utf-8")
    code = cli.main(["seed-assets", "--file", str(path)])
    captured = capsys.readouterr()
    assert code == 1
    assert "Traceback" not in captured.err
    assert "JSON" in captured.err


def test_cli_seed_assets_missing_file_message_is_concise(tmp_path: Path, capsys) -> None:
    code = cli.main(["seed-assets", "--file", str(tmp_path / "khong-co.json")])
    captured = capsys.readouterr()
    assert code == 1
    assert "Traceback" not in captured.err


def test_long_integer_in_ignored_field_is_accepted(tmp_path: Path) -> None:
    # Số 4300 chữ số (đúng giới hạn) nằm ở khóa lạ vẫn đọc được: pydantic bỏ qua khóa lạ.
    path = _write(tmp_path, '"AAPL"')
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["assets"][0]["ghi_chu_so"] = json.loads("9" * DIGIT_LIMIT)
    path.write_text(json.dumps(payload), encoding="utf-8")
    items = load_seed_file(path)
    assert items[0].symbol == "AAPL"
