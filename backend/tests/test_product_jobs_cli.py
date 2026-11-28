"""V2B3 · Dòng lệnh và worker cho khớp lệnh giấy và đánh giá cảnh báo (không cần PostgreSQL).

Kiểm: thiếu cấu hình DB thì lệnh trả mã 2 mà không chạm cơ sở dữ liệu; tác vụ lạ bị từ chối; tệp quan sát sai
là lỗi đầu vào. Phần ghi DB được kiểm trong test_paper_fx6_pg.py và test_alert_fx7_pg.py.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app import cli, worker
from app.core.config import ConfigurationError
from app.services import alert_evaluation


class _NoDatabase:
    def require_database_url(self) -> str:
        raise ConfigurationError("Thiếu DATABASE_URL.")


def test_paper_and_alert_commands_return_config_error_without_database(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "get_settings", lambda: _NoDatabase())
    assert cli.main(["match-paper-orders", "--as-of", "2026-11-13"]) == 2
    assert cli.main(["evaluate-alerts", "--as-of", "2026-11-13"]) == 2


def test_run_product_job_rejects_unknown_job_before_touching_the_database() -> None:
    with pytest.raises(ValueError):
        worker.run_product_job(None, job="sample")  # type: ignore[arg-type]


def test_feed_file_must_be_a_json_list_of_known_fields(tmp_path: Path) -> None:
    not_a_list = tmp_path / "object.json"
    not_a_list.write_text(json.dumps({"rule_id": 1}), encoding="utf-8")
    with pytest.raises(alert_evaluation.AlertInputError):
        alert_evaluation.load_simulated_feed(not_a_list)

    missing_date = tmp_path / "missing_date.json"
    missing_date.write_text(json.dumps([{"rule_id": 1, "value": "true"}]), encoding="utf-8")
    with pytest.raises(alert_evaluation.AlertInputError):
        alert_evaluation.load_simulated_feed(missing_date)


def test_worker_and_cli_accept_the_product_job_names() -> None:
    assert set(worker.PRODUCT_JOBS) == {"match-paper-orders", "evaluate-alerts"}
