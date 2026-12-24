import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { vi } from "vitest";

const routerPath = fileURLToPath(new URL("./router.ts", import.meta.url));

async function loadRouter() {
  expect(existsSync(routerPath), "implement the v3 router").toBe(true);
  if (!existsSync(routerPath)) return null;
  return vi.importActual<typeof import("./router")>("./router");
}

describe("v3 hash router", () => {
  it("falls back to overview for an unknown route", async () => {
    const router = await loadRouter();
    if (!router) return;
    expect(router.parseRoute("#/abc").id).toBe("tong-quan");
  });

  it("keeps query parameters on a known route", async () => {
    const router = await loadRouter();
    if (!router) return;
    const route = router.parseRoute("#/phan-tich?s=XAUUSD");
    expect(route.id).toBe("phan-tich");
    expect(route.params.get("s")).toBe("XAUUSD");
  });

  it("serializes route query parameters as a hash", async () => {
    const router = await loadRouter();
    if (!router) return;
    expect(router.routeHash("phan-tich", { s: "XAUUSD" })).toBe("#/phan-tich?s=XAUUSD");
  });

  it("accepts the six inherited routes", async () => {
    const router = await loadRouter();
    if (!router) return;
    for (const id of ["nhom-giay", "lenh-giay", "bo-loc", "nhap-sao-ke", "so-sanh-chi-so", "quan-tri"] as const) {
      expect(router.parseRoute(`#/${id}`).id).toBe(id);
    }
  });

  it("treats dang-nhap and xac-thuc-email as public routes", async () => {
    const router = await loadRouter();
    if (!router) return;
    expect(router.isPublicRoute("dang-nhap")).toBe(true);
    expect(router.isPublicRoute("xac-thuc-email")).toBe(true);
    expect(router.isPublicRoute("tong-quan")).toBe(false);
    expect(router.isPublicRoute("bieu-do")).toBe(false);
  });

  it("consumes google callback params on dang-nhap immediately and on ho-so only when signed in", async () => {
    const router = await loadRouter();
    if (!router) return;
    expect(router.shouldConsumeGoogleParams("dang-nhap", "checking")).toBe(true);
    expect(router.shouldConsumeGoogleParams("dang-nhap", "signed-out")).toBe(true);
    expect(router.shouldConsumeGoogleParams("ho-so", "checking")).toBe(false);
    expect(router.shouldConsumeGoogleParams("ho-so", "signed-out")).toBe(false);
    expect(router.shouldConsumeGoogleParams("ho-so", "signed-in")).toBe(true);
    expect(router.shouldConsumeGoogleParams("tong-quan", "signed-in")).toBe(false);
  });
});
