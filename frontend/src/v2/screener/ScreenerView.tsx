import { useEffect, useMemo, useState, type FormEvent } from "react";
import { getExchanges, getScreener } from "../../api/resources";
import type { Exchange, ScreenerResult } from "../../api/types";
import { EmptyState, ErrorState, Skeleton } from "../components/States";
import { formatMoney, formatPercent } from "../portfolio/format";
import {
  EMPTY_SCREENER_FILTERS,
  SCREENER_TYPE_OPTIONS,
  buildScreenerParams,
  screenerAsOf,
  screenerError,
  screenerTypeLabel,
  totalPages,
  type ScreenerFilterValues,
} from "./screener-model";
import "../b2.css";

const PAGE_SIZE = 20;

interface LoadState {
  key: string;
  status: "loading" | "ready" | "error";
  data: ScreenerResult | null;
  error: unknown;
}

export function ScreenerView() {
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [filters, setFilters] = useState<ScreenerFilterValues>(EMPTY_SCREENER_FILTERS);
  const [applied, setApplied] = useState<ScreenerFilterValues>(EMPTY_SCREENER_FILTERS);
  const [page, setPage] = useState(1);
  const [attempt, setAttempt] = useState(0);
  const [load, setLoad] = useState<LoadState | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    getExchanges(controller.signal).then(
      (result) => {
        if (!controller.signal.aborted) setExchanges(result.items);
      },
      () => {
        // Ô sàn vẫn dùng được bằng cách chọn "Tất cả"; lỗi danh sách sàn không chặn bộ lọc.
      },
    );
    return () => controller.abort();
  }, []);

  const params = useMemo(() => buildScreenerParams(applied, page, PAGE_SIZE), [applied, page]);
  const key = JSON.stringify(params);

  useEffect(() => {
    const controller = new AbortController();
    setLoad({ key, status: "loading", data: null, error: null });
    getScreener(params, controller.signal).then(
      (result) => {
        if (!controller.signal.aborted) setLoad({ key, status: "ready", data: result, error: null });
      },
      (error: unknown) => {
        if (!controller.signal.aborted) setLoad({ key, status: "error", data: null, error });
      },
    );
    return () => controller.abort();
  }, [key, attempt, params]);

  const current = load !== null && load.key === key ? load : null;
  const total = current?.data?.total ?? 0;
  const pages = totalPages(total, PAGE_SIZE);
  const pageSize = current?.data?.page_size ?? PAGE_SIZE;

  function setFilter<K extends keyof ScreenerFilterValues>(field: K, value: ScreenerFilterValues[K]) {
    setFilters((previous) => ({ ...previous, [field]: value }));
  }

  function apply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    // Mọi lần đổi bộ lọc đều đưa kết quả về trang đầu.
    setPage(1);
    setApplied(filters);
  }

  function reset() {
    setFilters(EMPTY_SCREENER_FILTERS);
    setApplied(EMPTY_SCREENER_FILTERS);
    setPage(1);
  }

  return (
    <div className="v2-page b2-page">
      <header className="v2-page-head">
        <h1>Bộ lọc mã</h1>
        <p className="v2-muted">
          Lọc theo sàn, loại tài sản, ngành, khoảng giá và mức thay đổi. Bảng chỉ trình bày dữ liệu thị trường:
          không có cột điểm hay khuyến nghị.
        </p>
      </header>

      <section className="v2-panel" aria-labelledby="b2-screener-filters">
        <h2 id="b2-screener-filters">Điều kiện lọc</h2>
        <form className="v2-form" onSubmit={apply}>
          <div className="b2-filter-grid">
            <label className="v2-field">
              <span className="v2-label">Sàn</span>
              <select
                id="b2-screener-exchange"
                className="v2-select"
                value={filters.exchange}
                onChange={(event) => setFilter("exchange", event.currentTarget.value)}
              >
                <option value="">Tất cả sàn</option>
                {exchanges.map((item) => (
                  <option key={item.mic} value={item.mic}>{item.mic} · {item.name}</option>
                ))}
              </select>
            </label>
            <label className="v2-field">
              <span className="v2-label">Loại tài sản</span>
              <select
                id="b2-screener-type"
                className="v2-select"
                value={filters.assetType}
                onChange={(event) => setFilter("assetType", event.currentTarget.value)}
              >
                {SCREENER_TYPE_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>{option.label}</option>
                ))}
              </select>
            </label>
            <label className="v2-field">
              <span className="v2-label">Ngành</span>
              <input
                id="b2-screener-sector"
                className="v2-input"
                value={filters.sector}
                placeholder="Ví dụ: Ngân hàng"
                onChange={(event) => setFilter("sector", event.currentTarget.value)}
              />
            </label>
            <label className="v2-field">
              <span className="v2-label">Giá từ</span>
              <input
                id="b2-screener-price-min"
                className="v2-input"
                inputMode="decimal"
                placeholder="10000"
                value={filters.priceMin}
                onChange={(event) => setFilter("priceMin", event.currentTarget.value)}
              />
            </label>
            <label className="v2-field">
              <span className="v2-label">Giá đến</span>
              <input
                id="b2-screener-price-max"
                className="v2-input"
                inputMode="decimal"
                placeholder="50000"
                value={filters.priceMax}
                onChange={(event) => setFilter("priceMax", event.currentTarget.value)}
              />
            </label>
            <label className="v2-field">
              <span className="v2-label">Số phiên tính thay đổi</span>
              <input
                id="b2-screener-change-days"
                className="v2-input"
                inputMode="numeric"
                value={filters.changeDays}
                onChange={(event) => setFilter("changeDays", event.currentTarget.value)}
              />
            </label>
            <label className="v2-field">
              <span className="v2-label">Thay đổi từ (%)</span>
              <input
                id="b2-screener-change-min"
                className="v2-input"
                inputMode="decimal"
                placeholder="-5"
                value={filters.changeMin}
                onChange={(event) => setFilter("changeMin", event.currentTarget.value)}
              />
            </label>
            <label className="v2-field">
              <span className="v2-label">Thay đổi đến (%)</span>
              <input
                id="b2-screener-change-max"
                className="v2-input"
                inputMode="decimal"
                placeholder="5"
                value={filters.changeMax}
                onChange={(event) => setFilter("changeMax", event.currentTarget.value)}
              />
            </label>
          </div>
          <p className="v2-field-help">
            Nhập số thập phân dạng 10000 hoặc 10000,5. Đổi bộ lọc sẽ đưa kết quả về trang đầu.
          </p>
          <div className="b2-actions">
            <button type="submit" className="v2-button">Áp dụng bộ lọc</button>
            <button type="button" className="v2-button v2-button-quiet" onClick={reset}>Xóa bộ lọc</button>
          </div>
        </form>
      </section>

      <section className="v2-panel" aria-labelledby="b2-screener-results">
        <h2 id="b2-screener-results">Kết quả</h2>
        {current === null || current.status === "loading" ? (
          <Skeleton label="Đang tải kết quả bộ lọc" />
        ) : current.status === "error" ? (
          <ErrorState
            title="Không tải được kết quả bộ lọc"
            body={screenerError(current.error)}
            onRetry={() => setAttempt((value) => value + 1)}
          />
        ) : current.data !== null && current.data.items.length === 0 ? (
          <EmptyState title="Không có mã phù hợp" body="Nới điều kiện lọc rồi áp dụng lại." />
        ) : current.data !== null ? (
          <>
            <div className="v2-table-wrap">
              <table className="v2-table" aria-label="Kết quả bộ lọc mã">
                <caption className="v2-visually-hidden">
                  {current.data.total} mã phù hợp; trang {current.data.page} trên {pages}
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Mã</th>
                    <th scope="col">Tên</th>
                    <th scope="col">Sàn</th>
                    <th scope="col">Loại</th>
                    <th scope="col">Ngành</th>
                    <th scope="col">Giá</th>
                    <th scope="col">Tiền</th>
                    <th scope="col">Thay đổi</th>
                    <th scope="col">Ngày chốt</th>
                  </tr>
                </thead>
                <tbody>
                  {current.data.items.map((item) => (
                    <tr key={`${item.exchange}:${item.symbol}`}>
                      <th scope="row">{item.symbol}</th>
                      <td>{item.name}</td>
                      <td>{item.exchange}</td>
                      <td>{screenerTypeLabel(item.asset_type)}</td>
                      <td>{item.sector ?? "—"}</td>
                      <td>{formatMoney(item.close, item.currency) ?? "—"}</td>
                      <td>{item.currency}</td>
                      <td>{formatPercent(item.change_pct, true) ?? "—"}</td>
                      <td>{screenerAsOf(item)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="b2-pager">
              <span>
                {current.data.total} mã · trang {current.data.page} / {pages} · {pageSize} mã mỗi trang
              </span>
              <div className="b2-actions">
                <button
                  type="button"
                  className="v2-button v2-button-quiet"
                  disabled={current.data.page <= 1}
                  onClick={() => setPage((value) => Math.max(1, value - 1))}
                >
                  Trang trước
                </button>
                <button
                  type="button"
                  className="v2-button v2-button-quiet"
                  disabled={current.data.page >= pages}
                  onClick={() => setPage((value) => Math.min(pages, value + 1))}
                >
                  Trang sau
                </button>
              </div>
            </div>
          </>
        ) : null}
      </section>
    </div>
  );
}
