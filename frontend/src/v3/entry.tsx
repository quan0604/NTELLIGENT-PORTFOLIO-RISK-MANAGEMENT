import { StrictMode } from "react";
import { createRoot, type Root } from "react-dom/client";
import "@fontsource-variable/inter/wght.css";
import "@fontsource-variable/jetbrains-mono/wght.css";
import "./design/prototype.css";
import "./design/additions.css";
import { App } from "./App";
import { useSmoothWheel } from "./design/useSmoothWheel";

function V3Application() {
  useSmoothWheel();
  return <App />;
}

export function mountV3(container: HTMLElement): Root {
  if (!document.documentElement.hasAttribute("data-theme")) {
    document.documentElement.setAttribute("data-theme", "dark");
  }
  const root = createRoot(container);
  root.render(
    <StrictMode>
      <V3Application />
    </StrictMode>,
  );
  return root;
}
