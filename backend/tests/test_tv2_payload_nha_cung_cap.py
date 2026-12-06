"""Payload gửi nhà cung cấp AI thật không chứa tên mã (D1a · việc 2). Không gọi mạng, không cần PostgreSQL.

- Nhà cung cấp thật (`redact_identifiers` mặc định True) nhận `pack.provider_payload()`: không có label, symbol,
  detail, holdings_symbols; thay bằng `asset_groups` (tổng hợp theo loại tài sản, không định danh).
- Đường stub nhận `pack.payload()` nguyên như cũ, nên FX-8 và nội dung stub không đổi.
- Fact id ổn định: model dẫn fact_ids, nên id phải giống giữa hai payload.
"""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from typing import Any

from app.services import assistant
from app.services.assistant import FactsPack, ProviderResult, StubProvider, _attempt, asset_groups

SYMBOLS = ("XYZ", "ABC", "GLD")


def _pack() -> FactsPack:
    source = {"source": "fixture", "as_of": "2026-11-11", "status": "ok"}
    return FactsPack(
        as_of=date(2026, 11, 11),
        facts=[
            {"id": "nav", "value": "11000.00", "unit": "USD", **source},
            {"id": "positions_count", "value": "3", "unit": "vị thế", **source},
            {"id": "alloc_0_weight", "value": "60.00", "unit": "%", "label": "XYZ", **source},
            {"id": "alloc_1_weight", "value": "25.50", "unit": "%", "label": "ABC", **source},
            {"id": "alloc_2_weight", "value": "14.50", "unit": "%", "label": "GLD", **source},
            {"id": "top_weight", "value": "60.00", "unit": "%", "symbol": "XYZ", **source},
            {"id": "missing_prices", "value": "1", "unit": "count", "detail": ["XYZ 2026-11-10"], **source},
        ],
        holdings_symbols=list(SYMBOLS),
        asset_groups=[
            {"asset_type": "etf", "positions": 1, "weight": "14.50"},
            {"asset_type": "stock", "positions": 2, "weight": "85.50"},
        ],
    )


class _Recorder:
    """Nhà cung cấp giả: ghi lại payload nhận được và trả một câu hợp lệ không dẫn tên mã."""

    model = "recorder"

    def __init__(self, redact: bool | None = None) -> None:
        self.seen: list[dict[str, Any]] = []
        if redact is not None:
            self.redact_identifiers = redact

    def generate(self, payload: dict[str, Any], *, note: str | None) -> ProviderResult:
        self.seen.append(payload)
        output = {"headline": "Tóm tắt danh mục.", "statements": [{"text": "NAV là 11000 USD.", "fact_ids": ["nav"]}],
                  "data_gaps": []}
        return ProviderResult(output=output, stop_reason="end_turn", model=self.model)


def test_nha_cung_cap_that_khong_nhan_ten_ma():
    recorder = _Recorder()
    _attempt(recorder, _pack(), note=None)
    sent = json.dumps(recorder.seen[0], ensure_ascii=False)
    for symbol in SYMBOLS:
        assert symbol not in sent, f"tên mã {symbol} lọt vào payload gửi nhà cung cấp"
    assert "holdings_symbols" not in recorder.seen[0]
    assert "symbol" not in {key for fact in recorder.seen[0]["facts"] for key in fact}


def test_payload_nha_cung_cap_co_tong_hop_theo_loai_tai_san():
    recorder = _Recorder()
    _attempt(recorder, _pack(), note=None)
    assert recorder.seen[0]["asset_groups"] == [
        {"asset_type": "etf", "positions": 1, "weight": "14.50"},
        {"asset_type": "stock", "positions": 2, "weight": "85.50"},
    ]


def test_payload_nha_cung_cap_giu_fact_id_on_dinh():
    pack = _pack()
    sent_ids = [fact["id"] for fact in pack.provider_payload()["facts"]]
    internal_ids = [fact["id"] for fact in pack.payload()["facts"]]
    assert sent_ids == internal_ids


def test_payload_nha_cung_cap_giu_gia_tri_so_lieu_va_bo_ten_mo_ta():
    payload = _pack().provider_payload()
    by_id = {fact["id"]: fact for fact in payload["facts"]}
    assert by_id["alloc_0_weight"]["value"] == "60.00"
    assert by_id["top_weight"]["value"] == "60.00"
    assert by_id["missing_prices"]["value"] == "1"
    assert "label" not in by_id["alloc_0_weight"]
    assert "symbol" not in by_id["top_weight"]
    assert "detail" not in by_id["missing_prices"]
    assert payload["holdings_symbols_count"] == 3


def test_duong_stub_nhan_payload_day_du_nhu_cu():
    pack = _pack()
    recorder = _Recorder(redact=False)
    _attempt(recorder, pack, note=None)
    assert recorder.seen[0] == pack.payload()


