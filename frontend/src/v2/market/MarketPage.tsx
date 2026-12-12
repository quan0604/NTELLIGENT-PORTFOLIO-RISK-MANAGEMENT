import { useCallback, useEffect, useMemo, useState } from "react";
import { messageWithRequestId } from "../../api/client";
import {
  getAssetSummary,
  getCandles,
  type AssetSummary,
  type CandleInterval,
  type CandleRange,
  type CandleSeries,
} from "../../api/market";
import { getAllTransactions, getAssets, getHoldings, getWatchlists } from "../../api/resources";
import type { Asset, Position, Transaction, Watchlist } from "../../api/types";
import { listInstruments, type InstrumentRow } from "../../api/workspace";
import { workspaceLinkForAsset } from "../workspace/workspace-model";
import { EmptyState, ErrorState, Skeleton } from "../components/States";
import { averageOnVisible, chartLegend } from "./analysis-model";
import {
  MARKET_TABS,
  averageCost,
  marketHash,
  parseMarketHash,
  snapToBars,
  tradeMarkers,
  type CandleBar,
  type MarketAsset,
  type MarketTab,
  type TradeMarker,
} from "./market-model";
import { CalendarTab } from "./CalendarTab";
import { NewsList } from "./NewsList";
import { PriceChart } from "./PriceChart";
import { SeasonalsTab } from "./SeasonalsTab";
import { TechnicalsTab } from "./TechnicalsTab";
import { WhatIfCard } from "./WhatIfCard";
import { SymbolPanel, formatCount, formatPercent, formatPrice, percentTone } from "./SymbolPanel";
import "./market.css";

const RANGE_OPTIONS: readonly { value: CandleRange; label: string }[] = [
  { value: "1M", label: "1T" },
  { value: "3M", label: "3T" },
  { value: "6M", label: "6T" },
  { value: "1Y", label: "1N" },
  { value: "ALL", label: "Tất cả" },
];

const TAB_LABELS: Record<MarketTab, string> = {
  "tong-quan": "Tổng quan",
  "tin-tuc": "Tin tức",
  "ky-thuat": "Kỹ thuật",
  "mua-vu": "Mùa vụ",
  lich: "Lịch KT",
};

const NO_MARKERS: TradeMarker[] = [];
const NO_ITEMS: Asset[] = [];
const NO_BARS: CandleBar[] = [];
const EMPTY_LINE: { time: string; value: number }[] = [];

/** "Tất cả" dùng nến tuần để không vẽ hàng nghìn cột; các khoảng khác dùng nến ngày. */
function intervalFor(range: CandleRange): CandleInterval {
  return range === "ALL" ? "week" : "day";
}

type LoadState =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; series: CandleSeries; summary: AssetSummary };

type WatchState = { status: "loading" } | { status: "error" } | { status: "ready"; items: Watchlist[] };

type CatalogState = { status: "loading" } | { status: "error" } | { status: "ready"; items: Asset[] };

export interface PickerOption {
  id: string;
  label: string;
}

/**
 * Các mã cho bộ chọn: lấy từ danh mục mã (chỉ mã có asset ID). Mã đang xem luôn có mặt,
 * kể cả khi danh mục chưa tải xong hoặc không chứa mã đó.
 */
export function pickerOptions(items: readonly Asset[], currentId: string, currentLabel: string): PickerOption[] {
  const options: PickerOption[] = [];
  for (const item of items) {
    if (item.id) options.push({ id: item.id, label: `${item.symbol} · ${item.exchange}` });
  }
  if (!options.some((option) => option.id === currentId)) options.unshift({ id: currentId, label: currentLabel });
  return options;
}

/** Bộ chọn mã bằng control select gốc. Giá trị là asset ID; nhãn có sàn để phân biệt mã trùng tên. */
export function MarketPicker({
  value,
  options,
  catalogError,
  onChange,
}: {
  value: string;
  options: readonly PickerOption[];
  catalogError: boolean;
  onChange: (assetId: string) => void;
}) {
  return (
    <div className="mk-picker">
      <label htmlFor="mk-asset-picker" className="mk-picker-label">
        Chọn mã
      </label>
      <select
        id="mk-asset-picker"
        className="mk-select"
        value={value}
        onChange={(event) => onChange(event.currentTarget.value)}
      >
        {options.map((option) => (
          <option key={option.id} value={option.id}>
            {option.label}
          </option>
        ))}
      </select>
      {catalogError ? (
        <span className="v2-muted mk-picker-note" role="status">
          Không tải được danh sách mã.
        </span>
      ) : null}
    </div>
  );
}

type TradingState = { trades: Transaction[]; positions: Position[] } | null;

