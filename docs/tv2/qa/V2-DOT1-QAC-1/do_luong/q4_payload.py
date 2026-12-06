"""Q4 (V2-DOT1-QAC-1): đo độc lập payload gửi nhà cung cấp thật không chứa tên mã.

Không dùng cơ sở dữ liệu. Dựng một FactsPack có 4 mã (HPG, VIC, FPT, MSN), một mã thiếu giá, fact top_weight mang
khóa `symbol`, rồi chạy đường `assistant._attempt` (đường thật mà `summarize` dùng) với một provider giả ghi lại thân
request. Hai nhánh: nhà cung cấp ngoài (mặc định redact) và stub (không redact).

Chạy (từ thư mục backend):
    PYTHONUTF8=1 uv run --no-sync python ../docs/tv2/qa/V2-DOT1-QAC-1/do_luong/q4_payload.py
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[5] / "backend"))

from app.services import assistant  # noqa: E402
from app.services.assistant import FactsPack, ProviderResult, StubProvider  # noqa: E402

CODES = ["HPG", "VIC", "FPT", "MSN"]  # 4 mã; MSN là mã thiếu giá
ASSET_TYPES = {"HPG": "stock", "VIC": "stock", "FPT": "stock", "MSN": "stock_other"}
ITEMS = [  # như allocation_dict: label = mã, weight.value = tỷ trọng %
    {"label": "HPG", "weight": {"value": "36.36"}},
    {"label": "VIC", "weight": {"value": "28.00"}},
    {"label": "FPT", "weight": {"value": "20.00"}},
    {"label": "MSN", "weight": {"value": "15.64"}},
]


def build_pack() -> FactsPack:
    pack = FactsPack(as_of=date(2026, 11, 4), base_currency="USD")
    pack.holdings_symbols = [item["label"] for item in ITEMS]
    pack.asset_groups = assistant.asset_groups(ITEMS, ASSET_TYPES)
    pack.facts = [
        {"id": "nav", "value": "11000.00", "unit": "USD", "status": "ok", "source": "IPRM", "as_of": "2026-11-04"},
        {"id": "alloc_0_weight", "value": "36.36", "unit": "%", "status": "ok", "label": "HPG"},
        {"id": "alloc_1_weight", "value": "28.00", "unit": "%", "status": "ok", "label": "VIC"},
        {"id": "top_weight", "value": "36.36", "unit": "%", "status": "ok", "symbol": "HPG"},
        {"id": "missing_prices", "value": "1", "unit": "count", "status": "ok",
         "detail": ["MSN 2026-11-02"]},
    ]
    pack.data_gaps = ["Chưa có số liệu giá trị tại ngày chốt."]
    return pack


class RecordingProvider:
    """Nhà cung cấp giả: ghi thân request, trả một câu hợp lệ không có tên mã."""

    model = "claude-test-recorder"

    def __init__(self, redact: bool | None = None) -> None:
        self.seen: list[dict] = []
        if redact is not None:
            self.redact_identifiers = redact

    def generate(self, payload: dict, *, note: str | None) -> ProviderResult:
        self.seen.append(payload)
        output = {"headline": "Tóm tắt danh mục.",
                  "statements": [{"text": "Tỷ trọng lớn nhất là 36,36%.", "fact_ids": ["top_weight"]}],
                  "data_gaps": []}
        return ProviderResult(output=output, stop_reason="end_turn", model=self.model)


def main() -> None:
    failures = 0
    pack = build_pack()

    # 1) Nhà cung cấp ngoài: thân request không chứa mã nào.
    ext = RecordingProvider()  # không khai báo redact: mặc định là True
    assert getattr(ext, "redact_identifiers", True) is True
    out = assistant._attempt(ext, pack, note=None)
    body = json.dumps(ext.seen[0], ensure_ascii=False)
    leaked = [c for c in CODES if c in body]
    ok1 = out is not None and not leaked
    failures += 0 if ok1 else 1
    print(f"[{'PASS' if ok1 else 'FAIL'}] nhà cung cấp ngoài: mã lọt vào thân = {leaked or 'không'}; "
          f"độ dài thân = {len(body)} ký tự; _attempt trả kết quả = {out is not None}")

    # 2) Các khóa bị loại: holdings_symbols, label, symbol, detail có mặt trong thân không?
    keys_bad = []

    def walk(o, path=""):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ("holdings_symbols", "label", "symbol", "detail"):
                    keys_bad.append(f"{path}/{k}")
                walk(v, f"{path}/{k}")
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, f"{path}[{i}]")

    walk(ext.seen[0])
    ok2 = not keys_bad and "holdings_symbols_count" in ext.seen[0] and "asset_groups" in ext.seen[0]
    failures += 0 if ok2 else 1
    print(f"[{'PASS' if ok2 else 'FAIL'}] khóa mang tên mã trong thân = {keys_bad or 'không'}; "
          f"holdings_symbols_count = {ext.seen[0].get('holdings_symbols_count')}; "
          f"asset_groups = {ext.seen[0].get('asset_groups')}")

    # 3) Id fact giữ nguyên giữa payload nội bộ và payload gửi đi.
    internal_ids = [f["id"] for f in pack.payload()["facts"]]
    sent_ids = [f["id"] for f in ext.seen[0]["facts"]]
    ok3 = internal_ids == sent_ids
    failures += 0 if ok3 else 1
    print(f"[{'PASS' if ok3 else 'FAIL'}] id fact giữ nguyên: {sent_ids}")

    # 4) Đường stub: thân đúng bằng pack.payload() và có đủ mã.
    stub_rec = RecordingProvider(redact=False)
    assistant._attempt(stub_rec, pack, note=None)
    ok4 = stub_rec.seen[0] == pack.payload() and all(c in json.dumps(stub_rec.seen[0], ensure_ascii=False)
                                                       for c in CODES)
    failures += 0 if ok4 else 1
    print(f"[{'PASS' if ok4 else 'FAIL'}] stub (redact=False) nhận payload() nguyên, có đủ 4 mã: {ok4}")

    # 5) StubProvider thật vẫn khai báo redact_identifiers=False và nhận payload nguyên.
    ok5 = StubProvider.redact_identifiers is False
    failures += 0 if ok5 else 1
    print(f"[{'PASS' if ok5 else 'FAIL'}] StubProvider.redact_identifiers = {StubProvider.redact_identifiers}")

    # 6) Mã thiếu giá (MSN) không lọt vào thân ngoài, cả trong missing_prices.
    ok6 = "MSN" not in body
    failures += 0 if ok6 else 1
    print(f"[{'PASS' if ok6 else 'FAIL'}] mã thiếu giá MSN không có trong thân ngoài: {ok6}")

    print(f"TỔNG: {'0 lỗi' if failures == 0 else str(failures) + ' lỗi'} trên 6 kiểm")


if __name__ == "__main__":
    main()
