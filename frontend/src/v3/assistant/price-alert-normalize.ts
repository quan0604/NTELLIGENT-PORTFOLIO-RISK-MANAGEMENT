import { normalizeTargetPrice, type InstrumentRow } from "../../api/workspace";

export interface ResolvedAiTargetPrice {
  normalized: string;
  adjustedFromScale: boolean;
}

const CURRENCY_STRIP_RE = /(?:\b(?:USD|USDT|VND)\b|[$₫])/gi;
const VI_THOUSANDS_DOT_RE = /^\d{1,3}(?:\.\d{3})+$/;
const INTL_THOUSANDS_COMMA_RE = /^\d{1,3}(?:,\d{3})+$/;

export function resolveInstrumentBySymbol(
  instruments: readonly InstrumentRow[],
  rawSymbol: string,
): InstrumentRow | undefined {
  const cleaned = rawSymbol.trim().toLocaleUpperCase("en-US");
  if (!cleaned) return undefined;

  const exact = instruments.find((item) => item.symbol.toLocaleUpperCase("en-US") === cleaned);
  if (exact) return exact;

  const compact = cleaned.replace(/[\s/_-]+/g, "");
  const compactMatch = instruments.find(
    (item) => item.symbol.toLocaleUpperCase("en-US").replace(/[\s/_-]+/g, "") === compact,
  );
  if (compactMatch) return compactMatch;

  for (const suffix of ["USDT", "USD"]) {
    const candidate = `${compact}${suffix}`;
    const aliasMatch = instruments.find((item) => item.symbol.toLocaleUpperCase("en-US") === candidate);
    if (aliasMatch) return aliasMatch;
  }

  return undefined;
}

function parseLocalizedNumberString(raw: string, referencePrice: number | null): string {
  const stripped = raw.replace(CURRENCY_STRIP_RE, "").replace(/\s+/g, "").trim();
  if (!stripped) return "";

  const hasDot = stripped.includes(".");
  const hasComma = stripped.includes(",");

  if (hasDot && hasComma) {
    // Dấu xuất hiện sau là dấu thập phân: 49.200,50 -> 49200.50 ; 49,200.50 -> 49200.50
    if (stripped.lastIndexOf(",") > stripped.lastIndexOf(".")) {
      return stripped.replace(/\./g, "").replace(",", ".");
    }
    return stripped.replace(/,/g, "");
  }

  if (hasDot && VI_THOUSANDS_DOT_RE.test(stripped)) {
    const dotCount = (stripped.match(/\./g) ?? []).length;
    const withoutDots = stripped.replace(/\./g, "");
    if (dotCount >= 2) return withoutDots;
    if (referencePrice !== null && referencePrice >= 100) {
      const asDecimal = Number(stripped);
      const asThousands = Number(withoutDots);
      if (
        Number.isFinite(asDecimal)
        && Number.isFinite(asThousands)
        && Math.abs(asThousands - referencePrice) < Math.abs(asDecimal - referencePrice)
      ) {
        return withoutDots;
      }
    }
  }

  if (hasComma) {
    if (INTL_THOUSANDS_COMMA_RE.test(stripped)) {
      const commaCount = (stripped.match(/,/g) ?? []).length;
      const withoutCommas = stripped.replace(/,/g, "");
      if (commaCount >= 2) return withoutCommas;
      if (referencePrice !== null && referencePrice >= 100) {
        const asDecimal = Number(stripped.replace(",", "."));
        const asThousands = Number(withoutCommas);
        if (
          Number.isFinite(asDecimal)
          && Number.isFinite(asThousands)
          && Math.abs(asThousands - referencePrice) < Math.abs(asDecimal - referencePrice)
        ) {
          return withoutCommas;
        }
      }
    }
    return stripped.replace(",", ".");
  }

  return stripped;
}

function toFixedDecimalString(value: number): string {
  if (!Number.isFinite(value)) return "";
  return value.toFixed(8).replace(/\.?0+$/, "");
}

