import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

const root = document.getElementById("root");

if (!root) {
  throw new Error("Missing application root");
}

// Giao diện v2 là mặc định từ bản 2.0: chỉ nạp lớp vỏ v2 và token của v2.
// VITE_UI_V2=false giữ giao diện v1, CSS toàn cục của v1 chỉ được nạp ở nhánh đó. Vite loại nhánh không dùng khi build.
if (import.meta.env.VITE_UI_V2 !== "false") {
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
