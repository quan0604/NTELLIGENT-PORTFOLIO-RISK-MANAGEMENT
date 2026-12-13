import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { messageWithRequestId } from "../../api/client";
import { previewWhatIf, type WhatIfResult } from "../../api/market";
import { getAssets } from "../../api/resources";
import type { Asset } from "../../api/types";
import { whatIfPriceLine, whatIfRows } from "../../v2/market/what-if-model";
import { Icon } from "../design/icons";
import { Drawer } from "../shell/Drawer";
import { parseViInputNumber } from "./portfolio-model";

export interface WhatIfDrawerProps {
  open: boolean;
  portfolioId: string | null;
  csrfToken: string | null;
  defaultSymbol?: string;
  onClose: () => void;
}

export function WhatIfDrawer({
  open,
  portfolioId,
  csrfToken,
  defaultSymbol,
  onClose,
}: WhatIfDrawerProps) {
  const [assets, setAssets] = useState<Asset[]>([]);
  const [selectedSymbol, setSelectedSymbol] = useState(defaultSymbol ?? "");
  const [side, setSide] = useState<"buy" | "sell">("buy");
  const [qtyText, setQtyText] = useState("1.000");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<WhatIfResult | null>(null);

  const firstFieldRef = useRef<HTMLSelectElement>(null);
  const activePortfolioRef = useRef<string | null>(portfolioId);
  const activeSymbolRef = useRef<string>(selectedSymbol);
  const seqRef = useRef(0);
  const previewControllerRef = useRef<AbortController | null>(null);

  activePortfolioRef.current = portfolioId;
  activeSymbolRef.current = selectedSymbol;

  useEffect(() => {
    if (defaultSymbol) setSelectedSymbol(defaultSymbol);
  }, [defaultSymbol]);

  useEffect(() => {
    setResult(null);
    setError(null);
    previewControllerRef.current?.abort();
  }, [portfolioId, selectedSymbol]);

  useEffect(() => {
    if (!open) {
      previewControllerRef.current?.abort();
      return;
    }
    const timer = window.setTimeout(() => firstFieldRef.current?.focus(), 60);
    const controller = new AbortController();
    getAssets("", controller.signal)
      .then((res) => {
        if (controller.signal.aborted) return;
        setAssets(res.items);
        if (!activeSymbolRef.current && res.items.length > 0) {
          setSelectedSymbol(defaultSymbol || res.items[0].symbol);
        }
      })
      .catch(() => {});
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [open, defaultSymbol]);

  const activeAsset = useMemo(
    () =>
      assets.find(
        (item) => item.symbol.toLocaleUpperCase("en-US") === selectedSymbol.toLocaleUpperCase("en-US"),
      ) ?? assets[0] ?? null,
    [assets, selectedSymbol],
  );

  const runPreview = useCallback(async () => {
    if (!portfolioId || !csrfToken || !activeAsset?.id) return;
    const qty = parseViInputNumber(qtyText);
    if (qty === null || qty <= 0) {
      setError("Nhập số lượng lớn hơn 0.");
      return;
    }

    previewControllerRef.current?.abort();
    const controller = new AbortController();
    previewControllerRef.current = controller;

    const seq = ++seqRef.current;
    const reqPortfolio = portfolioId;
    const reqSymbol = activeAsset.symbol;

    setLoading(true);
    setError(null);
    try {
      const response = await previewWhatIf(
        portfolioId,
        {
          asset_id: activeAsset.id,
          side,
          quantity: String(qty),
          price: null,
        },
        csrfToken,
        controller.signal,
      );
      if (
        controller.signal.aborted
        || seqRef.current !== seq
        || activePortfolioRef.current !== reqPortfolio
        || (activeSymbolRef.current && activeSymbolRef.current.toLocaleUpperCase("en-US") !== reqSymbol.toLocaleUpperCase("en-US"))
      ) {
        return;
      }
      setResult(response);
      setLoading(false);
    } catch (err) {
      if (
        controller.signal.aborted
        || seqRef.current !== seq
        || activePortfolioRef.current !== reqPortfolio
      ) {
        return;
      }
      setError(messageWithRequestId(err, "Không tính được thử trước khi mua."));
      setLoading(false);
    }
  }, [portfolioId, csrfToken, activeAsset, qtyText, side]);

  useEffect(() => {
    if (!open || !activeAsset?.id || !portfolioId || !csrfToken) return;
    if (result !== null || loading || error !== null) return;
    void runPreview();
  }, [open, activeAsset?.id, portfolioId, csrfToken, result, loading, error, runPreview]);

  const rows = result ? whatIfRows(result) : [];
  const priceLine = result ? whatIfPriceLine(result) : null;
  const displaySymbol = activeAsset?.symbol || selectedSymbol || "MSA";

  return (
    <Drawer
      open={open}
      title="Thử trước khi mua"
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn ghost" onClick={onClose}>
            Hủy
          </button>
          <button
            type="button"
            className="btn primary"
            disabled={loading || !activeAsset?.id}
            onClick={() => { void runPreview(); }}
          >
            {loading ? "Đang tính..." : "Xem thử lại"}
          </button>
        </>
      }
    >
      <p className="mut" style={{ margin: 0 }}>
        Xem danh mục thay đổi thế nào nếu đặt lệnh này. Không ghi vào sổ giao dịch.
      </p>

      {assets.length > 1 ? (
        <div className="field">
          <label htmlFor="w0">Mã</label>
          <select
            className="input"
            id="w0"
            value={displaySymbol}
            onChange={(e) => setSelectedSymbol(e.target.value)}
          >
            {assets.map((item) => (
              <option key={`${item.symbol}-${item.exchange}`} value={item.symbol}>
                {item.symbol}
              </option>
            ))}
          </select>
        </div>
      ) : null}

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
        <div className="field">
          <label htmlFor="w1">Lệnh</label>
          <select
            ref={firstFieldRef}
            className="input"
            id="w1"
            value={side}
            onChange={(e) => setSide(e.target.value as "buy" | "sell")}
          >
            <option value="buy">Mua</option>
            <option value="sell">Bán</option>
          </select>
        </div>
        <div className="field">
          <label htmlFor="w2">Số lượng {displaySymbol}</label>
          <input
            className="input num"
            id="w2"
            value={qtyText}
            onChange={(e) => setQtyText(e.target.value)}
          />
        </div>
      </div>

      {priceLine ? (
        <div className="card" style={{ padding: "10px 12px", display: "flex", flexDirection: "column", gap: 4, fontSize: 12.5 }}>
          <div style={{ display: "flex" }}>
            <span className="mut">Giá ước tính</span>
            <span className="num" style={{ marginLeft: "auto" }}>{priceLine.price}</span>
          </div>
          <div style={{ display: "flex" }}>
            <span className="mut">Phí ước tính</span>
            <span className="num" style={{ marginLeft: "auto" }}>{priceLine.fee}</span>
          </div>
        </div>
      ) : null}

      {error ? (
        <p className="err-text" role="alert" style={{ margin: 0 }}>
          <Icon name="alert" size={14} /> {error}
        </p>
      ) : null}

      <table className="tbl">
        <thead>
          <tr>
            <th>Chỉ số</th>
            <th className="r">Hiện tại</th>
            <th className="r">Sau lệnh</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={row.label}>
              <td>{row.label}</td>
              <td className="r num">{row.before}</td>
              <td
                className="r num"
                style={index === 0 ? { color: "var(--warn)" } : undefined}
              >
                {row.after}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Drawer>
  );
}