def test_stub_van_viet_ten_ma_nhu_cu():
    # Đường stub không đổi: tóm tắt nội bộ của stub vẫn dùng nhãn mã (FX-8 và kiểm thử stub dựa vào đây).
    output = StubProvider().generate(_pack().payload(), note=None).output
    texts = " ".join(statement["text"] for statement in output["statements"])
    assert "XYZ" in texts and "ABC" in texts


def _items(*pairs: tuple[str, str]) -> list[dict[str, Any]]:
    return [{"label": label, "weight": {"value": value}} for label, value in pairs]


def test_nguong_nhom_toi_thieu_la_hang_so_co_ten():
    # Ngưỡng là hằng số có tên, không phải số rải rác trong logic.
    assert assistant.ASSET_GROUP_MIN_POSITIONS == 3


def test_asset_groups_tong_hop_theo_loai_va_bo_ma():
    # Nhóm stock có 3 vị thế (đạt ngưỡng) giữ tỷ trọng; ETF chỉ 1 vị thế gộp vào "khac" không kèm tỷ trọng.
    items = _items(("XYZ", "60.00"), ("ABC", "25.50"), ("QWE", "0.00"), ("GLD", "14.50"))
    types = {"XYZ": "stock", "ABC": "stock", "QWE": "stock", "GLD": "etf"}
    groups = asset_groups(items, types)
    assert groups == [
        {"asset_type": "khac", "positions": 1},
        {"asset_type": "stock", "positions": 3, "weight": "85.50"},
    ]
    assert not any(symbol in json.dumps(groups) for symbol in ("XYZ", "ABC", "GLD", "QWE"))


def test_nhom_1_ma_bi_gop_vao_khac_va_bo_ty_trong():
    # Một mã đứng riêng (loại "stock", 1 vị thế) không lộ tỷ trọng: gộp vào "khac", khac có 1 vị thế nên không có weight.
    items = _items(("XYZ", "60.00"), ("ABC", "25.50"), ("GLD", "14.50"), ("LA", "10.00"))
    types = {"XYZ": "etf", "ABC": "etf", "GLD": "etf", "LA": "stock"}
    groups = asset_groups(items, types)
    assert groups == [
        {"asset_type": "etf", "positions": 3, "weight": "100.00"},
        {"asset_type": "khac", "positions": 1},
    ]
    assert "weight" not in groups[1]


def test_mot_ma_duy_nhat_khong_co_ty_trong():
    groups = asset_groups(_items(("LA", "10.00")), {})
    assert groups == [{"asset_type": "khac", "positions": 1}]


def test_dung_nguong_nhom_van_co_ty_trong():
    # Đúng ngưỡng: nhóm đủ ba vị thế được giữ tỷ trọng.
    items = _items(("A1", "30.00"), ("A2", "30.00"), ("A3", "10.00"))
    groups = asset_groups(items, {"A1": "stock", "A2": "stock", "A3": "stock"})
    assert groups == [{"asset_type": "stock", "positions": 3, "weight": "70.00"}]


def test_duoi_nguong_mot_vi_the_bi_gop_vao_khac():
    # Dưới ngưỡng (2 vị thế): không đứng riêng, gộp vào "khac".
    items = _items(("A1", "30.00"), ("A2", "30.00"), ("B1", "40.00"))
    groups = asset_groups(items, {"A1": "stock", "A2": "stock", "B1": "etf"})
    assert groups == [{"asset_type": "khac", "positions": 3, "weight": "100.00"}]


def test_tren_nguong_giu_nguyen_tung_nhom():
    # Trên ngưỡng (4 vị thế): giữ nhóm, tỷ trọng chi tiết.
    items = _items(("A1", "20.00"), ("A2", "20.00"), ("A3", "20.00"), ("A4", "20.00"), ("B1", "20.00"))
    types = {"A1": "stock", "A2": "stock", "A3": "stock", "A4": "stock", "B1": "etf"}
    groups = asset_groups(items, types)
    assert groups == [{"asset_type": "khac", "positions": 1}, {"asset_type": "stock", "positions": 4, "weight": "80.00"}]
    assert "weight" not in groups[0]


def test_asset_groups_mã_thieu_loai_vao_nhom_khac():
    # Một mã thiếu loại: vào "khac", và vì chỉ có 1 vị thế nên không có tỷ trọng.
    groups = asset_groups(_items(("LA", "10.00")), {})
    assert groups == [{"asset_type": "khac", "positions": 1}]


def test_thuoc_tinh_redact_mac_dinh_la_bat_cho_nha_cung_cap_that():
    # Nhà cung cấp không khai báo thuộc tính thì mặc định coi là nhà cung cấp ngoài: không gửi tên mã.
    assert assistant.AnthropicProvider(api_key="k", model="m").redact_identifiers is True
    assert StubProvider.redact_identifiers is False
