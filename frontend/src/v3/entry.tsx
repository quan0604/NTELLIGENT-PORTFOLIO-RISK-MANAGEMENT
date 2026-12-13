import { StrictMode } from "react";
import { createRoot, type Root } from "react-dom/client";
import "@fontsource-variable/inter/wght.css";
import "@fontsource-variable/jetbrains-mono/wght.css";
import "./design/prototype.css";
import "./design/additions.css";
import { useSmoothWheel } from "./design/useSmoothWheel";

function V3Foundation() {
  useSmoothWheel();
  return (
    <main className="v3-foundation">
      <section className="v3-foundation__panel card">
        <div className="logo">IPRM <span className="mut">/</span> v3</div>
        <h1>Design foundation</h1>
        <p>Prototype tokens, local fonts and motion are ready.</p>
        <div className="v3-foundation__tokens" aria-label="Theme color token preview">
          <span className="v3-foundation__swatch" aria-hidden="true" />
          <span className="num">--bg</span>
          <span className="num mut">#090C11</span>
        </div>
      </section>
    </main>
  );
}

export function mountV3(container: HTMLElement): Root {
  if (!document.documentElement.hasAttribute("data-theme")) {
    document.documentElement.setAttribute("data-theme", "dark");
  }
  const root = createRoot(container);
  root.render(
    <StrictMode>
      <V3Foundation />
    </StrictMode>,
  );
  return root;
}
