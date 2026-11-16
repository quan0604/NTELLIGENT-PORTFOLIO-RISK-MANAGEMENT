import { afterEach, describe, expect, it, vi } from "vitest";
import { checkApiHealth } from "./health";

afterEach(() => vi.unstubAllGlobals());

describe("checkApiHealth", () => {
  it("accepts the health response from FastAPI", async () => {
    const request = vi.fn().mockResolvedValue(Response.json({ status: "ok" }));
    vi.stubGlobal("fetch", request);

    await expect(checkApiHealth()).resolves.toBeUndefined();
    expect(request).toHaveBeenCalledWith("/api/v1/health", {
      signal: undefined,
    });
  });

  it("rejects server errors", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(null, { status: 503 })));

    await expect(checkApiHealth()).rejects.toThrow("503");
  });

  it("rejects responses outside the contract", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ status: "down" })));

    await expect(checkApiHealth()).rejects.toThrow("Unexpected health response");
  });
});
