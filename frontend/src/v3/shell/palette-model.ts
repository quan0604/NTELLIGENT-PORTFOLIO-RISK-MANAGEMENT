import type { InstrumentRow } from "../../api/workspace";
import type { RouteId } from "../router";

export type PaletteTab = "all" | "crypto" | "commodity" | "forex" | "index" | "stock" | "etf" | "page";
export type PaletteRole = "user" | "admin" | null;

export type PaletteItem =
  | { type: "instrument"; key: string; label: string; subtitle: string; instrument: InstrumentRow }
  | { type: "page"; key: string; label: string; route: RouteId; subtitle?: string }
  | { type: "action"; key: string; label: string; action: "assistant" | "script"; subtitle?: string };

export const PALETTE_TABS: readonly { id: PaletteTab; label: string }[] = [
  { id: "all", label: "Tất cả" }, { id: "crypto", label: "Crypto" }, { id: "commodity", label: "Hàng hóa" },
  { id: "forex", label: "Forex" }, { id: "index", label: "Chỉ số" }, { id: "stock", label: "Cổ phiếu" },
  { id: "etf", label: "ETF" }, { id: "page", label: "Màn hình" },
];

const pages: readonly { route: RouteId; label: string; subtitle?: string }[] = [
  { route: "tong-quan", label: "Tổng quan" }, { route: "bieu-do", label: "Bàn biểu đồ" },
  { route: "phan-tich", label: "Phân tích mã" }, { route: "danh-muc", label: "Danh mục" },
  { route: "giao-dich", label: "Giao dịch" }, { route: "rui-ro", label: "Rủi ro" },
  { route: "canh-bao", label: "Cảnh báo" }, { route: "bao-cao", label: "Báo cáo" },
  { route: "ho-so", label: "Hồ sơ và cài đặt" }, { route: "nhom-giay", label: "Nhóm giấy", subtitle: "Màn hình kế thừa" },
  { route: "lenh-giay", label: "Lệnh giấy", subtitle: "Màn hình kế thừa" }, { route: "bo-loc", label: "Bộ lọc", subtitle: "Màn hình kế thừa" },
  { route: "nhap-sao-ke", label: "Nhập sao kê", subtitle: "Màn hình kế thừa" },
  { route: "so-sanh-chi-so", label: "So sánh chỉ số", subtitle: "Màn hình kế thừa" },
  { route: "quan-tri", label: "Quản trị", subtitle: "Màn hình kế thừa" },
];

const actions: readonly Extract<PaletteItem, { type: "action" }>[] = [
  { type: "action", key: "action:assistant", label: "Hỏi trợ lý AI", action: "assistant" },
  { type: "action", key: "action:script", label: "Mở trình soạn script", action: "script" },
];

function normalizedKind(kind: string): PaletteTab | null {
  const value = kind.toLocaleLowerCase("vi-VN");
  if (value.includes("crypto") || value.includes("coin")) return "crypto";
  if (value.includes("commodity") || value.includes("metal") || value.includes("energy")) return "commodity";
  if (value === "forex" || value === "fx" || value.includes("currency")) return "forex";
  if (value === "index" || value.includes("indice")) return "index";
  if (value === "etf") return "etf";
  if (value === "stock" || value === "equity" || value.includes("share")) return "stock";
  return null;
}

export function paletteItems({
  instruments,
  query,
  tab,
  role = "user",
}: {
  instruments: readonly InstrumentRow[];
  query: string;
  tab: PaletteTab;
  role?: PaletteRole;
}): PaletteItem[] {
  const needle = query.trim().toLocaleLowerCase("vi-VN");
  const matches = (label: string, subtitle = "") => !needle || `${label} ${subtitle ?? ""}`.toLocaleLowerCase("vi-VN").includes(needle);
  const instrumentItems: PaletteItem[] = tab === "page" ? [] : instruments
    .filter((instrument) => tab === "all" || normalizedKind(instrument.kind) === tab)
    .filter((instrument) => matches(instrument.symbol, instrument.name))
    .map((instrument) => ({ type: "instrument", key: `instrument:${instrument.id}`, label: instrument.symbol, subtitle: instrument.name, instrument }));
  const pageItems: PaletteItem[] = tab === "all" || tab === "page"
    ? pages.filter((page) => (page.route !== "quan-tri" || role === "admin") && matches(page.label, page.subtitle))
      .map((page) => ({ type: "page", key: `page:${page.route}`, ...page }))
    : [];
  const actionItems = tab === "all" || tab === "page"
    ? actions.filter((action) => matches(action.label, action.subtitle)).map((action) => ({ ...action }))
    : [];
  return [...instrumentItems, ...pageItems, ...actionItems];
}