export function resolveAiAlertTargetPrice(
  raw: string | number,
  referencePrice?: number | null,
): ResolvedAiTargetPrice | null {
  const ref = referencePrice !== undefined && referencePrice !== null && Number.isFinite(referencePrice) && referencePrice > 0
    ? referencePrice
    : null;

  const rawString = typeof raw === "number"
    ? (Number.isFinite(raw) ? toFixedDecimalString(raw) : "")
    : String(raw ?? "");

  const prepared = parseLocalizedNumberString(rawString, ref);
  const baseNormalized = normalizeTargetPrice(prepared);
  if (!baseNormalized) return null;

  const numeric = Number(baseNormalized);
  if (
    ref !== null
    && ref >= 100
    && Number.isFinite(numeric)
    && numeric < ref * 0.05
    && numeric * 1000 >= ref * 0.5
    && numeric * 1000 <= ref * 2.0
  ) {
    const scaled = normalizeTargetPrice(toFixedDecimalString(numeric * 1000));
    if (scaled) {
      return { normalized: scaled, adjustedFromScale: true };
    }
  }

  return { normalized: baseNormalized, adjustedFromScale: false };
}


const ALERT_INTENT_RE = /(?:đặt|tạo|thêm|bật|nhắc|set|create|add)\s+(?:cảnh\s*báo|báo\s*giá|alert|price\s*alert)/iu;
const SYMBOL_TOKEN_RE = /\b(BTCUSDT|ETHUSDT|SOLUSDT|XRPUSDT|XAUUSD|EURUSD|USDJPY|GBPUSD|AUDUSD|SPX|NDX|AAPL|NVDA|TSLA|MSFT|SPY|BTC|ETH|SOL|XRP|XAU|EUR\/USD|USD\/JPY|GBP\/USD|AUD\/USD|BTC\/USDT|ETH\/USDT)\b/i;
const ABOVE_RE = /(?:vượt|trên|lên|cao\s*hơn|above|over|>=|>)/iu;
const BELOW_RE = /(?:dưới|xuống|giảm|thấp\s*hơn|cắt\s*xuống|below|under|<=|<)/iu;
const PRICE_TOKEN_RE = /(?:\$|USD\s*)?(\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{1,6})?(?!\d)|\d+(?:[.,]\d{1,6})?)\s*(?:usd|usdt|\$)?/gi;

const BASE_SYMBOL_ALIASES: Record<string, string> = {
  BTC: "BTCUSDT",
  ETH: "ETHUSDT",
  SOL: "SOLUSDT",
  XRP: "XRPUSDT",
  XAU: "XAUUSD",
};

function canonicalAlertSymbol(raw: string): string {
  const compact = raw.trim().toLocaleUpperCase("en-US").replace(/[\s/_-]+/g, "");
  if (!compact) return "";
  return BASE_SYMBOL_ALIASES[compact] ?? compact;
}

/**
 * Dự phòng nhận diện yêu cầu đặt cảnh báo giá từ câu lệnh rõ ràng của người dùng
 * khi model LLM nhỏ trả lời bằng văn bản nhưng bỏ sót `meta.suggested_action`.
 */
export function inferPriceAlertActionFromPrompt(
  prompt: string,
  fallbackSymbol?: string | null,
): {
  type: "price_alert";
  label: string;
  params: { symbol: string; target_price: number; condition?: "above" | "below" };
  confirm_required: true;
} | null {
  const text = prompt.trim();
  if (!text || !ALERT_INTENT_RE.test(text)) return null;

  const symMatch = text.match(SYMBOL_TOKEN_RE);
  const rawSym = symMatch ? symMatch[1] : (fallbackSymbol ?? "");
  const symbol = canonicalAlertSymbol(rawSym);
  if (!symbol) return null;

  // Lấy số xuất hiện sau tên mã (hoặc số cuối cùng hợp lệ trong câu) để tránh bắt nhầm số khác.
  const searchSlice = symMatch && symMatch.index !== undefined
    ? text.slice(symMatch.index + symMatch[0].length)
    : text;
  let lastPriceRaw: string | null = null;
  for (const m of searchSlice.matchAll(PRICE_TOKEN_RE)) {
    if (m[1]) lastPriceRaw = m[1];
  }
  if (!lastPriceRaw) return null;

  const resolved = resolveAiAlertTargetPrice(lastPriceRaw);
  if (!resolved) return null;
  const numericPrice = Number(resolved.normalized);
  if (!Number.isFinite(numericPrice) || numericPrice <= 0) return null;

  const condition: "above" | "below" | undefined = BELOW_RE.test(text)
    ? "below"
    : ABOVE_RE.test(text)
      ? "above"
      : undefined;

  return {
    type: "price_alert",
    label: `Đặt cảnh báo ${symbol}`,
    params: {
      symbol,
      target_price: numericPrice,
      ...(condition ? { condition } : {}),
    },
    confirm_required: true,
  };
}
