"""Schema đồng bộ giá Twelve Data (T11-2): POST /admin/price-sync và GET /admin/price-sync-runs.

Tên trường khớp docs/hop-dong/openapi.yaml (PriceSyncRun). Ràng buộc chéo trường (status và finished_at, khoảng
yêu cầu) do app.services.price_sync kiểm, vì JSON Schema không so được các giá trị này.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class PriceSyncRequest(BaseModel):
    """Thân POST. Mọi trường tùy chọn; `{}` nghĩa là mọi tài sản đang hoạt động, khoảng mặc định theo mã.

    Trường lạ (kể cả khóa API) bị từ chối bằng 422 `unknown_field`. Khóa Twelve Data chỉ đọc từ cấu hình máy chủ.
    """

    model_config = ConfigDict(extra="forbid")

    symbols: list[str] | None = None
    start: str | None = None
    end: str | None = None


class PriceSyncRunOut(BaseModel):
    id: str
    trigger: str
    source: str
    status: str
    started_at: str
    finished_at: str | None
    requested_start: str | None
    requested_end: str | None
    symbols_requested: int
    records_upserted: int
    records_rejected: int
    missing: list[dict[str, str]]
    last_error: str | None


class PriceSyncRunListOut(BaseModel):
    items: list[PriceSyncRunOut]
