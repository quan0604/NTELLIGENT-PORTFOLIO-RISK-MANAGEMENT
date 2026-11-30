import { StrictMode } from "react";
import { createRoot, type Root } from "react-dom/client";
// Phông được đóng gói cục bộ (OFL-1.1), không tải từ CDN lúc chạy.
import "@fontsource-variable/inter/wght.css";
import "./tokens.css";
import "./v2.css";
import { V2App } from "./App";
import { applyTheme, getThemeStorage, readThemePreference, resolveTheme, systemPrefersDark } from "./theme";

/**
 * Điểm vào của v2, chỉ được nạp khi VITE_UI_V2 bật (main.tsx).
 * Đặt chủ đề trước khi render để không nháy sai màu khi tải trang.
 */
export function mountV2(container: HTMLElement): Root {
  const preference = readThemePreference(getThemeStorage());
  applyTheme(document.documentElement, resolveTheme(preference, systemPrefersDark()));
  const root = createRoot(container);
  root.render(
    <StrictMode>
      <V2App />
    </StrictMode>,
  );
  return root;
}
