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
