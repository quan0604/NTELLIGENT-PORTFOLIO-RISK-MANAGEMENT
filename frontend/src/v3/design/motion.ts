export type MotionRoot = ParentNode;

export function REDUCE(): boolean {
  return typeof window !== "undefined" && typeof window.matchMedia === "function"
    ? window.matchMedia("(prefers-reduced-motion: reduce)").matches
    : false;
}

type ViewTransitionDocument = Document & {
  startViewTransition?: (callback: () => void) => { ready: Promise<unknown>; finished: Promise<unknown> };
};

export function withTransition(run: () => void): void {
  if (typeof document === "undefined" || REDUCE()) {
    run();
    return;
  }
  const transition = (document as ViewTransitionDocument).startViewTransition;
  if (!transition) {
    run();
    return;
  }
  const viewTransition = transition.call(document, run);
  void viewTransition.ready.catch(() => undefined);
  void viewTransition.finished.catch(() => undefined);
}

export function syncPills(root: MotionRoot = document): void {
  root.querySelectorAll<HTMLElement>(".seg").forEach((segment) => {
    let pill = segment.querySelector<HTMLElement>(":scope > .pill");
    const first = pill === null;
    if (first) {
      pill = document.createElement("i");
      pill.className = "pill";
      pill.setAttribute("aria-hidden", "true");
      segment.prepend(pill);
    }
    if (!pill) return;
    const selected = segment.querySelector<HTMLElement>("[aria-pressed=true],[aria-selected=true]");
    if (!selected) {
      pill.style.opacity = "0";
      return;
    }
    if (first) pill.style.transition = "none";
    pill.style.opacity = "1";
    pill.style.left = `${selected.offsetLeft}px`;
    pill.style.width = `${selected.offsetWidth}px`;
    if (first) {
      void pill.offsetWidth;
      pill.style.transition = "";
    }
  });
}

export function syncTabs(root: MotionRoot = document): void {
  root.querySelectorAll<HTMLElement>(".tabs").forEach((tabs) => {
    const indicator = tabs.querySelector<HTMLElement>(".tab-ind");
    const selected = tabs.querySelector<HTMLElement>('[aria-selected="true"]');
    if (!indicator || !selected) return;
    if (!indicator.dataset.ready) {
      indicator.style.transition = "none";
      indicator.dataset.ready = "1";
    }
    indicator.style.left = `${selected.offsetLeft}px`;
    indicator.style.width = `${selected.offsetWidth}px`;
    void indicator.offsetWidth;
    indicator.style.transition = "";
  });
}

export function staggerIn(root: MotionRoot = document): void {
  if (REDUCE()) return;
  root.querySelectorAll<HTMLElement>(".kpis>*, .grid2>*, .grid3>*, .tbl tbody tr").forEach((element) => {
    const index = element.parentElement ? [...element.parentElement.children].indexOf(element) : 0;
    element.style.setProperty("--i", String(Math.min(index, 10)));
    element.classList.add("rise");
  });
}
