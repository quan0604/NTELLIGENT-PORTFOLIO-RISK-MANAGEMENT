import { withTransition } from "./design/motion";

export const ROUTE_IDS = [
  "dang-nhap", "tong-quan", "bieu-do", "phan-tich", "danh-muc", "giao-dich", "rui-ro", "canh-bao", "bao-cao", "ho-so",
  "nhom-giay", "lenh-giay", "bo-loc", "nhap-sao-ke", "so-sanh-chi-so", "quan-tri",
] as const;

export type RouteId = (typeof ROUTE_IDS)[number];
export type RouteParams = URLSearchParams | Record<string, string | number | boolean | null | undefined>;

const validRoutes = new Set<string>(ROUTE_IDS);
let navigationGeneration = 0;

export function parseRoute(hash: string): { id: RouteId; params: URLSearchParams } {
  const fragment = hash.startsWith("#") ? hash.slice(1) : hash;
  const question = fragment.indexOf("?");
  const path = (question === -1 ? fragment : fragment.slice(0, question)).replace(/^\/+/, "");
  const candidate = path.split("/")[0] ?? "";
  const params = new URLSearchParams(question === -1 ? "" : fragment.slice(question + 1));
  return { id: validRoutes.has(candidate) ? (candidate as RouteId) : "tong-quan", params };
}

export function routeHash(id: RouteId, params?: RouteParams): string {
  const search = new URLSearchParams();
  if (params instanceof URLSearchParams) {
    params.forEach((value, key) => search.append(key, value));
  } else if (params) {
    for (const [key, value] of Object.entries(params)) {
      if (value !== undefined && value !== null) search.set(key, String(value));
    }
  }
  const query = search.toString();
  return `#/${id}${query ? `?${query}` : ""}`;
}

/** Điều hướng theo hash; số thế hệ ngăn callback của chuyển cảnh cũ áp dụng sau yêu cầu mới. */
export function navigate(id: RouteId, params?: RouteParams): void {
  const target = routeHash(id, params);
  const sourceHash = typeof window === "undefined" ? null : window.location.hash;
  const generation = ++navigationGeneration;
  const commit = () => {
    if (generation !== navigationGeneration || typeof window === "undefined") return;
    // A link or browser history navigation may have changed the hash while the transition was pending.
    if (window.location.hash !== sourceHash) return;
    if (window.location.hash !== target) window.location.hash = target;
  };
  try { withTransition(commit); } catch { commit(); }
}
