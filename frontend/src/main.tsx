import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

const root = document.getElementById("root");

if (!root) {
  throw new Error("Missing application root");
}

// Cờ VITE_UI_V2 mặc định tắt (G-UI1). Cờ tắt: v1 chạy đúng như trước, CSS toàn cục của v1 chỉ được nạp ở nhánh này.
// Cờ bật: chỉ nạp lớp vỏ v2 và token của v2; Vite loại nhánh không dùng khi build.
if (import.meta.env.VITE_UI_V2 === "true") {
  void import("./v2/entry").then(({ mountV2 }) => {
    mountV2(root);
  });
} else {
  void Promise.all([import("./App"), import("./styles.css")]).then(([{ App }]) => {
    createRoot(root).render(
      <StrictMode>
        <App />
      </StrictMode>,
    );
  });
}
