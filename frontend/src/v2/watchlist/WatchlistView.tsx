import { useEffect, useState, type FormEvent } from "react";
import { ApiError } from "../../api/client";
import { marketHash } from "../market/market-model";
import {
  addWatchlistItem,
  createWatchlist,
  deleteWatchlist,
  getAssets,
  getWatchlistQuotes,
  getWatchlists,
  removeWatchlistItem,
  updateWatchlist,
} from "../../api/resources";
import type { Asset, Quote, Watchlist } from "../../api/types";
import { EmptyState, ErrorState, Skeleton } from "../components/States";
import { formatMoney, formatPercent, formatQuantity } from "../portfolio/format";
import {
  assetOptionLabel,
  quoteCurrency,
  quotesAfterFetch,
  watchlistError,
  watchlistRows,
} from "./watchlist-model";
import "../b2.css";

export interface WatchlistViewProps {
  csrfToken: string | null;
}

interface ListsState {
  loading: boolean;
  items: Watchlist[];
  error: unknown;
}

interface QuotesState {
  watchlistId: string | null;
  loading: boolean;
  items: Quote[];
  error: unknown;
}

function priceText(close: string | null, currency: string | null): string {
  if (close === null) return "—";
  if (currency === "VND" || currency === "USD") return formatMoney(close, currency) ?? close;
  return formatQuantity(close) ?? close;
}

