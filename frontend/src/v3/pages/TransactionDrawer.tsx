import { useEffect, useMemo, useRef, useState } from "react";
import { ApiError, messageWithRequestId } from "../../api/client";
import { createTransaction, getAssets, getFeeSchedules } from "../../api/resources";
import type { Asset, Currency, FeeSchedule, Transaction, TransactionInput } from "../../api/types";
import { exchangeMicOf, selectFeeSchedule } from "../../v2/transactions/markets";
import { nf } from "../design/format";
import { Icon } from "../design/icons";
import { Drawer } from "../shell/Drawer";
import {
  formatIsoToDdMmYyyy,
  orderPreview,
  parseDdMmYyyyToIso,
  parseQuantityInput,
  parseViInputNumber,
} from "./portfolio-model";

type DrawerTxKind = "buy" | "sell" | "deposit" | "withdrawal" | "dividend";

export function shouldShowSymbolField(kind: DrawerTxKind): boolean {
  return kind === "buy" || kind === "sell";
}

export interface BuildTransactionPayloadArgs {
  kind: DrawerTxKind;
  isoDate: string;
  portfolioCurrency: Currency;
  parsedPrice: number;
  trimmedSymbol: string;
  matchedAssetId: string | null;
  qtyText: string;
  feeString: string;
}

export function buildTransactionPayload({
  kind,
  isoDate,
  portfolioCurrency,
  parsedPrice,
  trimmedSymbol,
  matchedAssetId,
  qtyText,
  feeString,
}: BuildTransactionPayloadArgs): TransactionInput {
  if (kind === "buy" || kind === "sell") {
    if (matchedAssetId) {
      return {
        type: kind,
        trade_date: isoDate,
        asset_id: matchedAssetId,
        quantity: qtyText,
        price: String(parsedPrice),
        fee: feeString,
      };
    }
    return {
      type: kind,
      trade_date: isoDate,
      symbol: trimmedSymbol,
      quantity: qtyText,
      price: String(parsedPrice),
      fee: feeString,
    };
  }
  return {
    type: kind,
    trade_date: isoDate,
    amount: String(parsedPrice),
    currency: portfolioCurrency,
  };
}

export function formatTransactionError(err: unknown): string {
  if (err instanceof ApiError) {
    const detailMsg = err.details.find((d) => d.message?.trim())?.message?.trim();
    if (detailMsg) {
      return err.requestId ? `${detailMsg} (Mã yêu cầu: ${err.requestId})` : detailMsg;
    }
  }
  return messageWithRequestId(err, "Không lưu được giao dịch. Vui lòng thử lại.");
}

function todayDdMmYyyy(): string {
  const now = new Date();
  const dd = String(now.getDate()).padStart(2, "0");
  const mm = String(now.getMonth() + 1).padStart(2, "0");
  return `${dd}/${mm}/${now.getFullYear()}`;
}

function newIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `v3-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

export interface TransactionDrawerProps {
  open: boolean;
  portfolioId: string | null;
  portfolioCurrency: Currency;
  cash: number;
  csrfToken: string | null;
  defaultSymbol?: string;
  onClose: () => void;
  onCreated: (portfolioId: string, tx: Transaction) => void;
}

export function TransactionDrawer({
  open,
  portfolioId,
  portfolioCurrency,
  cash,
  csrfToken,
  defaultSymbol = "FPT",
  onClose,
  onCreated,
}: TransactionDrawerProps) {
  const [kind, setKind] = useState<DrawerTxKind>("buy");
  const [symbol, setSymbol] = useState(defaultSymbol);
  const [qtyText, setQtyText] = useState("500");
  const [priceText, setPriceText] = useState(portfolioCurrency === "VND" ? "131.200" : "100.00");
  const [dateText, setDateText] = useState(todayDdMmYyyy);
  const [assets, setAssets] = useState<Asset[]>([]);
  const [schedules, setSchedules] = useState<FeeSchedule[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const idempotencyKeyRef = useRef<string | null>(null);
  const lastSignatureRef = useRef<string | null>(null);
  const firstFieldRef = useRef<HTMLSelectElement>(null);

  useEffect(() => {
    if (!open) return;
    setError(null);
    const timer = window.setTimeout(() => firstFieldRef.current?.focus(), 60);
    const controller = new AbortController();
    Promise.all([
      getAssets("", controller.signal).catch(() => ({ items: [] as Asset[] })),
      getFeeSchedules(undefined, controller.signal).catch(() => ({ items: [] as FeeSchedule[] })),
    ]).then(([assetRes, feeRes]) => {
      if (controller.signal.aborted) return;
      setAssets(assetRes.items);
      setSchedules(feeRes.items);
    });
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [open]);

  const trimmedSymbol = symbol.trim().toLocaleUpperCase("en-US");
  const matchedAsset = useMemo(
    () => assets.find((item) => item.symbol.toLocaleUpperCase("en-US") === trimmedSymbol) ?? null,
    [assets, trimmedSymbol],
  );
  const orderCurrency: Currency =
    kind === "buy" || kind === "sell"
      ? (matchedAsset?.currency ?? portfolioCurrency)
      : portfolioCurrency;

  const tradeDateIso = parseDdMmYyyyToIso(dateText) ?? new Date().toISOString().slice(0, 10);
  const activeSchedule = useMemo(() => {
    if (!matchedAsset) return schedules[0] ?? null;
    return selectFeeSchedule(schedules, exchangeMicOf(matchedAsset.exchange), tradeDateIso);
  }, [matchedAsset, schedules, tradeDateIso]);

  const feeRate = useMemo(() => {
    if (kind !== "buy" && kind !== "sell") return 0;
    if (!activeSchedule) return 0;
    const raw = kind === "buy" ? activeSchedule.buy_fee_rate : activeSchedule.sell_fee_rate;
    const parsed = Number(raw);
    return Number.isFinite(parsed) && parsed >= 0 ? parsed : 0;
  }, [kind, activeSchedule]);

  const qtyResult = useMemo(() => parseQuantityInput(qtyText), [qtyText]);
  const parsedQty = "value" in qtyResult ? qtyResult.value : 0;
  const parsedPrice = parseViInputNumber(priceText) ?? 0;

  const preview = useMemo(() => {
    if (kind === "buy" || kind === "sell") {
      const basePreview = orderPreview(parsedQty, parsedPrice, feeRate, cash, kind);
      const minFee = activeSchedule ? Number(activeSchedule.min_fee || "0") : 0;
      const effectiveFee =
        basePreview.gross > 0 && Number.isFinite(minFee) && minFee > basePreview.fee
          ? minFee
          : basePreview.fee;
      const cashAfter =
        orderCurrency === portfolioCurrency
          ? (kind === "buy" ? cash - basePreview.gross - effectiveFee : cash + basePreview.gross - effectiveFee)
          : cash;
      return { gross: basePreview.gross, fee: effectiveFee, cashAfter };
    }
    const amt = parsedPrice;
    const cashAfter = kind === "withdrawal" ? cash - amt : cash + amt;
    return { gross: amt, fee: 0, cashAfter };
  }, [kind, parsedQty, parsedPrice, feeRate, cash, activeSchedule, orderCurrency, portfolioCurrency]);

  const isEquityTrade = kind === "buy" || kind === "sell";
  const decimals = orderCurrency === "VND" ? 0 : 2;
  const cashDecimals = portfolioCurrency === "VND" ? 0 : 2;

  const currentSignature = JSON.stringify({
    portfolioId,
    kind,
    trimmedSymbol,
    qtyText: qtyText.trim(),
    priceText: priceText.trim(),
    dateText: dateText.trim(),
  });

  if (lastSignatureRef.current !== currentSignature) {
    lastSignatureRef.current = currentSignature;
    idempotencyKeyRef.current = null;
  }

  const handleSubmit = async () => {
    if (submitting || !portfolioId || !csrfToken) return;
    setError(null);

    const isoDate = parseDdMmYyyyToIso(dateText);
    if (!isoDate) {
      setError("Ngày giao dịch không hợp lệ (dùng dd/mm/yyyy).");
      return;
    }

    let payload: TransactionInput;
    if (kind === "buy" || kind === "sell") {
      if (!trimmedSymbol) {
        setError("Nhập mã chứng khoán.");
        return;
      }
      if ("error" in qtyResult) {
        setError(qtyResult.error);
        return;
      }
      if (!Number.isFinite(parsedPrice) || parsedPrice <= 0) {
        setError("Giá phải lớn hơn 0.");
        return;
      }
      const feeString = preview.fee > 0 ? preview.fee.toFixed(decimals) : "0";
      payload = buildTransactionPayload({
        kind,
        isoDate,
        portfolioCurrency,
        parsedPrice,
        trimmedSymbol,
        matchedAssetId: matchedAsset?.id ?? null,
        qtyText: qtyResult.text,
        feeString,
      });
    } else {
      if (!Number.isFinite(parsedPrice) || parsedPrice <= 0) {
        setError("Số tiền phải lớn hơn 0.");
        return;
      }
      payload = buildTransactionPayload({
        kind,
        isoDate,
        portfolioCurrency,
        parsedPrice,
        trimmedSymbol,
        matchedAssetId: null,
        qtyText: "",
        feeString: "0",
      });
    }

    const key = idempotencyKeyRef.current ?? newIdempotencyKey();
    idempotencyKeyRef.current = key;

    setSubmitting(true);
    try {
      const { transaction } = await createTransaction(portfolioId, payload, csrfToken, key);
      idempotencyKeyRef.current = null;
      onCreated(portfolioId, transaction);
      onClose();
    } catch (err) {
      if (err instanceof ApiError && err.status === 409 && err.code === "insufficient_cash") {
        idempotencyKeyRef.current = null;
        setError("Không đủ tiền mặt cho lệnh này.");
      } else {
        setError(formatTransactionError(err));
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Drawer
      open={open}
      title="Thêm giao dịch"
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn ghost" onClick={onClose}>
            Hủy
          </button>
          <button
            type="button"
            className="btn primary"
            disabled={submitting || !portfolioId}
            onClick={() => { void handleSubmit(); }}
          >
            {submitting ? "Đang lưu..." : "Lưu giao dịch"}
          </button>
        </>
      }
    >
      <div className="field">
        <label htmlFor="f1">Loại</label>
        <select
          ref={firstFieldRef}
          className="input"
          id="f1"
          value={kind}
          onChange={(e) => setKind(e.target.value as DrawerTxKind)}
        >
          <option value="buy">Mua</option>
          <option value="sell">Bán</option>
          <option value="deposit">Nạp tiền</option>
          <option value="withdrawal">Rút tiền</option>
          <option value="dividend">Cổ tức</option>
        </select>
      </div>

      {shouldShowSymbolField(kind) ? (
        <div className="field">
          <label htmlFor="f2">Mã</label>
          <input
            className="input"
            id="f2"
            list="v3-asset-symbols"
            value={symbol}
            onChange={(e) => setSymbol(e.target.value)}
          />
          <datalist id="v3-asset-symbols">
            {assets.map((item) => (
              <option key={`${item.symbol}-${item.exchange}`} value={item.symbol} />
            ))}
          </datalist>
        </div>
      ) : null}

      {isEquityTrade ? (
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
          <div className="field">
            <label htmlFor="f3">Số lượng</label>
            <input
              className="input num"
              id="f3"
              inputMode="numeric"
              value={qtyText}
              onChange={(e) => setQtyText(e.target.value)}
            />
            <span className="hint">
              {matchedAsset?.lot_size ? `Bội số ${matchedAsset.lot_size}` : "Bội số 100"}
            </span>
          </div>
          <div className="field">
            <label htmlFor="f4">Giá ({orderCurrency})</label>
            <input
              className="input num"
              id="f4"
              value={priceText}
              onChange={(e) => setPriceText(e.target.value)}
            />
          </div>
        </div>
      ) : (
        <div className="field">
          <label htmlFor="f4">Số tiền ({portfolioCurrency})</label>
          <input
            className="input num"
            id="f4"
            value={priceText}
            onChange={(e) => setPriceText(e.target.value)}
          />
        </div>
      )}

      <div className="field">
        <label htmlFor="f5">Ngày giao dịch</label>
        <input
          className="input num"
          id="f5"
          value={dateText}
          onChange={(e) => setDateText(e.target.value)}
          onBlur={() => {
            const iso = parseDdMmYyyyToIso(dateText);
            if (iso && dateText.includes("-")) setDateText(formatIsoToDdMmYyyy(iso));
          }}
        />
        <span className="hint">Định dạng ngày/tháng/năm</span>
      </div>

      <div className="card" style={{ padding: "12px 14px", display: "flex", flexDirection: "column", gap: 6, fontSize: 13 }}>
        <div style={{ display: "flex" }}>
          <span className="mut">Giá trị lệnh</span>
          <span className="num" style={{ marginLeft: "auto" }}>
            {nf(preview.gross, decimals)}
          </span>
        </div>
        {isEquityTrade ? (
          <div style={{ display: "flex" }}>
            <span className="mut">
              Phí ước tính ({nf(feeRate * 100, 2)}%)
            </span>
            <span className="num" style={{ marginLeft: "auto" }}>
              {nf(preview.fee, decimals)}
            </span>
          </div>
        ) : null}
        <div style={{ display: "flex" }}>
          <b>Tiền mặt sau lệnh</b>
          <b className="num" style={{ marginLeft: "auto" }}>
            {nf(preview.cashAfter, cashDecimals)}
          </b>
        </div>
      </div>

      {error ? (
        <p className="err-text" role="alert" style={{ margin: 0 }}>
          <Icon name="alert" size={14} /> {error}
        </p>
      ) : null}
    </Drawer>
  );
}
