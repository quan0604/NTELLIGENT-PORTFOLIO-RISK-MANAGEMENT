import { useEffect, useMemo, useRef, useState } from "react";
import { messageWithRequestId } from "../../api/client";
import {
  createPriceAlert,
  normalizeTargetPrice,
  type InstrumentRow,
  type PriceAlert,
} from "../../api/workspace";
import { nf } from "../design/format";
import { Icon } from "../design/icons";
import { Drawer } from "../shell/Drawer";

export interface AlertDrawerProps {
  open: boolean;
  symbol?: string;
  price?: number | string | null;
  instruments: InstrumentRow[];
  userEmail?: string | null;
  csrfToken: string | null;
  onClose: () => void;
  onCreated: (alert: PriceAlert) => void;
}

export function AlertDrawer({
  open,
  symbol,
  price,
  instruments,
  userEmail,
  csrfToken,
  onClose,
  onCreated,
}: AlertDrawerProps) {
  const [selectedSymbol, setSelectedSymbol] = useState(symbol ?? "");
  const [priceText, setPriceText] = useState("");
  const [sendEmail, setSendEmail] = useState(true);
  const [sendInApp, setSendInApp] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const firstFieldRef = useRef<HTMLSelectElement>(null);

  const activeInstrument = useMemo(() => {
    const target = selectedSymbol.trim().toLocaleUpperCase("en-US");
    return (
      instruments.find((item) => item.symbol.toLocaleUpperCase("en-US") === target)
      ?? instruments[0]
      ?? null
    );
  }, [instruments, selectedSymbol]);

  useEffect(() => {
    if (!open) return;
    setError(null);
    const nextSym = symbol || instruments[0]?.symbol || "";
    setSelectedSymbol(nextSym);
    if (price !== undefined && price !== null && String(price).trim() !== "") {
      setPriceText(String(price));
    } else {
      const inst =
        instruments.find((item) => item.symbol.toLocaleUpperCase("en-US") === nextSym.toLocaleUpperCase("en-US"))
        ?? instruments[0];
      const lastNum = inst?.last != null ? Number(inst.last) : NaN;
      if (Number.isFinite(lastNum) && lastNum > 0) {
        setPriceText((lastNum * 1.004).toFixed(inst.price_decimals ?? 2));
      } else {
        setPriceText("");
      }
    }
    const timer = window.setTimeout(() => firstFieldRef.current?.focus(), 60);
    return () => window.clearTimeout(timer);
  }, [open, symbol, price, instruments]);

  const currentPriceLabel = useMemo(() => {
    const lastNum = activeInstrument?.last != null ? Number(activeInstrument.last) : NaN;
    if (!Number.isFinite(lastNum)) return "Chưa có giá hiện tại";
    return `Giá hiện tại ${nf(lastNum, activeInstrument?.price_decimals ?? 2)}`;
  }, [activeInstrument]);

  const handleSubmit = async () => {
    if (submitting || !csrfToken || !activeInstrument) return;
    setError(null);

    const normalized = normalizeTargetPrice(priceText.replace(",", "."));
    if (!normalized) {
      setError("Mức giá phải là số dương, tối đa 8 chữ số thập phân.");
      return;
    }

    setSubmitting(true);
    try {
      const created = await createPriceAlert(activeInstrument.id, normalized, csrfToken);
      onCreated(created);
      onClose();
    } catch (err) {
      setError(messageWithRequestId(err, "Không tạo được cảnh báo giá."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Drawer
      open={open}
      title="Tạo cảnh báo giá"
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn ghost" onClick={onClose}>
            Hủy
          </button>
          <button
            type="button"
            className="btn primary"
            disabled={submitting || !activeInstrument}
            onClick={() => { void handleSubmit(); }}
          >
            {submitting ? "Đang tạo..." : "Tạo cảnh báo"}
          </button>
        </>
      }
    >
      <div className="field">
        <label htmlFor="a1">Mã</label>
        <select
          ref={firstFieldRef}
          className="input"
          id="a1"
          value={activeInstrument?.symbol ?? selectedSymbol}
          onChange={(e) => setSelectedSymbol(e.target.value)}
        >
          {instruments.map((inst) => (
            <option key={`${inst.id}-${inst.symbol}`} value={inst.symbol}>
              {inst.symbol}
            </option>
          ))}
        </select>
      </div>

      <div className="field">
        <label htmlFor="a2">Mức giá</label>
        <input
          className="input num"
          id="a2"
          value={priceText}
          onChange={(e) => setPriceText(e.target.value)}
        />
        <span className="hint">{currentPriceLabel}. Hướng cắt lên hoặc xuống được tự suy ra.</span>
      </div>

      <fieldset style={{ border: 0, padding: 0, margin: 0, display: "flex", flexDirection: "column", gap: 8 }}>
        <legend className="field" style={{ fontSize: 12.5, color: "var(--tx2)", fontWeight: 500, marginBottom: 6 }}>
          Gửi thông báo qua
        </legend>
        <label style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <input
            type="checkbox"
            checked={sendEmail}
            onChange={(e) => setSendEmail(e.target.checked)}
            style={{ accentColor: "var(--acc)" }}
          />
          Email ({userEmail || "tài khoản"})
        </label>
        <label style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <input
            type="checkbox"
            checked={sendInApp}
            onChange={(e) => setSendInApp(e.target.checked)}
            style={{ accentColor: "var(--acc)" }}
          />
          Thông báo trong ứng dụng
        </label>
      </fieldset>

      {error ? (
        <p className="err-text" role="alert" style={{ margin: 0 }}>
          <Icon name="alert" size={14} /> {error}
        </p>
      ) : null}
    </Drawer>
  );
}
