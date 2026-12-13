import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import type { InstrumentRow } from "../../api/workspace";
import { vi } from "vitest";

const modelPath = fileURLToPath(new URL("./palette-model.ts", import.meta.url));

async function loadModel() {
  expect(existsSync(modelPath), "implement the palette model").toBe(true);
  if (!existsSync(modelPath)) return null;
  return vi.importActual<typeof import("./palette-model")>("./palette-model");
}

const instruments: InstrumentRow[] = [
  {
    id: 1,
    symbol: "BTCUSDT",
    name: "Bitcoin / Tether",
    kind: "crypto",
    source: "binance_spot",
    quote_currency: "USDT",
    price_decimals: 2,
    sort_order: 1,
    asset_id: 1,
    is_live: true,
    last: "65000.00",
    day_change_pct: "1.25",
    flagged: false,
  },
  {
    id: 2,
    symbol: "NVDA",
    name: "NVIDIA Corporation",
    kind: "stock",
    source: "simulated",
    quote_currency: "USD",
    price_decimals: 2,
    sort_order: 2,
    asset_id: 2,
    is_live: false,
    last: "145.00",
    day_change_pct: "-0.50",
    flagged: true,
  },
];

describe("command palette model", () => {
  it("finds instruments by symbol and company name", async () => {
    const model = await loadModel();
    if (!model) return;
    expect(model.paletteItems({ instruments, query: "btc", tab: "all", role: "user" })
      .filter((item) => item.type === "instrument").map((item) => item.instrument.symbol)).toEqual(["BTCUSDT"]);
    expect(model.paletteItems({ instruments, query: "nvidia", tab: "all", role: "user" })
      .filter((item) => item.type === "instrument").map((item) => item.instrument.symbol)).toEqual(["NVDA"]);
  });

  it("does not include instruments in the Screens tab", async () => {
    const model = await loadModel();
    if (!model) return;
    const items = model.paletteItems({ instruments, query: "", tab: "page", role: "user" });
    expect(items.every((item) => item.type !== "instrument")).toBe(true);
    expect(items.some((item) => item.type === "page" && item.route === "tong-quan")).toBe(true);
    expect(items.some((item) => item.type === "action" && item.action === "assistant")).toBe(true);
  });

  it("only exposes the inherited administration screen to admins", async () => {
    const model = await loadModel();
    if (!model) return;
    const regular = model.paletteItems({ instruments, query: "", tab: "page", role: "user" });
    const admin = model.paletteItems({ instruments, query: "", tab: "page", role: "admin" });
    expect(regular.some((item) => item.type === "page" && item.route === "quan-tri")).toBe(false);
    expect(admin.some((item) => item.type === "page" && item.route === "quan-tri")).toBe(true);
  });
});
