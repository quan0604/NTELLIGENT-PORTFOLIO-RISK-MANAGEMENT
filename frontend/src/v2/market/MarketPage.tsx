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
import type { Position, Transaction, Watchlist } from "../../api/types";
import { EmptyState, ErrorState, Skeleton } from "../components/States";
import {
  MARKET_TABS,
  averageCost,
  marketHash,
  parseMarketHash,
  tradeMarkers,
  type CandleBar,
  type MarketAsset,
  type MarketTab,
  type TradeMarker,
} from "./market-model";
import { PriceChart } from "./PriceChart";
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

/** "Tất cả" dùng nến tuần để không vẽ hàng nghìn cột; các khoảng khác dùng nến ngày. */
function intervalFor(range: CandleRange): CandleInterval {
  return range === "ALL" ? "week" : "day";
}

type LoadState =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; series: CandleSeries; summary: AssetSummary };

type WatchState = { status: "loading" } | { status: "error" } | { status: "ready"; items: Watchlist[] };

type PickState = { status: "idle" } | { status: "loading" } | { status: "error" } | { status: "empty" };

type TradingState = { trades: Transaction[]; positions: Position[] } | null;

/**
 * Trang Thị trường. Mã và tab nằm trong hash (`#/ma?a=<id>&tab=…&p=<danh mục>`).
 * Thiếu mã thì chọn mã đầu của danh sách theo dõi đầu tiên, rồi mới đến mã đầu của danh sách mã.
 */
export function MarketPage({ hash, portfolioId }: { hash: string; portfolioId: string | null }) {
  const { assetId, tab } = parseMarketHash(hash);
  const [range, setRange] = useState<CandleRange>("3M");
  const [mode, setMode] = useState<"candle" | "line">("candle");
  const [showMa, setShowMa] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);
  const [watch, setWatch] = useState<WatchState>({ status: "loading" });
  const [pick, setPick] = useState<PickState>({ status: "idle" });
  const [load, setLoad] = useState<LoadState>({ status: "loading" });
  const [trading, setTrading] = useState<TradingState>(null);
  const [hoverDate, setHoverDate] = useState<string | null>(null);
  const interval = intervalFor(range);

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

  const firstWatched = watch.status === "ready" ? watch.items[0]?.items[0]?.asset_id ?? null : null;

  // Chưa có mã trong địa chỉ: ghi mã mặc định vào hash để địa chỉ luôn đủ thông tin.
  useEffect(() => {
    if (assetId !== null || watch.status === "loading") return;
    if (firstWatched !== null) {
      window.location.hash = marketHash(firstWatched, portfolioId, tab);
      return;
    }
    const controller = new AbortController();
    setPick({ status: "loading" });
    getAssets("", controller.signal)
      .then((result) => {
        if (controller.signal.aborted) return;
        const id = result.items.find((item) => item.id)?.id;
        if (id) window.location.hash = marketHash(id, portfolioId, tab);
        else setPick({ status: "empty" });
      })
      .catch(() => {
        if (!controller.signal.aborted) setPick({ status: "error" });
      });
    return () => controller.abort();
  }, [assetId, watch.status, firstWatched, portfolioId, tab, reloadKey]);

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

  const bars: CandleBar[] = ready ? ready.series.bars : [];
  const shownBar = bars.find((bar) => bar.date === hoverDate) ?? bars[bars.length - 1];
  const watchedItems = watch.status === "ready" ? watch.items[0]?.items ?? [] : [];
  const retry = () => setReloadKey((value) => value + 1);
  const selectAsset = (id: string) => {
    window.location.hash = marketHash(id, portfolioId, tab);
  };

  const header = (
    <header className="v2-page-head">
      <h1>Thị trường</h1>
    </header>
  );

  if (assetId === null) {
    return (
      <div className="v2-page mk-page">
        {header}
        {pick.status === "error" ? (
          <ErrorState title="Không tải được danh sách mã" body="Kiểm tra kết nối rồi thử lại." onRetry={retry} />
        ) : pick.status === "empty" ? (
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
            <h2 className="mk-title">{ready ? `${ready.summary.symbol} · ${ready.summary.exchange}` : "Đang tải mã"}</h2>
            {ready ? (
              <p className="mk-quote">
                <strong>{formatPrice(ready.summary.last_close)}</strong>{" "}
                <span className={percentTone(ready.summary.change_percent)}>{formatPercent(ready.summary.change_percent)}</span>
              </p>
            ) : null}
            {ready && (ready.series.is_simulated || ready.summary.is_simulated) ? (
              <span className="mk-badge">Dữ liệu mô phỏng</span>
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

          {tab !== "tong-quan" ? (
            <EmptyState title="Sắp có" body="Phần này làm ở giai đoạn 2." />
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
                    showMa={showMa}
                    markers={markers}
                    avgCost={avgCost}
                    onHover={onHover}
                  />
                  {markers.length > 0 || avgCost !== null ? (
                    <p className="v2-muted mk-legend">
                      {markers.length > 0 ? "▲ Mua · ▼ Bán" : null}
                      {markers.length > 0 && avgCost !== null ? " · " : null}
                      {avgCost !== null ? "- - Giá vốn" : null}
                    </p>
                  ) : null}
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
        />
      </div>
    </div>
  );
}
