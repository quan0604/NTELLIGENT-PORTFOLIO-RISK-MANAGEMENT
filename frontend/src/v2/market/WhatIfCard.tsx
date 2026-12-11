import { useEffect, useRef, useState, type FormEvent } from "react";
import { ApiError, fieldErrorsFrom, messageWithRequestId } from "../../api/client";
import { previewWhatIf, type WhatIfResult } from "../../api/market";
import { formatPrice } from "./SymbolPanel";
import { whatIfRows } from "./what-if-model";

function errorText(reason: unknown): string {
  if (reason instanceof ApiError) {
    if (reason.code === "insufficient_cash") return "Không đủ tiền mặt cho lệnh này.";
    if (reason.code === "insufficient_quantity") return "Danh mục không nắm đủ số lượng để bán.";
    const field = Object.values(fieldErrorsFrom(reason))[0];
    if (field !== undefined) return field;
  }
  return messageWithRequestId(reason, "Không tính được. Thử lại.");
}

/**
 * "Thử trước khi mua": gửi một lệnh giả định và hiện danh mục trước, sau. Không ghi gì vào sổ.
 * Trang gắn `key` theo mã và danh mục, nên đổi một trong hai là thẻ làm lại từ đầu.
 * Yêu cầu đang chạy bị hủy khi thẻ rời màn hình, khi đổi lệnh hoặc số lượng; phản hồi đã hủy không được hiện.
 */
export function WhatIfCard({
  assetId,
  portfolioId,
  csrfToken,
}: {
  assetId: string;
  portfolioId: string | null;
  csrfToken: string | null;
}) {
  const [side, setSide] = useState<"buy" | "sell">("buy");
  const [quantity, setQuantity] = useState("100");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<WhatIfResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const controllerRef = useRef<AbortController | null>(null);

  // Rời màn hình hoặc đổi ngữ cảnh (thẻ được remount) thì hủy yêu cầu đang chạy.
  useEffect(() => () => controllerRef.current?.abort(), []);

  const clear = () => {
    controllerRef.current?.abort();
    controllerRef.current = null;
    setBusy(false);
    setResult(null);
    setError(null);
  };

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (portfolioId === null || csrfToken === null || busy) return;
    const controller = new AbortController();
    controllerRef.current = controller;
    setBusy(true);
    setResult(null);
    setError(null);
    try {
      const body = { asset_id: assetId, side, quantity: quantity.trim(), price: null };
      const next = await previewWhatIf(portfolioId, body, csrfToken, controller.signal);
      if (!controller.signal.aborted) setResult(next);
    } catch (reason) {
      if (!controller.signal.aborted) setError(errorText(reason));
    } finally {
      if (controllerRef.current === controller) {
        controllerRef.current = null;
        setBusy(false);
      }
    }
  }

  return (
    <section className="mk-card mk-whatif" aria-labelledby="mk-whatif-title">
      <h2 id="mk-whatif-title" className="mk-card-title">Thử trước khi mua</h2>
      {portfolioId === null ? (
        <p className="v2-muted">Chọn một danh mục để thử.</p>
      ) : (
        <form className="mk-whatif-form" onSubmit={(event) => { void submit(event); }}>
          <label className="v2-field">
            <span className="v2-label">Lệnh</span>
            <select
              className="v2-select"
              value={side}
              disabled={busy}
              onChange={(event) => { setSide(event.currentTarget.value as "buy" | "sell"); clear(); }}
            >
              <option value="buy">Mua</option>
              <option value="sell">Bán</option>
            </select>
          </label>
          <label className="v2-field">
            <span className="v2-label">Số lượng</span>
            <input
              className="v2-input"
              inputMode="decimal"
              required
              value={quantity}
              disabled={busy}
              aria-invalid={error !== null}
              onChange={(event) => { setQuantity(event.currentTarget.value); clear(); }}
            />
          </label>
          <button type="submit" className="v2-button" disabled={busy || csrfToken === null}>Xem thử</button>
        </form>
      )}
      {error !== null ? <p className="v2-notice v2-notice-err" role="alert">{error}</p> : null}
      {result !== null ? (
        <>
          <table className="mk-whatif-table">
            <thead>
              <tr>
                <th scope="col">Chỉ số</th>
                <th scope="col">Hiện tại</th>
                <th scope="col">Sau lệnh</th>
              </tr>
            </thead>
            <tbody>
              {whatIfRows(result).map((row) => (
                <tr key={row.label}>
                  <th scope="row">{row.label}</th>
                  <td>{row.before}</td>
                  <td>{row.after}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="v2-muted mk-legend">
            Giá {formatPrice(result.price_used)} {result.price_currency} · phí ước tính {formatPrice(result.estimated_fee)} {result.currency}. Không ghi vào sổ.
          </p>
        </>
      ) : null}
    </section>
  );
}
