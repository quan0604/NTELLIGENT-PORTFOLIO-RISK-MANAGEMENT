import { StrictMode } from "react";
import { createRoot, type Root } from "react-dom/client";
import "@fontsource-variable/inter/wght.css";
import "@fontsource-variable/jetbrains-mono/wght.css";
import "./design/prototype.css";
import "./design/additions.css";
import "./design/liquid-glass.css";
import "./assistant/assistant.css";
import { App } from "./App";
import { useSmoothWheel } from "./design/useSmoothWheel";

function V3Application() {
  useSmoothWheel();
  return <App />;
}

export function mountV3(container: HTMLElement): Root {
  try {
    const savedTheme = localStorage.getItem("v3-theme");
    if (savedTheme === "light" || savedTheme === "dark") {
      document.documentElement.setAttribute("data-theme", savedTheme);
    } else if (!document.documentElement.hasAttribute("data-theme")) {
      document.documentElement.setAttribute("data-theme", "dark");
    }
    const savedDensity = localStorage.getItem("v3-density");
    if (savedDensity === "roomy") {
      document.documentElement.setAttribute("data-density", "roomy");
    } else {
      document.documentElement.removeAttribute("data-density");
    }
  } catch {
    if (!document.documentElement.hasAttribute("data-theme")) {
      document.documentElement.setAttribute("data-theme", "dark");
    }
  }
  const root = createRoot(container);
  root.render(
    <StrictMode>
      <V3Application />
    </StrictMode>,
  );
  return root;
}
