export const PCOL: Record<string, string> = {
  orange: "#F59E0B",
  blue: "#60A5FA",
  red: "#F0616A",
  green: "#2BC4A4",
  purple: "#A78BFA",
  yellow: "#FACC15",
  teal: "#2DD4BF",
  white: "#E8ECF3",
  gray: "#8B95A8",
  fuchsia: "#E879F9",
};

export interface ScriptTemplate {
  id: "ma" | "rsi" | "ema";
  name: string;
  kind: string;
  code: string;
}

export const SCRIPT_TPL: readonly ScriptTemplate[] = [
  {
    id: "ma",
    name: "Cắt MA 20/50",
    kind: "Chiến lược",
    code: `//@version=5
// Chiến lược mẫu: vào lệnh khi MA nhanh cắt lên MA chậm
strategy("Cắt MA 20/50", overlay=true)
nhanh = ta.sma(close, input.int(20, "MA nhanh"))
cham = ta.sma(close, input.int(50, "MA chậm"))
plot(nhanh, color=color.yellow)
plot(cham, color=color.blue)
if ta.crossover(nhanh, cham)
    strategy.entry("Mua", strategy.long)
if ta.crossunder(nhanh, cham)
    strategy.close("Mua")`,
  },
  {
    id: "rsi",
    name: "RSI của tôi",
    kind: "Chỉ báo · khung riêng",
    code: `//@version=5
indicator("RSI của tôi", overlay=false)
r = ta.rsi(close, input.int(14, "Độ dài"))
plot(r, color=color.purple)`,
  },
  {
    id: "ema",
    name: "EMA 9 và 21",
    kind: "Chỉ báo · trên biểu đồ",
    code: `//@version=5
indicator("EMA 9 và 21", overlay=true)
nhanh = ta.ema(close, 9)
cham = ta.ema(close, 21)
plot(nhanh, color=color.fuchsia)
plot(cham, color=color.teal)`,
  },
];

export const SCRIPT_TEMPLATES = SCRIPT_TPL;