/**
 * Trang Thị trường. Mã và tab nằm trong hash (`#/ma?a=<id>&tab=…&p=<danh mục>`).
 * Thiếu mã thì chọn mã đầu của danh sách theo dõi đầu tiên, rồi mới đến mã đầu của danh sách mã.
 */
export function MarketPage({
  hash,
  portfolioId,
  csrfToken = null,
}: {
  hash: string;
  portfolioId: string | null;
  csrfToken?: string | null;
}) {
  const { assetId, tab } = parseMarketHash(hash);
  const [range, setRange] = useState<CandleRange>("3M");
  const [mode, setMode] = useState<"candle" | "line">("candle");
  const [showMa, setShowMa] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);
  const [watch, setWatch] = useState<WatchState>({ status: "loading" });
  const [catalog, setCatalog] = useState<CatalogState>({ status: "loading" });
  const [load, setLoad] = useState<LoadState>({ status: "loading" });
  const [trading, setTrading] = useState<TradingState>(null);
  const [hoverDate, setHoverDate] = useState<string | null>(null);
  const interval = intervalFor(range);
  // Lịch sử ngày để tính MA20 đúng cho các ngày đang xem. Gắn mã sở hữu để không dùng nhầm mã khác.
  const [history, setHistory] = useState<{ assetId: string; bars: CandleBar[] } | null>(null);
  const needHistory = showMa && interval === "day";

  // Danh sách theo dõi: nguồn mã mặc định và cột phải.
  useEffect(() => {
    const controller = new AbortController();
    setWatch({ status: "loading" });
    getWatchlists(controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) setWatch({ status: "ready", items: result.items });
      })
      .catch(() => {
        if (!controller.signal.aborted) setWatch({ status: "error" });
      });
    return () => controller.abort();
  }, [reloadKey]);

  // Danh mục của Bàn biểu đồ: dùng để tìm instrument có cùng asset_id với mã đang xem.
  const [instrumentRows, setInstrumentRows] = useState<InstrumentRow[]>([]);
  useEffect(() => {
    const controller = new AbortController();
    listInstruments({}, controller.signal)
      .then((rows) => {
        if (!controller.signal.aborted) setInstrumentRows(rows);
      })
      .catch(() => {
        // Không có danh mục thì chỉ không hiện liên kết; phần Thị trường vẫn dùng bình thường.
        if (!controller.signal.aborted) setInstrumentRows([]);
      });
    return () => controller.abort();
  }, [reloadKey]);

  // Danh mục mã: nguồn của bộ chọn và của mã mặc định. Tải cả khi địa chỉ đã có mã.
  useEffect(() => {
    const controller = new AbortController();
    setCatalog({ status: "loading" });
    getAssets("", controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) setCatalog({ status: "ready", items: result.items });
      })
      .catch(() => {
        if (!controller.signal.aborted) setCatalog({ status: "error" });
      });
    return () => controller.abort();
  }, [reloadKey]);

  const firstWatched = watch.status === "ready" ? watch.items[0]?.items[0]?.asset_id ?? null : null;
  const firstCatalogId = catalog.status === "ready" ? catalog.items.find((item) => item.id)?.id ?? null : null;

  // Chưa có mã trong địa chỉ: mã đầu danh sách theo dõi, rồi mới đến mã đầu danh mục. Ghi vào hash.
  useEffect(() => {
    if (assetId !== null || watch.status === "loading") return;
    const target = firstWatched ?? firstCatalogId;
    if (target !== null) window.location.hash = marketHash(target, portfolioId, tab);
  }, [assetId, watch.status, firstWatched, firstCatalogId, portfolioId, tab]);

  // Nến và tóm tắt: đổi mã hoặc khoảng thời gian thì hủy yêu cầu cũ.
  useEffect(() => {
    if (assetId === null) return;
    const controller = new AbortController();
    const { signal } = controller;
    setLoad({ status: "loading" });
    setHoverDate(null);
    Promise.all([getCandles(assetId, range, interval, signal), getAssetSummary(assetId, signal)])
      .then(([series, summary]) => {
        if (!signal.aborted) setLoad({ status: "ready", series, summary });
      })
      .catch((error: unknown) => {
        if (!signal.aborted) {
          setLoad({ status: "error", message: messageWithRequestId(error, "Kiểm tra kết nối rồi thử lại.") });
        }
      });
    return () => controller.abort();
  }, [assetId, range, interval, reloadKey]);

  // Lịch sử ngày cho MA20: đổi mã thì xóa, bật MA ở khung ngày thì tải. Đổi mã hoặc tắt MA thì hủy yêu cầu cũ.
  useEffect(() => {
    setHistory(null);
    if (assetId === null || !needHistory) return;
    const controller = new AbortController();
    const { signal } = controller;
    const owner = assetId;
    getCandles(assetId, "ALL", "day", signal)
      .then((series) => {
        if (!signal.aborted) setHistory({ assetId: owner, bars: series.bars });
      })
      .catch(() => {
        if (!signal.aborted) setHistory(null);
      });
    return () => controller.abort();
  }, [assetId, needHistory]);

  // Giao dịch và nắm giữ của danh mục. Lỗi chỉ ẩn dấu mua bán và giá vốn, không chặn biểu đồ.
  useEffect(() => {
    if (portfolioId === null) {
      setTrading(null);
      return;
    }
    const controller = new AbortController();
    const { signal } = controller;
    setTrading(null);
    Promise.all([getAllTransactions(portfolioId, signal), getHoldings(portfolioId, signal)])
      .then(([trades, holdings]) => {
        if (!signal.aborted) setTrading({ trades, positions: holdings.positions });
      })
      .catch(() => {
        if (!signal.aborted) setTrading(null);
      });
    return () => controller.abort();
  }, [portfolioId]);

  const ready = load.status === "ready" ? load : null;
  const marketAsset = useMemo<MarketAsset | null>(
    () =>
      load.status === "ready"
        ? { id: load.summary.asset_id, symbol: load.summary.symbol, exchange: load.summary.exchange }
        : null,
    [load],
  );
  const markers = useMemo(
    () => (trading !== null && marketAsset !== null ? tradeMarkers(trading.trades, marketAsset) : NO_MARKERS),
    [trading, marketAsset],
  );
  const avgCost = useMemo(
    () => (trading !== null && marketAsset !== null ? averageCost(trading.positions, marketAsset) : null),
    [trading, marketAsset],
  );
  const onHover = useCallback((date: string | null) => setHoverDate(date), []);

  const bars: CandleBar[] = ready ? ready.series.bars : NO_BARS;
  // MA20 theo khung ngày lấy từ cả lịch sử; khung tuần (hoặc khi chưa có lịch sử) dùng nến đang hiển thị.
  const maSource = needHistory && history !== null && history.assetId === assetId ? history.bars : bars;
  const averageLine = useMemo(
    () => (showMa ? averageOnVisible(maSource, bars, 20) : EMPTY_LINE),
    [showMa, maSource, bars],
  );
  const priceDigits: 0 | 2 = ready?.series.currency === "VND" ? 0 : 2;
  // Chú thích chỉ nêu dấu mua/bán có trên các nến đang hiển thị và có giá vốn thật.
  const legend = chartLegend(snapToBars(markers, bars.map((bar) => bar.date)), avgCost !== null);
  const shownBar = bars.find((bar) => bar.date === hoverDate) ?? bars[bars.length - 1];
  const watchedItems = watch.status === "ready" ? watch.items[0]?.items ?? [] : [];
  const retry = () => setReloadKey((value) => value + 1);
  const selectAsset = (id: string) => {
    window.location.hash = marketHash(id, portfolioId, tab);
  };

  // Bộ chọn: mã đang xem luôn có trong danh sách, kể cả khi danh mục chưa tải xong.
  const currentLabel =
    ready && ready.summary.asset_id === assetId ? `${ready.summary.symbol} · ${ready.summary.exchange}` : "Mã đang xem";
  const catalogItems = catalog.status === "ready" ? catalog.items : NO_ITEMS;
  const options = useMemo(
    () => (assetId === null ? [] : pickerOptions(catalogItems, assetId, currentLabel)),
    [catalogItems, assetId, currentLabel],
  );

  // Chỉ có liên kết khi mã đang xem có instrument cùng asset_id trong Bàn biểu đồ.
  const workspaceTarget = assetId === null ? null : workspaceLinkForAsset(assetId, instrumentRows);

  const header = (
    <header className="v2-page-head">
      <h1>Thị trường</h1>
    </header>
  );

  if (assetId === null) {
    return (
      <div className="v2-page mk-page">
        {header}
        {catalog.status === "error" ? (
          <ErrorState title="Không tải được danh sách mã" body="Kiểm tra kết nối rồi thử lại." onRetry={retry} />
        ) : catalog.status === "ready" && firstCatalogId === null && firstWatched === null ? (
          <EmptyState title="Chưa có mã để xem" body="Thêm mã vào danh sách theo dõi rồi mở lại mục này." />
        ) : (
          <Skeleton label="Đang chọn mã" />
        )}
      </div>
    );
  }

  return (
    <div className="v2-page mk-page">
      {header}
      <div className="mk-layout">
        <section className="mk-main" aria-label="Biểu đồ và tóm tắt">
          <div className="mk-head">
            <MarketPicker
              value={assetId}
              options={options}
              catalogError={catalog.status === "error"}
              onChange={selectAsset}
            />
            {ready ? (
              <p className="mk-quote">
                <strong>{formatPrice(ready.summary.last_close)}</strong>{" "}
                <span className={percentTone(ready.summary.change_percent)}>{formatPercent(ready.summary.change_percent)}</span>
              </p>
            ) : null}
            {ready && (ready.series.is_simulated || ready.summary.is_simulated) ? (
              <span className="mk-badge">Dữ liệu mô phỏng</span>
            ) : null}
            {workspaceTarget !== null ? (
              <a className="ws-link" href={workspaceTarget}>
                Mở trên Bàn biểu đồ
              </a>
            ) : null}
          </div>

          <nav className="mk-tabs" aria-label="Phần xem mã">
            {MARKET_TABS.map((item) => (
              <a
                key={item}
                href={marketHash(assetId, portfolioId, item)}
                className={item === tab ? "mk-tab is-active" : "mk-tab"}
                aria-current={item === tab ? "page" : undefined}
              >
                {TAB_LABELS[item]}
              </a>
            ))}
          </nav>

          {tab === "ky-thuat" ? (
            <TechnicalsTab key={assetId} assetId={assetId} />
          ) : tab === "mua-vu" ? (
            <SeasonalsTab key={assetId} assetId={assetId} />
          ) : tab === "lich" ? (
            <CalendarTab />
          ) : tab === "tin-tuc" ? (
            <NewsList key={assetId} assetId={assetId} />
          ) : (
            <>
              <div className="mk-toolbar">
                <div className="mk-segment" role="group" aria-label="Khoảng thời gian">
                  {RANGE_OPTIONS.map((option) => (
                    <button
                      key={option.value}
                      type="button"
                      className={option.value === range ? "mk-segment-item is-active" : "mk-segment-item"}
                      aria-pressed={option.value === range}
                      onClick={() => setRange(option.value)}
                    >
                      {option.label}
                    </button>
                  ))}
                </div>
                <div className="mk-segment" role="group" aria-label="Kiểu biểu đồ">
                  <button
                    type="button"
                    className={mode === "candle" ? "mk-segment-item is-active" : "mk-segment-item"}
                    aria-pressed={mode === "candle"}
                    onClick={() => setMode("candle")}
                  >
                    Nến
                  </button>
                  <button
                    type="button"
                    className={mode === "line" ? "mk-segment-item is-active" : "mk-segment-item"}
                    aria-pressed={mode === "line"}
                    onClick={() => setMode("line")}
                  >
                    Đường
                  </button>
                </div>
                <label className="mk-check">
                  <input type="checkbox" checked={showMa} onChange={(event) => setShowMa(event.currentTarget.checked)} />
                  MA20
                </label>
              </div>

              {load.status === "loading" ? <Skeleton label="Đang tải biểu đồ" /> : null}
              {load.status === "error" ? (
                <ErrorState title="Không tải được dữ liệu mã" body={load.message} onRetry={retry} />
              ) : null}
              {ready && bars.length === 0 ? (
                <EmptyState title="Mã này chưa có giá" body="Nạp lịch sử giá rồi mở lại." />
              ) : null}
              {ready && bars.length > 0 && shownBar ? (
                <>
                  <p className="mk-ohlc" aria-live="polite">
                    <span>{shownBar.date}</span> Mở {formatPrice(shownBar.open)} · Cao {formatPrice(shownBar.high)} · Thấp{" "}
                    {formatPrice(shownBar.low)} · Đóng {formatPrice(shownBar.close)} · KL {formatCount(shownBar.volume)}
                  </p>
                  <PriceChart
                    bars={bars}
                    mode={mode}
                    averageLine={averageLine}
                    priceDigits={priceDigits}
                    markers={markers}
                    avgCost={avgCost}
                    onHover={onHover}
                  />
                  {legend !== "" ? <p className="v2-muted mk-legend">{legend}</p> : null}
                </>
              ) : null}
            </>
          )}
        </section>

        <SymbolPanel
          summary={ready ? ready.summary : null}
          watched={watchedItems}
          watchError={watch.status === "error"}
          currentId={assetId}
          onPick={selectAsset}
        >
          <WhatIfCard key={`${assetId}:${portfolioId}`} assetId={assetId} portfolioId={portfolioId} csrfToken={csrfToken} />
        </SymbolPanel>
      </div>
    </div>
  );
}
