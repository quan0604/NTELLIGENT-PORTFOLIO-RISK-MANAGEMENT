import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

const container = document.getElementById("root");

if (!container) {
  throw new Error("Missing application root");
}

const selectedUi = import.meta.env.VITE_UI;
const legacyUiV2 = import.meta.env.VITE_UI_V2;
const ui = selectedUi ?? (legacyUiV2 === "false" ? "v1" : legacyUiV2 === "true" ? "v2" : "v3");

if (ui === "v3") {
  void import("./v3/entry").then(({ mountV3 }) => mountV3(container));
} else if (ui === "v2") {
  void import("./v2/entry").then(({ mountV2 }) => mountV2(container));
} else {
  void Promise.all([import("./App"), import("./styles.css")]).then(([{ App }]) => {
    createRoot(container).render(
      <StrictMode>
        <App />
      </StrictMode>,
    );
  });
}
