import { useEffect, useMemo, useRef, useState } from "react";
import { messageWithRequestId } from "../../api/client";
import {
  createPriceAlert,
  normalizeTargetPrice,
  type InstrumentRow,
  type PriceAlert,
} from "../../api/workspace";
import type { QuoteEvent } from "../../v2/workspace/live-model";
import { nf } from "../design/format";
import { Icon } from "../design/icons";
import { Drawer } from "../shell/Drawer";
import { submitAlertWithSessionGuard } from "../chart/alert-model";
import type { ProfileSettings } from "./profile-api";

export interface AlertDrawerProps {
  open: boolean;
  symbol?: string;
  price?: number | string | null;
  instruments: InstrumentRow[];
  liveQuotes?: Record<number, QuoteEvent>;
  profileSettings?: ProfileSettings | null;
  userEmail?: string | null;
  csrfToken: string | null;
  onNavigateHoSo?: () => void;
  onClose: () => void;
  onCreated: (alert: PriceAlert) => void;
}

export function AlertDrawer({
  open,
  symbol,
  price,
  instruments,
  liveQuotes,
  profileSettings,
  userEmail,
  csrfToken,
  onNavigateHoSo,
  onClose,
  onCreated,
}: AlertDrawerProps) {
  const [selectedSymbol, setSelectedSymbol] = useState(symbol ?? "");
  const [priceText, setPriceText] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const firstFieldRef = useRef<HTMLSelectElement>(null);
  const wasOpenRef = useRef(false);
  const mountedRef = useRef(true);
  const requestTokenRef = useRef(0);
  const csrfTokenRef = useRef(csrfToken);
  csrfTokenRef.current = csrfToken;

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      requestTokenRef.current += 1;
    };
  }, []);

  useEffect(() => {
    requestTokenRef.current += 1;
    setSubmitting(false);
  }, [csrfToken]);

  const activeInstrument = useMemo(() => {
    const target = selectedSymbol.trim().toLocaleUpperCase("en-US");
    return (
      instruments.find((item) => item.symbol.toLocaleUpperCase("en-US") === target)
      ?? instruments[0]
      ?? null
    );
  }, [instruments, selectedSymbol]);

  const suggestedPriceFor = (sym: string): string => {
    const inst =
      instruments.find((item) => item.symbol.toLocaleUpperCase("en-US") === sym.toLocaleUpperCase("en-US"))
      ?? instruments[0];
    const quotePrice = inst ? liveQuotes?.[inst.id]?.price : undefined;
    const raw = quotePrice ?? inst?.last;
    const lastNum = raw != null ? Number(raw) : NaN;
    if (Number.isFinite(lastNum) && lastNum > 0) {
      return (lastNum * 1.004).toFixed(inst?.price_decimals ?? 2);
    }
    return "";
  };

  useEffect(() => {
    if (!open) {
      wasOpenRef.current = false;
      requestTokenRef.current += 1;
      setSubmitting(false);
      return;
    }
    if (wasOpenRef.current) return;
    wasOpenRef.current = true;

    setError(null);
    const nextSym = symbol || instruments[0]?.symbol || "";
    setSelectedSymbol(nextSym);
    if (price !== undefined && price !== null && String(price).trim() !== "") {
      setPriceText(String(price));
    } else {
      setPriceText(suggestedPriceFor(nextSym));
    }
    const timer = window.setTimeout(() => firstFieldRef.current?.focus(), 60);
    return () => window.clearTimeout(timer);
    // Chỉ khởi tạo khi vừa mở ngăn kéo; tick SSE không được ghi đè giá người dùng đang nhập.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, symbol, price]);

  const currentPriceLabel = useMemo(() => {
    const quoteRaw = activeInstrument ? liveQuotes?.[activeInstrument.id]?.price : undefined;
    const raw = quoteRaw ?? activeInstrument?.last;
    const lastNum = raw != null ? Number(raw) : NaN;
    if (!Number.isFinite(lastNum)) return "Chưa có giá hiện tại";
    return `Giá hiện tại ${nf(lastNum, activeInstrument?.price_decimals ?? 2)}`;
  }, [activeInstrument, liveQuotes]);

  const handleSymbolChange = (nextSym: string) => {
    setSelectedSymbol(nextSym);
    setPriceText(suggestedPriceFor(nextSym));
  };

  const handleSubmit = async () => {
    if (submitting || !csrfToken || !activeInstrument) return;
    setError(null);

    const normalized = normalizeTargetPrice(priceText.replace(",", "."));
    if (!normalized) {
      setError("Mức giá phải là số dương, tối đa 8 chữ số thập phân.");
      return;
    }

    setSubmitting(true);
    await submitAlertWithSessionGuard({
      run: () => createPriceAlert(activeInstrument.id, normalized, csrfToken),
      captureToken: () => ({ token: requestTokenRef.current, csrf: csrfToken }),
      isTokenCurrent: (captured) =>
        mountedRef.current
        && requestTokenRef.current === captured.token
        && csrfTokenRef.current === captured.csrf,
      onSuccess: (created) => {
        onCreated(created);
        onClose();
      },
      onError: (err) => {
        setError(messageWithRequestId(err, "Không tạo được cảnh báo giá."));
      },
      onFinally: () => {
        setSubmitting(false);
      },
    });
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
          onChange={(e) => handleSymbolChange(e.target.value)}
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

      <div className="card" style={{ padding: "10px 12px", display: "flex", flexDirection: "column", gap: 6 }}>
        <div style={{ fontSize: 12.5, fontWeight: 500, color: "var(--tx2)" }}>Kênh nhận thông báo</div>
        <p className="mut" style={{ margin: 0, fontSize: 12.5 }}>
          Email ({userEmail || "tài khoản"}) và thông báo trong ứng dụng áp dụng theo tùy chọn tài khoản trong Hồ sơ.
        </p>
        {profileSettings ? (
          <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
            <span className={`chip ${profileSettings.notify_email ? "up" : ""}`}>
              Email: {profileSettings.notify_email ? "Đang bật" : "Đang tắt"}
            </span>
            <span className={`chip ${profileSettings.notify_in_app ? "up" : ""}`}>
              Trong ứng dụng: {profileSettings.notify_in_app ? "Đang bật" : "Đang tắt"}
            </span>
          </div>
        ) : null}
        <div>
          <a
            href="#/ho-so"
            style={{ fontSize: 12.5, color: "var(--acc)" }}
            onClick={(e) => {
              e.preventDefault();
              onClose();
              onNavigateHoSo?.();
            }}
          >
            Cài đặt thông báo
          </a>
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