export function WatchlistView({ csrfToken }: WatchlistViewProps) {
  const [lists, setLists] = useState<ListsState>({ loading: true, items: [], error: null });
  const [listKey, setListKey] = useState(0);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [quotes, setQuotes] = useState<QuotesState>({ watchlistId: null, loading: false, items: [], error: null });
  const [quotesKey, setQuotesKey] = useState(0);
  const [assets, setAssets] = useState<Asset[]>([]);
  const [assetsError, setAssetsError] = useState<unknown>(null);
  const [createName, setCreateName] = useState("");
  const [renameValue, setRenameValue] = useState("");
  const [exchange, setExchange] = useState("");
  const [assetId, setAssetId] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    setLists((previous) => ({ ...previous, loading: true, error: null }));
    getWatchlists(controller.signal).then(
      (result) => {
        if (controller.signal.aborted) return;
        setLists({ loading: false, items: result.items, error: null });
        setSelectedId((current) =>
          current !== null && result.items.some((item) => item.id === current)
            ? current
            : result.items[0]?.id ?? null,
        );
      },
      (error: unknown) => {
        if (!controller.signal.aborted) setLists({ loading: false, items: [], error });
      },
    );
    return () => controller.abort();
  }, [listKey]);

  useEffect(() => {
    const controller = new AbortController();
    getAssets("", controller.signal).then(
      (result) => {
        if (controller.signal.aborted) return;
        setAssets(result.items.filter((item) => Boolean(item.id)));
        setAssetsError(null);
      },
      (error: unknown) => {
        if (!controller.signal.aborted) setAssetsError(error);
      },
    );
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (selectedId === null) {
      setQuotes({ watchlistId: null, loading: false, items: [], error: null });
      return;
    }
    const controller = new AbortController();
    const requestedId = selectedId;
    setQuotes({ watchlistId: requestedId, loading: true, items: [], error: null });
    getWatchlistQuotes(requestedId, undefined, controller.signal).then(
      (result) => {
        if (controller.signal.aborted) return;
        // Phản hồi của danh sách trước không được ghi đè danh sách mới.
        setQuotes((previous) => quotesAfterFetch(previous, requestedId, result.quotes, null));
      },
      (error: unknown) => {
        if (controller.signal.aborted) return;
        setQuotes((previous) => quotesAfterFetch(previous, requestedId, null, error));
      },
    );
    return () => controller.abort();
  }, [selectedId, quotesKey]);

  const selected = lists.items.find((item) => item.id === selectedId) ?? null;

  useEffect(() => {
    setRenameValue(selected?.name ?? "");
    setConfirmDelete(false);
  }, [selected?.id, selected?.name]);

  const exchanges = [...new Set(assets.map((asset) => asset.exchange))].sort();
  const exchangeAssets = assets.filter((asset) => asset.exchange === exchange);
  const assetsBySymbol = new Map(assets.map((asset) => [asset.id, asset]));

  useEffect(() => {
    if (exchange === "" && exchanges.length > 0) setExchange(exchanges[0]);
  }, [exchange, exchanges]);

  async function perform(action: string, work: () => Promise<void>): Promise<void> {
    if (!csrfToken) {
      setActionError("Chưa sẵn sàng mã bảo vệ phiên. Tải lại trang trước khi sửa danh sách.");
      return;
    }
    setBusy(action);
    setActionError(null);
    setNotice(null);
    try {
      await work();
      setListKey((value) => value + 1);
      setQuotesKey((value) => value + 1);
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) return;
      setActionError(watchlistError(error));
    } finally {
      setBusy(null);
    }
  }

  function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = createName.trim();
    if (name === "" || !csrfToken) return;
    void perform("create", async () => {
      const created = await createWatchlist(name, csrfToken);
      setCreateName("");
      setSelectedId(created.id);
      setNotice(`Đã tạo danh sách “${created.name}”.`);
    });
  }

  function rename(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected || !csrfToken) return;
    const name = renameValue.trim();
    if (name === "" || name === selected.name) return;
    void perform("rename", async () => {
      const updated = await updateWatchlist(selected.id, name, csrfToken);
      setNotice(`Đã đổi tên danh sách thành “${updated.name}”.`);
    });
  }

  function remove() {
    if (!selected || !csrfToken) return;
    void perform("delete", async () => {
      await deleteWatchlist(selected.id, csrfToken);
      setNotice(`Đã xóa danh sách “${selected.name}”.`);
      setSelectedId(null);
      setConfirmDelete(false);
    });
  }

  function addItem(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected || !csrfToken || assetId === "") return;
    void perform("add", async () => {
      const added = await addWatchlistItem(selected.id, assetId, csrfToken);
      setAssetId("");
      setNotice(`Đã thêm ${added.symbol}${added.exchange ? ` · ${added.exchange}` : ""} vào danh sách.`);
    });
  }

  function removeItem(assetIdToRemove: string, symbol: string) {
    if (!selected || !csrfToken) return;
    void perform(`remove:${assetIdToRemove}`, async () => {
      await removeWatchlistItem(selected.id, assetIdToRemove, csrfToken);
      setNotice(`Đã bỏ ${symbol} khỏi danh sách.`);
    });
  }

  const rows = selected === null ? [] : watchlistRows(selected, quotes.items);
  const quotesCurrent = quotes.watchlistId === selected?.id;

  return (
    <div className="v2-page b2-page">
      <header className="v2-page-head">
        <h1>Danh sách theo dõi</h1>
        <p className="v2-muted">
          Theo dõi mã theo sàn và xem giá đóng cửa gần nhất. Mỗi danh sách tối đa 100 mã; mỗi người dùng tối đa
          10 danh sách.
        </p>
      </header>

      {actionError !== null ? (
        <section className="v2-notice v2-notice-err" role="alert" aria-label="Lỗi danh sách theo dõi">
          {actionError}
        </section>
      ) : null}
      {notice !== null ? (
        <p className="v2-notice v2-notice-ok" role="status">{notice}</p>
      ) : null}

      {lists.loading && lists.items.length === 0 ? <Skeleton label="Đang tải danh sách theo dõi" /> : null}
      {lists.error !== null ? (
        <ErrorState
          title="Không tải được danh sách theo dõi"
          body={watchlistError(lists.error)}
          onRetry={() => setListKey((value) => value + 1)}
        />
      ) : null}

      {lists.error === null && !lists.loading ? (
        <div className="b2-watchlist-grid">
          <section className="v2-panel" aria-labelledby="b2-watchlist-lists">
            <h2 id="b2-watchlist-lists">Danh sách của bạn</h2>
            {lists.items.length === 0 ? (
              <p className="v2-muted" role="status">Chưa có danh sách nào. Tạo danh sách đầu tiên bên dưới.</p>
            ) : (
              <ul className="b2-watchlist-list">
                {lists.items.map((item) => (
                  <li key={item.id}>
                    <button
                      type="button"
                      className={item.id === selectedId ? "b2-watchlist-button is-active" : "b2-watchlist-button"}
                      aria-pressed={item.id === selectedId}
                      onClick={() => {
                        setSelectedId(item.id);
                        setActionError(null);
                        setNotice(null);
                      }}
                    >
                      <span>{item.name}</span>
                      <small>{item.symbols_count ?? item.items.length} mã</small>
                    </button>
                  </li>
                ))}
              </ul>
            )}
            <form className="v2-form" onSubmit={create}>
              <label className="v2-field">
                <span className="v2-label">Tên danh sách mới</span>
                <input
                  id="b2-watchlist-new-name"
                  className="v2-input"
                  value={createName}
                  maxLength={80}
                  onChange={(event) => setCreateName(event.currentTarget.value)}
                />
              </label>
              <div className="b2-actions">
                <button type="submit" className="v2-button" disabled={createName.trim() === "" || busy !== null || !csrfToken}>
                  {busy === "create" ? "Đang tạo…" : "Tạo danh sách"}
                </button>
              </div>
            </form>
          </section>

          <div className="b2-watchlist-detail">
            {selected === null ? (
              <EmptyState title="Chưa chọn danh sách" body="Chọn một danh sách ở cột bên trái hoặc tạo danh sách mới." />
            ) : (
              <>
                <section className="v2-panel" aria-labelledby="b2-watchlist-detail-title">
                  <div className="b2-section-head">
                    <h2 id="b2-watchlist-detail-title">{selected.name}</h2>
                    <span className="b2-badge">{selected.symbols_count ?? selected.items.length} mã</span>
                  </div>
                  <form className="b2-inline-form" onSubmit={rename}>
                    <label className="v2-field">
                      <span className="v2-label">Đổi tên danh sách</span>
                      <input
                        id="b2-watchlist-rename"
                        className="v2-input"
                        value={renameValue}
                        maxLength={80}
                        onChange={(event) => setRenameValue(event.currentTarget.value)}
                      />
                    </label>
                    <button
                      type="submit"
                      className="v2-button v2-button-quiet"
                      disabled={busy !== null || renameValue.trim() === "" || renameValue.trim() === selected.name || !csrfToken}
                    >
                      {busy === "rename" ? "Đang lưu…" : "Lưu tên"}
                    </button>
                  </form>
                  <div className="b2-actions">
                    {confirmDelete ? (
                      <>
                        <span className="v2-field-error" role="alert">Xóa danh sách này và toàn bộ mã bên trong?</span>
                        <button type="button" className="v2-button" onClick={remove} disabled={busy !== null || !csrfToken}>
                          {busy === "delete" ? "Đang xóa…" : "Xác nhận xóa"}
                        </button>
                        <button type="button" className="v2-button v2-button-quiet" onClick={() => setConfirmDelete(false)}>
                          Hủy
                        </button>
                      </>
                    ) : (
                      <button type="button" className="v2-button v2-button-quiet" onClick={() => setConfirmDelete(true)}>
                        Xóa danh sách
                      </button>
                    )}
                  </div>
                  <form className="b2-inline-form" onSubmit={addItem}>
                    <label className="v2-field">
                      <span className="v2-label">Sàn</span>
                      <select
                        id="b2-watchlist-exchange"
                        className="v2-select"
                        value={exchange}
                        onChange={(event) => {
                          setExchange(event.currentTarget.value);
                          setAssetId("");
                        }}
                      >
                        {exchanges.length === 0 ? <option value="">Chưa tải được sàn</option> : null}
                        {exchanges.map((mic) => <option key={mic} value={mic}>{mic}</option>)}
                      </select>
                    </label>
                    <label className="v2-field">
                      <span className="v2-label">Mã tài sản</span>
                      <select
                        id="b2-watchlist-asset"
                        className="v2-select"
                        value={assetId}
                        disabled={exchangeAssets.length === 0}
                        onChange={(event) => setAssetId(event.currentTarget.value)}
                      >
                        <option value="">Chọn mã</option>
                        {exchangeAssets.map((asset) => (
                          <option key={asset.id} value={asset.id}>{assetOptionLabel(asset)}</option>
                        ))}
                      </select>
                    </label>
                    <button type="submit" className="v2-button" disabled={assetId === "" || busy !== null || !csrfToken}>
                      {busy === "add" ? "Đang thêm…" : "Thêm mã"}
                    </button>
                  </form>
                  {assetsError !== null ? (
                    <p className="v2-notice v2-notice-warn" role="status">
                      Không tải được danh mục tài sản để thêm mã. Thử lại sau.
                    </p>
                  ) : null}
                </section>

                <section className="v2-panel" aria-labelledby="b2-watchlist-quotes">
                  <h2 id="b2-watchlist-quotes">Giá theo danh sách</h2>
                  {!quotesCurrent || (quotes.loading && quotes.items.length === 0) ? (
                    <Skeleton label="Đang tải giá theo danh sách" />
                  ) : quotes.error !== null ? (
                    <ErrorState
                      title="Không tải được giá theo danh sách"
                      body={watchlistError(quotes.error)}
                      onRetry={() => setQuotesKey((value) => value + 1)}
                    />
                  ) : selected.items.length === 0 ? (
                    <EmptyState title="Danh sách chưa có mã" body="Chọn sàn và mã ở trên để thêm mã đầu tiên." />
                  ) : (
                    <div className="v2-table-wrap">
                      <table className="v2-table" aria-label="Giá các mã theo dõi">
                        <caption className="v2-visually-hidden">Giá đóng cửa và thay đổi của mã trong danh sách</caption>
                        <thead>
                          <tr>
                            <th scope="col">Mã</th>
                            <th scope="col">Sàn</th>
                            <th scope="col">Ngày chốt</th>
                            <th scope="col">Giá</th>
                            <th scope="col">Thay đổi</th>
                            <th scope="col">Nguồn</th>
                            <th scope="col">Trạng thái</th>
                            <th scope="col">Thao tác</th>
                          </tr>
                        </thead>
                        <tbody>
                          {rows.map(({ item, quote, missing }) => {
                            const currency = quoteCurrency(quote, assetsBySymbol.get(item.asset_id)?.currency);
                            return (
                              <tr key={item.asset_id}>
                                <th scope="row"><a href={marketHash(item.asset_id, null)}>{item.symbol}</a></th>
                                <td>{item.exchange ?? quote?.exchange ?? "—"}</td>
                                <td>{quote?.as_of ?? "—"}</td>
                                <td>{missing ? "—" : priceText(quote?.close ?? null, currency)}</td>
                                <td>{missing ? "—" : formatPercent(quote?.change_percent, true) ?? "—"}</td>
                                <td>{quote?.price_source ?? "—"}</td>
                                <td>{missing ? "Thiếu giá" : quote?.is_simulated ? "Có giá · mô phỏng" : "Có giá"}</td>
                                <td>
                                  <button
                                    type="button"
                                    className="v2-button v2-button-quiet"
                                    aria-label={`Bỏ ${item.symbol} khỏi danh sách`}
                                    disabled={busy !== null || !csrfToken}
                                    onClick={() => removeItem(item.asset_id, item.symbol)}
                                  >
                                    Bỏ
                                  </button>
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  )}
                </section>
              </>
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
}
