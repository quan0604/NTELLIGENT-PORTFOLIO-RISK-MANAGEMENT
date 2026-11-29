"""Bảo mật v2 · truy cập chéo và tải báo cáo, kèm đối chứng quyền hợp lệ.

Mỗi ca có hai vế: người ngoài phải nhận 404 (không lộ sự tồn tại), chủ sở hữu nhận 200 (đối chứng: quyền hợp lệ
vẫn hoạt động). Dùng lại cấu trúc/tài nguyên của test_reports_pg (cùng schema, worker build-reports, thư mục báo cáo).

Tải báo cáo là vector "tải báo cáo" của phiếu bảo mật v2; tệp nhị phân và SHA-256 do worker tạo, API chỉ đọc.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.conftest import PASSWORD_B
from tests.helpers import csrf_headers, register_and_login
from tests.test_reports_pg import (  # noqa: F401
    EMAIL,
    D1,
    D8,
    _create_done,
    drain,
    owner,
    report_dir,
    usd_portfolio,
    world,
)

pytestmark = pytest.mark.postgres

OUTSIDER = "sec.v2.outsider@example.com"


@pytest.fixture
def outsider(new_client) -> tuple[TestClient, str]:  # type: ignore[no-untyped-def]
    client = new_client()
    return client, register_and_login(client, OUTSIDER, PASSWORD_B)


def _done_job(owner: tuple[TestClient, str], pid: str, drain) -> tuple[TestClient, str, str]:  # type: ignore[no-untyped-def]
    client, token = owner
    job = _create_done(client, token, pid, "xlsx", drain)
    assert job["status"] == "done"
    return client, token, str(job["id"])


def test_report_download_cross_user_404_owner_200(
    owner: tuple[TestClient, str], usd_portfolio: str, drain, outsider  # type: ignore[no-untyped-def]
) -> None:
    owner_client, _token, job_id = _done_job(owner, usd_portfolio, drain)
    out_client, _out_token = outsider
    path = f"/api/v1/portfolios/{usd_portfolio}/reports/{job_id}/file"

    hidden = out_client.get(path)
    assert hidden.status_code == 404, hidden.text
    assert hidden.json()["error"]["code"] == "not_found"

    allowed = owner_client.get(path)
    assert allowed.status_code == 200, allowed.text
    assert len(allowed.content) > 0


def test_report_list_cross_user_404_owner_200(owner: tuple[TestClient, str], usd_portfolio: str, outsider) -> None:  # type: ignore[no-untyped-def]
    out_client, _ = outsider
    listing = f"/api/v1/portfolios/{usd_portfolio}/reports"
    assert out_client.get(listing).status_code == 404
    owner_client, _token = owner
    assert owner_client.get(listing).status_code == 200


def test_report_detail_cross_user_404_owner_200(
    owner: tuple[TestClient, str], usd_portfolio: str, drain, outsider  # type: ignore[no-untyped-def]
) -> None:
    owner_client, _token, job_id = _done_job(owner, usd_portfolio, drain)
    out_client, _ = outsider
    detail = f"/api/v1/portfolios/{usd_portfolio}/reports/{job_id}"
    assert out_client.get(detail).status_code == 404
    assert owner_client.get(detail).status_code == 200


def test_report_download_requires_session(
    owner: tuple[TestClient, str], usd_portfolio: str, drain, new_client  # type: ignore[no-untyped-def]
) -> None:
    _owner_client, _token, job_id = _done_job(owner, usd_portfolio, drain)
    anonymous = new_client()
    path = f"/api/v1/portfolios/{usd_portfolio}/reports/{job_id}/file"
    assert anonymous.get(path).status_code == 401